from __future__ import annotations

import asyncio
import json
import logging
import operator
import re
import time
from typing import Annotated, Any, TypedDict

import httpx
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import END, START, StateGraph

from app.agent.llm_factory import build_llm, estimate_llm_cost_usd
from app.agent.mcp_tool_bridge import MCPToolExecutor, compact_tool_result_for_llm
from app.agent.mock_planner import run_mock_agent_turn
from app.agent.prompts import build_system_prompt
from app.config import get_settings
from app.guardrails.rules import extract_request_budget_inr
from app.models.user import User

logger = logging.getLogger(__name__)

_RETRY_DELAY_RE = re.compile(r"retryDelay[\"']?\s*[:=]\s*[\"']?(\d+(?:\.\d+)?)s", re.I)
_RETRY_IN_RE = re.compile(r"retry\s+in\s+(\d+(?:\.\d+)?)\s*(?:s|sec|seconds)", re.I)


def extract_retry_delay_seconds(exc: Exception) -> float | None:
    """Parse Gemini's supplied retryDelay (e.g. '42s' or 'Please retry in 18.5s')."""
    text = str(exc)
    for pattern in (_RETRY_DELAY_RE, _RETRY_IN_RE):
        m = pattern.search(text)
        if m:
            try:
                val = float(m.group(1))
                if val > 0:
                    return val
            except ValueError:
                pass
    return None


