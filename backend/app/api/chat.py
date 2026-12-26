from __future__ import annotations

import asyncio
import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agent.graph import LLMExecutionError, run_genie_agent
from app.auth.deps import extract_bearer_from_header, get_current_user
from app.database import get_db, get_session_factory
from app.models.chat import ChatMessage, ChatSession
from app.models.user import User
from app.services.cart import serialize_cart

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/chat", tags=["chat"])


class CreateSessionRequest(BaseModel):
    title: str = Field(default="New Order Chat", max_length=200)


class ChatMessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    session_id: str | None = None


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.get("/sessions")
def list_sessions(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    rows = (
        db.query(ChatSession)
        .filter(ChatSession.user_id == current_user.id)
        .order_by(ChatSession.updated_at.desc())
        .all()
    )
    return {
        "sessions": [
            {"id": s.id, "title": s.title, "created_at": s.created_at.isoformat(), "updated_at": s.updated_at.isoformat()}
            for s in rows
        ]
    }


@router.post("/sessions", status_code=status.HTTP_201_CREATED)
def create_session(
    payload: CreateSessionRequest = CreateSessionRequest(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    s = ChatSession(user_id=current_user.id, title=payload.title.strip() or "New Order Chat")
    db.add(s)
    db.commit()
    db.refresh(s)
    return {"id": s.id, "title": s.title, "created_at": s.created_at.isoformat()}


@router.get("/sessions/{session_id}/messages")
def get_session_messages(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    s = db.query(ChatSession).filter(ChatSession.id == session_id, ChatSession.user_id == current_user.id).first()
    if s is None:
        raise HTTPException(status_code=404, detail="Chat session not found.")
    msgs = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == s.id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    return {
        "session_id": s.id,
        "title": s.title,
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "tool_calls": m.tool_calls_json or [],
                "created_at": m.created_at.isoformat(),
            }
            for m in msgs
        ],
    }


@router.delete("/sessions/{session_id}")
def delete_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    s = db.query(ChatSession).filter(ChatSession.id == session_id, ChatSession.user_id == current_user.id).first()
    if s is None:
        raise HTTPException(status_code=404, detail="Chat session not found.")
    db.delete(s)
    db.commit()
    return {"deleted": True, "id": session_id}


@router.post("/stream")
async def stream_chat(
    payload: ChatMessageRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    token = extract_bearer_from_header(request.headers.get("authorization")) or ""

    if payload.session_id:
        session = (
            db.query(ChatSession)
            .filter(ChatSession.id == payload.session_id, ChatSession.user_id == current_user.id)
            .first()
        )
        if session is None:
            raise HTTPException(status_code=404, detail="Chat session not found.")
    else:
        title = payload.message.strip()[:48] or "New Order Chat"
        session = ChatSession(user_id=current_user.id, title=title)
        db.add(session)
        db.commit()
        db.refresh(session)

    history_rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    history = [
        {"role": m.role, "content": m.content, "tool_calls_json": m.tool_calls_json}
        for m in history_rows
    ]

    # Persist user message immediately
    db.add(ChatMessage(session_id=session.id, role="user", content=payload.message.strip()))
    db.commit()

    session_id = session.id
    user_id = current_user.id
    user_message = payload.message.strip()

    async def event_generator():
        yield _sse("session", {"session_id": session_id})

        gen_db = get_session_factory()()
        try:
            u = gen_db.get(User, user_id)
            assert u is not None
            agent_task = asyncio.create_task(
                run_genie_agent(
                    user=u,
                    message=user_message,
                    history=history,
                    bearer_token=token,
                )
            )
            # Emit SSE keep-alive comments while LLM executes tools / waits on upstream API
            while not agent_task.done():
                try:
                    await asyncio.wait_for(asyncio.shield(agent_task), timeout=5.0)
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
                except Exception:
                    # Let the guarded await below classify and emit a clean SSE error event
                    break

            try:
                result = await agent_task
            except LLMExecutionError as exc:
                logger.warning("chat_stream_llm_error code=%s provider=%s message=%s", exc.code, exc.provider, exc.message)
                yield _sse(
                    "error",
                    {
                        "session_id": session_id,
                        "code": exc.code,
                        "message": exc.message,
                        "provider": exc.provider,
                        "retryable": exc.retryable,
                        "retry_after_seconds": exc.retry_after_seconds,
                    },
                )
                return
            except Exception as exc:
                logger.exception("chat_stream_unexpected_error: %s", type(exc).__name__)
                yield _sse(
                    "error",
                    {
                        "session_id": session_id,
                        "code": "AGENT_INTERNAL_ERROR",
                        "message": f"Unexpected agent error: {type(exc).__name__}.",
                        "retryable": False,
                    },
                )
                return

            # Stream MCP tool call trace events so UI shows every tool invocation live
            for trace_item in result["tool_trace"]:
                yield _sse("tool_call", {"tool": trace_item["tool"], "args": trace_item["args"]})
                yield _sse(
                    "tool_result",
                    {
                        "tool": trace_item["tool"],
                        "ok": trace_item["ok"],
                        "code": trace_item.get("code"),
                        "duration_ms": trace_item["duration_ms"],
                        "transport": trace_item["transport"],
                        "result": trace_item["result"],
                    },
                )

            # Stream assistant response text chunks
            words = result["reply"].split(" ")
            for i in range(0, len(words), 4):
                chunk = " ".join(words[i : i + 4])
                if i + 4 < len(words):
                    chunk += " "
                yield _sse("token", {"text": chunk})
                await asyncio.sleep(0.01)

            # Persist assistant message + trace
            gen_db.add(
                ChatMessage(
                    session_id=session_id,
                    role="assistant",
                    content=result["reply"],
                    tool_calls_json=result["tool_trace"],
                )
            )
            gen_db.commit()

            cart = serialize_cart(gen_db, u)
            yield _sse("cart_update", {"cart": cart})
            yield _sse(
                "done",
                {
                    "session_id": session_id,
                    "reply": result["reply"],
                    "tool_trace": result["tool_trace"],
                    "llm_provider": result["llm_provider"],
                    "llm_model": result["llm_model"],
                    "is_real_llm": result["is_real_llm"],
                    "latency_ms": result["latency_ms"],
                    "llm_latency_ms": result.get("llm_latency_ms", 0.0),
                    "tool_latency_ms": result.get("tool_latency_ms", 0.0),
                    "input_tokens": result["input_tokens"],
                    "output_tokens": result["output_tokens"],
                    "estimated_cost_usd": result["estimated_cost_usd"],
                },
            )
        finally:
            gen_db.close()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
