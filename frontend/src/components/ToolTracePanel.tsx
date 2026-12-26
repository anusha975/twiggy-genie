import { useState } from 'react'
import { CheckCircle2, ChevronDown, ChevronRight, Terminal, XCircle } from 'lucide-react'
import type { ToolTraceItem } from '../types'

export function ToolTracePanel({ traces }: { traces: ToolTraceItem[] }) {
  const [openIdx, setOpenIdx] = useState<number | null>(null)

  return (
    <div className="bg-slate-900 text-slate-100 rounded-2xl border border-slate-800 flex flex-col h-full overflow-hidden">
      <div className="px-4 py-3 border-b border-slate-800 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Terminal className="w-4 h-4 text-orange-400" />
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-200">
            MCP Tool Trace
          </h2>
        </div>
        <span className="text-[11px] text-slate-400">{traces.length} calls</span>
      </div>

      <div className="flex-1 overflow-y-auto scrollbar-thin p-3 space-y-2">
        {traces.length === 0 ? (
          <div className="text-center py-10 text-slate-500 text-xs">
            Send a message to Genie to inspect live MCP tool calls (`search_restaurants`, `get_menu`,
            `add_to_cart`, `preview_order`, `place_order`, etc.).
          </div>
        ) : (
          traces.map((t, idx) => {
            const isOpen = openIdx === idx
            return (
              <div key={idx} className="rounded-xl bg-slate-800/80 border border-slate-700/70 overflow-hidden">
                <button
                  onClick={() => setOpenIdx(isOpen ? null : idx)}
                  className="w-full px-3 py-2 flex items-center gap-2 text-left hover:bg-slate-800 transition"
                >
                  {isOpen ? (
                    <ChevronDown className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                  ) : (
                    <ChevronRight className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                  )}
                  {t.ok ? (
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                  ) : (
                    <XCircle className="w-3.5 h-3.5 text-red-400 shrink-0" />
                  )}
                  <span className="text-xs font-mono font-semibold text-orange-300 truncate">{t.tool}</span>
                  <span className="ml-auto text-[10px] text-slate-400 shrink-0">
                    {t.duration_ms ? `${t.duration_ms}ms` : ''}
                  </span>
                </button>
                {isOpen && (
                  <div className="px-3 pb-3 pt-1 border-t border-slate-700/60 space-y-2 text-[11px] font-mono">
                    <div>
                      <div className="text-slate-400 mb-0.5">args ({t.transport || 'mcp'}):</div>
                      <pre className="bg-slate-950 p-2 rounded-lg overflow-x-auto text-sky-300">
                        {JSON.stringify(t.args, null, 2)}
                      </pre>
                    </div>
                    {t.code && (
                      <div className="text-red-300">code: {t.code}</div>
                    )}
                    {t.result && (
                      <div>
                        <div className="text-slate-400 mb-0.5">result:</div>
                        <pre className="bg-slate-950 p-2 rounded-lg overflow-x-auto max-h-48 text-emerald-300">
                          {JSON.stringify(t.result, null, 2)}
                        </pre>
                      </div>
                    )}
                  </div>
                )}
              </div>
            )
          })
        )}
      </div>
    </div>
  )
}
