import { useEffect, useMemo, useRef, useState } from 'react'
import { AlertTriangle, Bot, Plus, RefreshCw, Send, Sparkles, Trash2, User as UserIcon, X } from 'lucide-react'
import { api, ApiError } from '../api/client'
import { useApp } from '../context/AppContext'
import type { ChatMessage, ChatSessionSummary, ToolTraceItem } from '../types'
import { deriveSafetyChecks } from '../utils/safetyLog'
import { formatChatError, isSafeToRetryMessage } from '../utils/sse'
import { CartPanel } from './CartPanel'
import { SafeMarkdown } from './SafeMarkdown'
import { SafetyValidationPanel } from './SafetyValidationPanel'
import { ToolTracePanel } from './ToolTracePanel'

interface UiChatMessage extends ChatMessage {
  isError?: boolean
  errorTitle?: string
  retryPrompt?: string
}

const SAFE_DEMO_SCENARIOS: Array<{ label: string; desc: string; prompt: string }> = [
  {
    label: 'Recommendations',
    desc: 'Profile & budget match (read-only)',
    prompt: 'Recommend 3 dishes matching my profile and budget. Do not add anything to my cart.',
  },
  {
    label: 'Dietary filtering',
    desc: 'Safe veg & allergen check (read-only)',
    prompt: 'Find vegetarian dishes matching my diet and allergens. Do not add anything to my cart.',
  },
  {
    label: 'Budget restriction',
    desc: 'All-in ₹250 cap incl. fee & tax (read-only)',
    prompt: 'Show me 3 dishes under ₹250 including delivery and tax. Do not add anything to my cart.',
  },
]

const QUICK_PROMPTS = [
  'order something spicy under 450 that arrives in 30 minutes',
  'something nice',
  'I want prawn curry',
  'order 10 masala dosas for the office',
  'view my cart',
  'confirm order',
]