class LLMExecutionError(RuntimeError):
    """Sanitized LLM provider error safe to surface over SSE without leaking secrets."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        provider: str,
        retryable: bool = False,
        retry_after_seconds: float | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.provider = provider
        self.retryable = retryable
        self.retry_after_seconds = retry_after_seconds


def _classify_llm_error(exc: Exception, provider: str, model: str) -> LLMExecutionError:
    raw = str(exc)
    low = raw.lower()
    cls_name = type(exc).__name__.lower()
    retry_after = extract_retry_delay_seconds(exc)
    if (
        isinstance(exc, (TimeoutError, asyncio.TimeoutError, httpx.TimeoutException))
        or "timeout" in cls_name
        or "timed out" in low
        or "timeout" in low
        or "deadline" in low
    ):
        return LLMExecutionError(
            "LLM_TIMEOUT",
            f"LLM provider '{provider}' ({model}) timed out ({type(exc).__name__}).",
            provider=provider,
            retryable=True,
            retry_after_seconds=retry_after,
        )
    if (
        isinstance(exc, (httpx.ConnectError, httpx.RemoteProtocolError, ConnectionError))
        or "connecterror" in cls_name
        or "remoteprotocolerror" in cls_name
        or "connection reset" in low
        or "connection refused" in low
    ):
        return LLMExecutionError(
            "LLM_NETWORK_ERROR",
            f"Transient network error reaching '{provider}' ({model}): {type(exc).__name__}.",
            provider=provider,
            retryable=True,
            retry_after_seconds=retry_after,
        )
    if "503" in raw or "unavailable" in low or "high demand" in low or "overloaded" in low:
        return LLMExecutionError(
            "LLM_UNAVAILABLE",
            f"LLM provider '{provider}' ({model}) is temporarily unavailable (503 high demand). Please retry shortly.",
            provider=provider,
            retryable=True,
            retry_after_seconds=retry_after,
        )
    if "429" in raw or "quota" in low or "rate limit" in low or "resource_exhausted" in low:
        max_wait = get_settings().llm_rate_limit_max_wait_seconds
        # Fail fast on daily quota exhaustion (e.g. retryDelay ~59,000s) — never waste retry sleeps
        if retry_after is not None and retry_after > max_wait:
            hours = round(retry_after / 3600.0, 1)
            return LLMExecutionError(
                "LLM_QUOTA_EXHAUSTED",
                f"LLM provider '{provider}' ({model}) daily quota exhausted (429; retry in ~{hours}h / {round(retry_after)}s).",
                provider=provider,
                retryable=False,
                retry_after_seconds=retry_after,
            )
        wait_note = f" Retry after ~{round(retry_after, 1)}s." if retry_after else ""
        return LLMExecutionError(
            "LLM_RATE_LIMIT",
            f"LLM provider '{provider}' ({model}) rate limit or quota exceeded (429).{wait_note}",
            provider=provider,
            retryable=True,
            retry_after_seconds=retry_after,
        )
    if "401" in raw or "403" in raw or "api key" in low or "permission" in low or "unauthenticated" in low:
        return LLMExecutionError(
            "LLM_AUTH_ERROR",
            f"Authentication failed for LLM provider '{provider}'. Check your API key in .env.",
            provider=provider,
            retryable=False,
        )
    if "404" in raw or "not found" in low:
        return LLMExecutionError(
            "LLM_MODEL_NOT_FOUND",
            f"Model '{model}' was not found for provider '{provider}'. Verify GEMINI_MODEL/LLM_MODEL in .env.",
            provider=provider,
            retryable=False,
        )
    return LLMExecutionError(
        "LLM_ERROR",
        f"LLM provider '{provider}' ({model}) failed: {type(exc).__name__}.",
        provider=provider,
        retryable=False,
    )


class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], operator.add]
    final_reply: str
    input_tokens: int
    output_tokens: int
    steps: int


def _convert_history(history: list[dict[str, Any]]) -> list[BaseMessage]:
    msgs: list[BaseMessage] = []
    for row in history[-16:]:
        role = row.get("role")
        content = row.get("content") or ""
        if role == "user":
            msgs.append(HumanMessage(content=content))
        elif role == "assistant":
            traces = row.get("tool_calls_json") or []
            for t in reversed(traces):
                if t.get("tool") == "preview_order" and t.get("ok"):
                    cid = (t.get("result") or {}).get("confirmation_id")
                    if cid and cid not in content:
                        content = f"{content}\n[Previous preview confirmation_id: {cid}]"
                    break
            msgs.append(AIMessage(content=content))
    return msgs


async def run_genie_agent(
    *,
    user: User,
    message: str,
    history: list[dict[str, Any]],
    bearer_token: str,
    mcp_url: str | None = None,
    prefer_http_mcp: bool = True,
    max_steps: int = 8,
) -> dict[str, Any]:
    """Execute one conversational turn using a real LangGraph StateGraph + MCP tool calls."""
    t0 = time.perf_counter()
    descriptor = build_llm()
    turn_budget_inr = extract_request_budget_inr(message)
    if turn_budget_inr is not None and user.budget_inr is not None:
        effective_turn_budget = min(user.budget_inr, turn_budget_inr)
    else:
        effective_turn_budget = turn_budget_inr
    executor = MCPToolExecutor(
        user_id=user.id,
        bearer_token=bearer_token,
        mcp_url=mcp_url,
        turn_budget_inr=effective_turn_budget,
    )

    if not descriptor.is_real_llm or descriptor.llm is None:
        # Still run through a LangGraph StateGraph node for consistent architecture
        async def _mock_node(state: AgentState) -> dict[str, Any]:
            reply = await run_mock_agent_turn(
                user=user, message=message, history=history, executor=executor
            )
            return {
                "messages": [AIMessage(content=reply)],
                "final_reply": reply,
                "steps": state["steps"] + 1,
            }

        graph = StateGraph(AgentState)
        graph.add_node("mock_planner", _mock_node)
        graph.add_edge(START, "mock_planner")
        graph.add_edge("mock_planner", END)
        compiled = graph.compile()
        out = await compiled.ainvoke(
            {"messages": [HumanMessage(content=message)], "final_reply": "", "input_tokens": 0, "output_tokens": 0, "steps": 0}
        )
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        tool_latency_ms = round(sum(float(t.get("duration_ms", 0.0)) for t in executor.trace), 1)
        return {
            "reply": out["final_reply"],
            "tool_trace": executor.trace,
            "llm_provider": "mock",
            "llm_model": "deterministic-mock",
            "is_real_llm": False,
            "latency_ms": latency_ms,
            "llm_latency_ms": round(max(0.0, latency_ms - tool_latency_ms), 1),
            "tool_latency_ms": tool_latency_ms,
            "input_tokens": 0,
            "output_tokens": 0,
            "estimated_cost_usd": 0.0,
        }

    # Real LLM tool-calling LangGraph loop
    settings = get_settings()
    effective_max_steps = max_steps or settings.agent_max_steps
    lc_tools = executor.as_langchain_tools()
    tool_map = {t.name: t for t in lc_tools}
    llm_with_tools = descriptor.llm.bind_tools(lc_tools)
    seen_tool_calls: dict[str, int] = {}

    async def _llm_node(state: AgentState) -> dict[str, Any]:
        step_num = state["steps"] + 1
        logger.info("agent_llm_step start provider=%s model=%s step=%d/%d", descriptor.provider, descriptor.model, step_num, effective_max_steps)
        step_t0 = time.perf_counter()
        attempt = 0
        rate_limit_retries = max(0, settings.llm_rate_limit_max_retries)
        transient_retries = max(0, settings.llm_max_retries)
        max_wait = max(1.0, settings.llm_rate_limit_max_wait_seconds)
        ai_msg = None

        while True:
            attempt += 1
            try:
                ai_msg = await asyncio.wait_for(
                    llm_with_tools.ainvoke(state["messages"]),
                    timeout=settings.llm_request_timeout_seconds + 15.0,
                )
                break
            except Exception as exc:
                classified = _classify_llm_error(exc, descriptor.provider, descriptor.model)
                if classified.code == "LLM_RATE_LIMIT" and attempt <= rate_limit_retries:
                    delay = min(max_wait, (classified.retry_after_seconds or 15.0) + 1.0)
                    logger.warning(
                        "agent_llm_rate_limited provider=%s model=%s attempt=%d/%d waiting=%.1fs",
                        descriptor.provider,
                        descriptor.model,
                        attempt,
                        rate_limit_retries,
                        delay,
                    )
                    await asyncio.sleep(delay)
                    continue
                if classified.code in {"LLM_UNAVAILABLE", "LLM_TIMEOUT", "LLM_NETWORK_ERROR"} and attempt <= transient_retries:
                    delay = min(15.0, float(2 ** attempt))
                    logger.warning(
                        "agent_llm_transient_retry provider=%s model=%s code=%s attempt=%d/%d waiting=%.1fs",
                        descriptor.provider,
                        descriptor.model,
                        classified.code,
                        attempt,
                        transient_retries,
                        delay,
                    )
                    await asyncio.sleep(delay)
                    continue
                logger.warning(
                    "agent_llm_step error provider=%s model=%s code=%s retry_after=%s",
                    descriptor.provider,
                    descriptor.model,
                    classified.code,
                    classified.retry_after_seconds,
                )
                raise classified from exc
        step_ms = round((time.perf_counter() - step_t0) * 1000, 1)
        usage = getattr(ai_msg, "usage_metadata", None) or {}
        in_tok = int(usage.get("input_tokens", 0) or 0)
        out_tok = int(usage.get("output_tokens", 0) or 0)
        n_calls = len(getattr(ai_msg, "tool_calls", []) or [])
        logger.info("agent_llm_step done step=%d ms=%.1f tool_calls=%d tokens=%d/%d", step_num, step_ms, n_calls, in_tok, out_tok)
        raw_content = ai_msg.content
        if isinstance(raw_content, str):
            text = raw_content
        elif isinstance(raw_content, list):
            text = "".join(
                block.get("text", "") if isinstance(block, dict) else str(block)
                for block in raw_content
            )
        else:
            text = str(raw_content)
        return {
            "messages": [ai_msg],
            "final_reply": text,
            "input_tokens": state["input_tokens"] + in_tok,
            "output_tokens": state["output_tokens"] + out_tok,
            "steps": step_num,
        }

    async def _tools_node(state: AgentState) -> dict[str, Any]:
        last = state["messages"][-1]
        outputs: list[BaseMessage] = []
        for call in getattr(last, "tool_calls", []) or []:
            name = call.get("name", "")
            args = call.get("args") or {}
            tool = tool_map.get(name)
            if tool is None:
                outputs.append(
                    ToolMessage(content=f"Unknown tool: {name}", tool_call_id=call.get("id", name))
                )
                continue
            sig = f"{name}:{json.dumps(args, sort_keys=True, default=str)}"
            seen_tool_calls[sig] = seen_tool_calls.get(sig, 0) + 1
            if seen_tool_calls[sig] > 2:
                logger.warning("agent_loop_guard blocked repeated call sig=%s", sig)
                outputs.append(
                    ToolMessage(
                        content=json.dumps(
                            {
                                "ok": False,
                                "code": "REPEATED_TOOL_CALL_STOPPED",
                                "message": "This exact tool call was already executed twice this turn. Use the previous result and respond to the user.",
                            }
                        ),
                        tool_call_id=call.get("id", name),
                    )
                )
                continue
            logger.info("agent_tool_call tool=%s args=%s", name, args)
            res_dict = await executor.call(name, args, prefer_http=prefer_http_mcp)
            compact = compact_tool_result_for_llm(name, res_dict)
            outputs.append(
                ToolMessage(content=json.dumps(compact, ensure_ascii=False), tool_call_id=call.get("id", name))
            )
        return {"messages": outputs}

    async def _finalize_node(state: AgentState) -> dict[str, Any]:
        """Force a grounded final text reply (without tools bound) when max_steps is reached or content is empty."""
        logger.info("agent_finalize_node triggered step=%d/%d", state["steps"], effective_max_steps)
        summary_instruction = HumanMessage(
            content=(
                "Tool call limit reached for this turn. Using ONLY the tool results already gathered above, "
                "give the user a clear, helpful, honest final answer right now. Do NOT call any tools, do NOT "
                "place any order, and clearly note if constraints prevented finding a match or if you need clarification."
            )
        )
        # Filter out trailing unmatched AIMessage tool_call if present before tool execution
        clean_msgs = list(state["messages"])
        if clean_msgs and isinstance(clean_msgs[-1], AIMessage) and getattr(clean_msgs[-1], "tool_calls", None):
            clean_msgs = clean_msgs[:-1]
        clean_msgs.append(summary_instruction)
        ai_msg = await asyncio.wait_for(
            descriptor.llm.ainvoke(clean_msgs),
            timeout=settings.llm_request_timeout_seconds + 15.0,
        )
        usage = getattr(ai_msg, "usage_metadata", None) or {}
        in_tok = int(usage.get("input_tokens", 0) or 0)
        out_tok = int(usage.get("output_tokens", 0) or 0)
        raw_content = ai_msg.content
        if isinstance(raw_content, str):
            text = raw_content
        elif isinstance(raw_content, list):
            text = "".join(
                block.get("text", "") if isinstance(block, dict) else str(block)
                for block in raw_content
            )
        else:
            text = str(raw_content)
        return {
            "messages": [ai_msg],
            "final_reply": text.strip() or "I reached my search step limit before finding a confirmed match. Could you narrow down the cuisine, restaurant, or budget?",
            "input_tokens": state["input_tokens"] + in_tok,
            "output_tokens": state["output_tokens"] + out_tok,
            "steps": state["steps"] + 1,
        }

    def _route(state: AgentState) -> str:
        last = state["messages"][-1]
        has_calls = bool(getattr(last, "tool_calls", None))
        if has_calls and state["steps"] < effective_max_steps:
            return "tools"
        if has_calls or not (state.get("final_reply") or "").strip():
            return "finalize"
        return END

    graph = StateGraph(AgentState)
    graph.add_node("agent", _llm_node)
    graph.add_node("tools", _tools_node)
    graph.add_node("finalize", _finalize_node)
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", _route, {"tools": "tools", "finalize": "finalize", END: END})
    graph.add_edge("tools", "agent")
    graph.add_edge("finalize", END)
    compiled = graph.compile()

    initial_messages: list[BaseMessage] = [
        SystemMessage(content=build_system_prompt(user)),
        *_convert_history(history),
        HumanMessage(content=message),
    ]
    try:
        out = await asyncio.wait_for(
            compiled.ainvoke(
                {
                    "messages": initial_messages,
                    "final_reply": "",
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "steps": 0,
                }
            ),
            timeout=settings.agent_turn_timeout_seconds,
        )
    except LLMExecutionError:
        raise
    except Exception as exc:
        raise _classify_llm_error(exc, descriptor.provider, descriptor.model) from exc
    latency_ms = round((time.perf_counter() - t0) * 1000, 1)
    tool_latency_ms = round(sum(float(t.get("duration_ms", 0.0)) for t in executor.trace), 1)
    llm_latency_ms = round(max(0.0, latency_ms - tool_latency_ms), 1)
    cost = estimate_llm_cost_usd(descriptor.model, out["input_tokens"], out["output_tokens"], True)

    return {
        "reply": out["final_reply"],
        "tool_trace": executor.trace,
        "llm_provider": descriptor.provider,
        "llm_model": descriptor.model,
        "is_real_llm": True,
        "latency_ms": latency_ms,
        "llm_latency_ms": llm_latency_ms,
        "tool_latency_ms": tool_latency_ms,
        "input_tokens": out["input_tokens"],
        "output_tokens": out["output_tokens"],
        "estimated_cost_usd": cost,
    }
