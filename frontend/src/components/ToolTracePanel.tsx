import { useState } from 'react'
import { CheckCircle2, ChevronDown, ChevronRight, ShieldAlert, Terminal } from 'lucide-react'
import type { ToolTraceItem } from '../types'
import { getFailureGuidance } from '../utils/safetyLog'

export function ToolTracePanel({ traces }: { traces: ToolTraceItem[] }) {
  const [openIdx, setOpenIdx] = useState<number | null>(null)
  const okCount = traces.filter((t) => t.ok).length
  const blockedCount = traces.length - okCount

  return (
    <div className="bg-slate-900 text-slate-100 rounded-2xl border border-slate-800 flex flex-col h-full overflow-hidden">
      <div className="px-4 py-3 border-b border-slate-800 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Terminal className="w-4 h-4 text-orange-400" />
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-200">
            MCP Tool Trace
          </h2>
        </div>
        <div className="flex items-center gap-1.5 text-[10px] font-semibold">
          <span className="text-slate-400">{traces.length} calls</span>
          {okCount > 0 && (
            <span className="px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
              {okCount} OK
            </span>
          )}
          {blockedCount > 0 && (
            <span className="px-1.5 py-0.5 rounded bg-red-500/15 text-red-300 border border-red-500/30">
              {blockedCount} blocked
            </span>
          )}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto scrollbar-thin p-3 space-y-2">
        {traces.length === 0 ? (
          <div className="text-center py-10 text-slate-500 text-xs space-y-1.5">
            <div>No tool calls yet in this session.</div>
            <div>
              Try a Safe Demo Scenario to inspect live MCP tool names, inputs, results, and
              backend guardrail blocks.
            </div>
          </div>
        ) : (
          traces.map((t, idx) => {
            const isOpen = openIdx === idx
            return (
              <div
                key={idx}
                className={`rounded-xl overflow-hidden border ${
                  t.ok
                    ? 'bg-slate-800/80 border-slate-700/70'
                    : 'bg-red-950/40 border-red-700/60'
                }`}
              >
                <button
                  onClick={() => setOpenIdx(isOpen ? null : idx)}
                  className="w-full px-3 py-2 flex items-center gap-2 text-left hover:bg-slate-800/80 transition"
                >
                  {isOpen ? (
                    <ChevronDown className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                  ) : (
                    <ChevronRight className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                  )}
                  {t.ok ? (
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                  ) : (
                    <ShieldAlert className="w-3.5 h-3.5 text-red-400 shrink-0" />
                  )}
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-1.5">
                      <span className="text-xs font-mono font-semibold text-orange-300 truncate">
                        {t.tool}
                      </span>
                      <span
                        className={`text-[9px] font-bold uppercase px-1.5 py-0.5 rounded shrink-0 ${
                          t.ok
                            ? 'bg-emerald-500/20 text-emerald-300'
                            : 'bg-red-500/25 text-red-200'
                        }`}
                      >
                        {t.ok ? 'OK' : 'BLOCKED'}
                      </span>
                    </div>
                    {!t.ok && t.code && (
                      <div className="text-[10px] font-mono text-red-300 truncate mt-0.5">
                        Guardrail: {t.code}
                      </div>
                    )}
                  </div>
                  <span className="text-[10px] text-slate-400 shrink-0">
                    {t.duration_ms ? `${t.duration_ms}ms` : ''}
                  </span>
                </button>
                {isOpen && (
                  <div className="px-3 pb-3 pt-1.5 border-t border-slate-700/60 space-y-2 text-[11px] font-mono">
                    <div className="flex items-center justify-between text-[10px] text-slate-400">
                      <span>Transport: {t.transport || 'mcp'}</span>
                      <span className={t.ok ? 'text-emerald-300' : 'text-red-300'}>
                        Status: {t.ok ? 'Allowed' : `Blocked${t.code ? ` (${t.code})` : ''}`}
                      </span>
                    </div>
                    <div>
                      <div className="text-slate-400 mb-0.5">Inputs (args):</div>
                      <pre className="bg-slate-950 p-2 rounded-lg overflow-x-auto text-sky-300">
                        {JSON.stringify(t.args, null, 2)}
                      </pre>
                    </div>
                    {t.result && (
                      <div>
                        <div className="text-slate-400 mb-0.5">
                          {t.ok ? 'Result:' : 'Block details / reason:'}
                        </div>
                        <pre
                          className={`bg-slate-950 p-2 rounded-lg overflow-x-auto max-h-48 ${
                            t.ok ? 'text-emerald-300' : 'text-red-200'
                          }`}
                        >
                          {JSON.stringify(t.result, null, 2)}
                        </pre>
                      </div>
                    )}
                    {!t.ok && t.code && (
                      <div className="font-sans text-[10px] bg-red-950/80 border border-red-700/60 text-red-100 rounded-lg p-2 leading-snug">
                        <strong>{getFailureGuidance(t.code).validationLabel}:</strong>{' '}
                        {getFailureGuidance(t.code).correctionHint} Cart was not modified.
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