export function ChatView({ onOrderPlaced }: { onOrderPlaced: (orderId: string) => void }) {
  const {
    token,
    user,
    cart,
    llmInfo,
    safetyEvents,
    lastFailure,
    clearValidationFailure,
    refreshSafetyLog,
    recordValidationFailure,
    setCartDirect,
    notify,
  } = useApp()
  const [sessions, setSessions] = useState<ChatSessionSummary[]>([])
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [messages, setMessages] = useState<UiChatMessage[]>([])
  const [traces, setTraces] = useState<ToolTraceItem[]>([])
  const [input, setInput] = useState('')
  const [streaming, setStreaming] = useState(false)
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null)
  const [deleting, setDeleting] = useState(false)
  const [lastMeta, setLastMeta] = useState<{
    llm_provider: string
    is_real_llm: boolean
    latency_ms: number
    estimated_cost_usd: number
  } | null>(null)
  const bottomRef = useRef<HTMLDivElement>(null)

  const refreshSessions = async () => {
    if (!token) return
    try {
      const res = await api.listChatSessions(token)
      setSessions(res.sessions)
    } catch (err) {
      notify('error', err instanceof ApiError ? err.message : 'Failed to load chat history.')
    }
  }

  useEffect(() => {
    refreshSessions()
  }, [token])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, streaming])

  const loadSession = async (sid: string) => {
    if (!token) return
    try {
      const data = await api.getChatMessages(token, sid)
      setSessionId(sid)
      setMessages(data.messages)
      const allTraces = data.messages.flatMap((m) => m.tool_calls || [])
      setTraces(allTraces)
    } catch (err) {
      notify('error', err instanceof ApiError ? err.message : 'Failed to load chat.')
    }
  }

  const startNewChat = () => {
    setSessionId(null)
    setMessages([])
    setTraces([])
    setLastMeta(null)
  }

  const handleDeleteSession = async () => {
    if (!token || !confirmDeleteId) return
    setDeleting(true)
    try {
      await api.deleteChatSession(token, confirmDeleteId)
      const updated = sessions.filter((s) => s.id !== confirmDeleteId)
      setSessions(updated)
      if (sessionId === confirmDeleteId) {
        startNewChat()
      }
      setConfirmDeleteId(null)
      notify('info', 'Chat session deleted.')
    } catch (err) {
      notify('error', err instanceof ApiError ? err.message : 'Could not delete chat session.')
    } finally {
      setDeleting(false)
    }
  }

  const sendMessage = async (text: string) => {
    const clean = text.trim()
    if (!clean || !token || streaming) return
    setInput('')
    setStreaming(true)
    setMessages((prev) => [...prev, { role: 'user', content: clean }, { role: 'assistant', content: '' }])

    const safeToRetry = isSafeToRetryMessage(clean)
    let handledTerminal = false

    try {
      await api.streamChat(
        token,
        { message: clean, session_id: sessionId },
        {
          onSession: (sid) => {
            if (sid) {
              setSessionId(sid)
              api.listChatSessions(token).then((r) => setSessions(r.sessions)).catch(() => {})
            }
          },
          onToolResult: (item) => {
            setTraces((prev) => [...prev, item])
            if (!item.ok && item.code) {
              const errMsg =
                typeof item.result?.message === 'string' && item.result.message.trim()
                  ? item.result.message
                  : `Operation blocked by ${item.code}.`
              recordValidationFailure({
                code: item.code,
                action: item.tool,
                message: errMsg,
                details: item.result?.details as Record<string, unknown> | undefined,
              })
            }
          },
          onToken: (chunk) => {
            setMessages((prev) => {
              const next = [...prev]
              const last = next[next.length - 1]
              if (last && last.role === 'assistant' && !last.isError) {
                next[next.length - 1] = { ...last, content: last.content + chunk }
              }
              return next
            })
          },
          onCartUpdate: (c) => setCartDirect(c),
          onError: (sseErr) => {
            handledTerminal = true
            const info = formatChatError(sseErr)
            const canRetry = info.retryable && safeToRetry
            setMessages((prev) => {
              const next = [...prev]
              const last = next[next.length - 1]
              const errMsg: UiChatMessage = {
                role: 'assistant',
                content: info.message,
                isError: true,
                errorTitle: info.title,
                retryPrompt: canRetry ? clean : undefined,
              }
              if (last && last.role === 'assistant') {
                next[next.length - 1] = errMsg
              } else {
                next.push(errMsg)
              }
              return next
            })
            notify('error', info.title)
          },
          onDone: (done) => {
            handledTerminal = true
            const replyText = (done.reply || '').trim()
            setMessages((prev) => {
              const next = [...prev]
              const last = next[next.length - 1]
              if (!replyText) {
                const errMsg: UiChatMessage = {
                  role: 'assistant',
                  content: 'The AI assistant returned an empty response. No order was placed.',
                  isError: true,
                  errorTitle: 'Empty response received',
                  retryPrompt: safeToRetry ? clean : undefined,
                }
                if (last && last.role === 'assistant') next[next.length - 1] = errMsg
                else next.push(errMsg)
                return next
              }
              if (last && last.role === 'assistant') {
                next[next.length - 1] = { ...last, content: replyText, tool_calls: done.tool_trace }
              }
              return next
            })
            setLastMeta({
              llm_provider: done.llm_provider,
              is_real_llm: done.is_real_llm,
              latency_ms: done.latency_ms,
              estimated_cost_usd: done.estimated_cost_usd,
            })
            refreshSafetyLog()
          },
        },
      )
    } catch (err) {
      handledTerminal = true
      const msg = err instanceof ApiError ? err.message : 'Streaming failed. Please try again.'
      setMessages((prev) => {
        const next = [...prev]
        const errMsg: UiChatMessage = {
          role: 'assistant',
          content: msg,
          isError: true,
          errorTitle: 'Connection error',
          retryPrompt: safeToRetry ? clean : undefined,
        }
        if (next.length > 0 && next[next.length - 1].role === 'assistant' && !next[next.length - 1].content) {
          next[next.length - 1] = errMsg
        } else {
          next.push(errMsg)
        }
        return next
      })
      notify('error', msg)
    } finally {
      if (!handledTerminal) {
        // Safety net: never leave a blank placeholder bubble behind
        setMessages((prev) => prev.filter((m, idx) => !(idx === prev.length - 1 && m.role === 'assistant' && !m.content)))
      }
      setStreaming(false)
    }
  }

  const sessionToDelete = sessions.find((s) => s.id === confirmDeleteId)
  const safetyItems = useMemo(
    () =>
      deriveSafetyChecks({
        traces,
        cart,
        lastFailure,
        auditEvents: safetyEvents,
      }),
    [traces, cart, lastFailure, safetyEvents],
  )

  return (
    <>
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 h-[calc(100vh-5.5rem)]">
        {/* Left: Chat Workspace */}
        <div className="lg:col-span-6 bg-white rounded-2xl border border-slate-200 shadow-sm flex flex-col overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-100 flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 min-w-0">
              <div className="w-8 h-8 rounded-xl bg-orange-100 text-orange-600 flex items-center justify-center shrink-0">
                <Sparkles className="w-4 h-4" />
              </div>
              <div className="min-w-0">
                <div className="text-sm font-semibold text-slate-900 truncate">Genie AI Assistant</div>
                <div className="text-[11px] text-slate-500">
                  {llmInfo ? (
                    llmInfo.is_real_llm ? (
                      `Live LLM: ${llmInfo.provider}`
                    ) : (
                      'Deterministic mock planner (no API key set)'
                    )
                  ) : (
                    'Ready'
                  )}
                </div>
              </div>
            </div>
            <div className="flex items-center gap-1.5 shrink-0">
              {sessions.length > 0 && (
                <select
                  value={sessionId || ''}
                  onChange={(e) => e.target.value && loadSession(e.target.value)}
                  className="text-xs border border-slate-200 rounded-lg px-2 py-1.5 bg-white max-w-[140px] truncate"
                >
                  <option value="">History…</option>
                  {sessions.map((s) => (
                    <option key={s.id} value={s.id}>{s.title}</option>
                  ))}
                </select>
              )}
              {sessionId && (
                <button
                  type="button"
                  onClick={() => setConfirmDeleteId(sessionId)}
                  title="Delete current chat session"
                  className="p-1.5 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 transition"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              )}
              <button
                type="button"
                onClick={startNewChat}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-xs font-medium text-slate-700"
              >
                <Plus className="w-3.5 h-3.5" /> New
              </button>
            </div>
          </div>

          {/* Messages */}
          <div className="flex-1 overflow-y-auto scrollbar-thin p-4 space-y-4">
            {messages.length === 0 ? (
              <div className="text-center py-8 px-4 space-y-4">
                <div className="w-12 h-12 rounded-2xl bg-orange-50 text-orange-600 flex items-center justify-center mx-auto">
                  <Bot className="w-6 h-6" />
                </div>
                <div>
                  <h3 className="text-base font-semibold text-slate-900">
                    Hi {user?.full_name.split(' ')[0]}! What are you craving?
                  </h3>
                  <p className="text-xs text-slate-500 mt-1">
                    I strictly honor your <strong>{user?.diet}</strong> diet
                    {user?.allergens.length ? `, block ${user.allergens.join(', ')}` : ''}
                    {user?.budget_inr ? `, and cap at ₹${user.budget_inr}` : ''}.
                  </p>
                </div>
                <div className="max-w-lg mx-auto pt-1 space-y-2">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Safe Demo Scenarios · Cart &amp; Orders Unchanged
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 text-left">
                    {SAFE_DEMO_SCENARIOS.map((s) => (
                      <button
                        key={s.label}
                        type="button"
                        onClick={() => sendMessage(s.prompt)}
                        className="p-2.5 rounded-xl bg-emerald-50/70 hover:bg-emerald-100/80 border border-emerald-200 transition"
                      >
                        <div className="text-xs font-semibold text-emerald-900">{s.label}</div>
                        <div className="text-[10px] text-emerald-700 mt-0.5">{s.desc}</div>
                      </button>
                    ))}
                  </div>
                </div>
                <div className="flex flex-wrap justify-center gap-2 pt-1">
                  {QUICK_PROMPTS.map((q) => (
                    <button
                      key={q}
                      onClick={() => sendMessage(q)}
                      className="px-3 py-1.5 rounded-full bg-orange-50 hover:bg-orange-100 text-orange-800 text-xs border border-orange-200 transition"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((m, i) => (
                <div key={i} className={`flex gap-2.5 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                  {m.role === 'assistant' && (
                    <div
                      className={`w-7 h-7 rounded-lg flex items-center justify-center shrink-0 mt-0.5 ${
                        m.isError ? 'bg-red-100 text-red-600' : 'bg-orange-100 text-orange-600'
                      }`}
                    >
                      {m.isError ? <AlertTriangle className="w-4 h-4" /> : <Bot className="w-4 h-4" />}
                    </div>
                  )}
                  <div
                    className={`max-w-[85%] rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed ${
                      m.role === 'user'
                        ? 'bg-orange-600 text-white rounded-br-sm whitespace-pre-wrap'
                        : m.isError
                        ? 'bg-red-50 border border-red-200 text-red-800 rounded-bl-sm'
                        : 'bg-slate-100 text-slate-800 rounded-bl-sm'
                    }`}
                  >
                    {m.role === 'user' ? (
                      m.content
                    ) : m.isError ? (
                      <div className="space-y-1.5">
                        <div className="font-semibold text-xs text-red-900">{m.errorTitle || 'Error'}</div>
                        <div className="text-xs leading-relaxed">{m.content}</div>
                        {m.retryPrompt && (
                          <button
                            type="button"
                            disabled={streaming}
                            onClick={() => sendMessage(m.retryPrompt!)}
                            className="mt-1 inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white border border-red-200 hover:bg-red-100 text-red-800 text-[11px] font-semibold transition disabled:opacity-50"
                          >
                            <RefreshCw className="w-3 h-3" /> Retry message
                          </button>
                        )}
                      </div>
                    ) : m.content ? (
                      <SafeMarkdown text={m.content} />
                    ) : streaming && i === messages.length - 1 ? (
                      <span className="text-slate-500 italic text-xs">Thinking & calling MCP tools…</span>
                    ) : null}
                  </div>
                  {m.role === 'user' && (
                    <div className="w-7 h-7 rounded-lg bg-slate-200 text-slate-700 flex items-center justify-center shrink-0 mt-0.5">
                      <UserIcon className="w-4 h-4" />
                    </div>
                  )}
                </div>
              ))
            )}
            <div ref={bottomRef} />
          </div>

          {/* Input */}
          <div className="p-3 border-t border-slate-100 bg-slate-50/70">
            {lastMeta && (
              <div className="flex items-center justify-between text-[10px] text-slate-400 px-1 mb-1.5">
                <span>
                  {lastMeta.is_real_llm ? `Real LLM (${lastMeta.llm_provider})` : 'Mock planner'} · {lastMeta.latency_ms}ms
                </span>
                <span>Est. cost: ${lastMeta.estimated_cost_usd.toFixed(6)}</span>
              </div>
            )}
            <form
              onSubmit={(e) => {
                e.preventDefault()
                sendMessage(input)
              }}
              className="flex items-center gap-2"
            >
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                disabled={streaming}
                placeholder="Ask Genie to find dishes, edit cart, preview, or track an order…"
                className="flex-1 px-3.5 py-2.5 rounded-xl border border-slate-200 bg-white text-sm outline-none focus:border-orange-500 focus:ring-2 focus:ring-orange-100"
              />
              <button
                type="submit"
                disabled={streaming || !input.trim()}
                className="p-2.5 rounded-xl bg-orange-600 hover:bg-orange-700 text-white disabled:opacity-50 transition"
              >
                <Send className="w-4 h-4" />
              </button>
            </form>
          </div>
        </div>

        {/* Middle: MCP Tool Trace + Real Backend Safety & Validation Log */}
        <div className="lg:col-span-3 flex flex-col gap-3 min-h-[320px] overflow-hidden">
          <div className="flex-1 min-h-[160px] overflow-hidden">
            <ToolTracePanel traces={traces} />
          </div>
          <div className="shrink-0">
            <SafetyValidationPanel
              items={safetyItems}
              lastFailure={lastFailure}
              onDismissFailure={clearValidationFailure}
            />
          </div>
        </div>

        {/* Right: Live Cart */}
        <div className="lg:col-span-3 min-h-[260px]">
          <CartPanel onOrderPlaced={onOrderPlaced} />
        </div>
      </div>

      {/* In-app Delete Session Confirmation Dialog */}
      {confirmDeleteId && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-sm w-full shadow-2xl border border-slate-200 overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Trash2 className="w-4 h-4 text-red-600" />
                <h3 className="font-bold text-sm text-slate-900">Delete Chat Session?</h3>
              </div>
              <button
                onClick={() => setConfirmDeleteId(null)}
                disabled={deleting}
                className="text-slate-400 hover:text-slate-600"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="p-5 space-y-4">
              <p className="text-xs text-slate-600 leading-relaxed">
                This will permanently delete{' '}
                <strong className="text-slate-900">{sessionToDelete?.title || 'this active chat session'}</strong>{' '}
                and its message history. Your cart and placed orders will not be affected.
              </p>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={deleting}
                  onClick={() => setConfirmDeleteId(null)}
                  className="flex-1 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  disabled={deleting}
                  onClick={handleDeleteSession}
                  className="flex-1 py-2 rounded-xl bg-red-600 hover:bg-red-700 text-white text-xs font-semibold disabled:opacity-60"
                >
                  {deleting ? 'Deleting…' : 'Delete Session'}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  )
}
