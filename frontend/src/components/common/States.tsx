import type { ReactNode } from 'react'
import { AlertCircle, AlertTriangle, Inbox, Loader2 } from 'lucide-react'

export function AiDisclaimerBanner({ compact = false }: { compact?: boolean }) {
  return (
    <div className="ai-notice" role="status" aria-live="polite">
      <AlertTriangle className="w-4 h-4 text-amber-700 shrink-0" />
      <span>
        <strong>Notice:</strong> AI-generated analysis is preliminary and requires expert review.{' '}
        {!compact && 'Findings do not constitute legal advice or official government decisions.'}
      </span>
    </div>
  )
}

export function LoadingState({ message = 'Loading...' }: { message?: string }) {
  return (
    <div className="flex flex-col items-center justify-center py-16 text-slate-500">
      <Loader2 className="w-8 h-8 animate-spin text-teal-600 mb-3" />
      <p className="text-sm font-medium">{message}</p>
    </div>
  )
}

export function EmptyState({
  title,
  description,
  action,
  icon,
}: {
  title: string
  description: string
  action?: ReactNode
  icon?: ReactNode
}) {
  return (
    <div className="card p-10 flex flex-col items-center justify-center text-center">
      <div className="w-12 h-12 rounded-full bg-slate-100 flex items-center justify-center text-slate-500 mb-4">
        {icon || <Inbox className="w-6 h-6" />}
      </div>
      <h3 className="text-base font-semibold text-navy-900 mb-1">{title}</h3>
      <p className="text-sm text-slate-600 max-w-md mb-5">{description}</p>
      {action}
    </div>
  )
}

export function ErrorAlert({
  message,
  title = 'Unable to load data',
  onRetry,
}: {
  message: string
  title?: string
  onRetry?: () => void
}) {
  return (
    <div className="bg-red-50 border border-red-200 rounded-lg p-4 flex items-start justify-between gap-4 text-red-900" role="alert">
      <div className="flex items-start gap-3">
        <AlertCircle className="w-5 h-5 text-red-600 shrink-0 mt-0.5" />
        <div>
          <p className="text-sm font-semibold">{title}</p>
          <p className="text-sm text-red-700 mt-0.5">{message}</p>
        </div>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="px-3 py-1.5 text-xs font-medium bg-white border border-red-300 text-red-700 rounded hover:bg-red-50 shrink-0"
        >
          Retry
        </button>
      )}
    </div>
  )
}
