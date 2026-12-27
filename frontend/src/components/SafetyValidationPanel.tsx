import { CheckCircle2, Clock, HelpCircle, ShieldAlert, ShieldCheck, X } from 'lucide-react'
import type { SafetyCheckStatus, SafetyValidationItem } from '../types'
import { extractBudgetDetailSummary, getFailureGuidance } from '../utils/safetyLog'

const STATUS_STYLE: Record<
  SafetyCheckStatus,
  { badge: string; row: string; icon: React.ReactNode }
> = {
  PASSED: {
    badge: 'bg-emerald-100 text-emerald-800 border-emerald-200',
    row: 'bg-emerald-50/40 border-emerald-100',
    icon: <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" />,
  },
  BLOCKED: {
    badge: 'bg-red-100 text-red-800 border-red-200',
    row: 'bg-red-50/70 border-red-200',
    icon: <ShieldAlert className="w-3.5 h-3.5 text-red-600 shrink-0" />,
  },
  PENDING: {
    badge: 'bg-amber-100 text-amber-800 border-amber-200',
    row: 'bg-amber-50/50 border-amber-200',
    icon: <Clock className="w-3.5 h-3.5 text-amber-600 shrink-0" />,
  },
  'NOT CHECKED': {
    badge: 'bg-slate-100 text-slate-600 border-slate-200',
    row: 'bg-slate-50/50 border-slate-100',
    icon: <HelpCircle className="w-3.5 h-3.5 text-slate-400 shrink-0" />,
  },
}

interface SafetyValidationPanelProps {
  items: SafetyValidationItem[]
  lastFailure?: {
    code: string
    action: string
    message: string
    details?: Record<string, unknown>
  } | null
  onDismissFailure?: () => void
}

export function SafetyValidationPanel({
  items,
  lastFailure,
  onDismissFailure,
}: SafetyValidationPanelProps) {
  const passedCount = items.filter((i) => i.status === 'PASSED').length
  const blockedCount = items.filter((i) => i.status === 'BLOCKED').length
  const pendingCount = items.filter((i) => i.status === 'PENDING').length
  const guidance = lastFailure ? getFailureGuidance(lastFailure.code) : null
  const budgetSummary = lastFailure ? extractBudgetDetailSummary(lastFailure.details) : null

  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-sm flex flex-col overflow-hidden">
      <div className="px-3.5 py-2.5 border-b border-slate-100 flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 min-w-0">
          <ShieldCheck className="w-4 h-4 text-emerald-600 shrink-0" />
          <h2 className="text-xs font-semibold text-slate-900 truncate">
            Safety &amp; Validation Log
          </h2>
        </div>
        <div className="flex items-center gap-1 text-[10px] font-semibold shrink-0">
          {passedCount > 0 && (
            <span className="px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200">
              {passedCount} Passed
            </span>
          )}
          {blockedCount > 0 && (
            <span className="px-1.5 py-0.5 rounded bg-red-50 text-red-700 border border-red-200">
              {blockedCount} Blocked
            </span>
          )}
          {pendingCount > 0 && (
            <span className="px-1.5 py-0.5 rounded bg-amber-50 text-amber-800 border border-amber-200">
              {pendingCount} Pending
            </span>
          )}
        </div>
      </div>

      <div className="p-2.5 space-y-2 overflow-y-auto scrollbar-thin max-h-[260px]">
        {lastFailure && guidance && (
          <div className="rounded-xl bg-red-50 border border-red-200 p-2.5 text-[11px] space-y-1">
            <div className="flex items-start justify-between gap-2">
              <div className="font-semibold text-red-900 flex items-center gap-1.5">
                <ShieldAlert className="w-3.5 h-3.5 shrink-0 text-red-600" />
                <span>Blocked by {guidance.validationLabel}</span>
              </div>
              {onDismissFailure && (
                <button
                  type="button"
                  onClick={onDismissFailure}
                  title="Dismiss"
                  className="text-red-400 hover:text-red-700"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
            <div className="font-mono text-[10px] text-red-700">
              {lastFailure.code} · {lastFailure.action}
              {budgetSummary ? ` · ${budgetSummary}` : ''}
            </div>
            <div className="text-red-800 leading-snug">{lastFailure.message}</div>
            <div className="text-red-900/90 leading-snug pt-0.5">
              <strong>How to fix:</strong> {guidance.correctionHint}
            </div>
            <div className="text-[10px] text-slate-600">Cart was left unchanged.</div>
          </div>
        )}

        <div className="space-y-1.5">
          {items.map((item) => {
            const st = STATUS_STYLE[item.status]
            return (
              <div
                key={item.id}
                className={`rounded-lg border px-2.5 py-1.5 space-y-0.5 ${st.row}`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 min-w-0">
                    {st.icon}
                    <span className="text-[11px] font-semibold text-slate-800 truncate">
                      {item.label}
                    </span>
                  </div>
                  <span
                    className={`text-[9px] font-bold uppercase px-1.5 py-0.5 rounded border shrink-0 ${st.badge}`}
                  >
                    {item.status}
                  </span>
                </div>
                <div className="text-[10px] text-slate-600 leading-snug pl-5">
                  {item.explanation}
                  {item.source ? (
                    <span className="text-slate-400 font-mono"> [{item.source}]</span>
                  ) : null}
                </div>
                {item.status === 'BLOCKED' && item.correctionHint && (
                  <div className="text-[10px] text-red-800 leading-snug pl-5">
                    <strong>Fix:</strong> {item.correctionHint}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
