import { Download, Smartphone, X } from 'lucide-react'
import { usePwaInstall } from '../../hooks/usePwaInstall'

interface PwaInstallButtonProps {
  variant?: 'card' | 'compact'
}

export function PwaInstallButton({ variant = 'card' }: PwaInstallButtonProps) {
  const { isInstalled, installHint, clearHint, triggerInstall } = usePwaInstall()

  if (isInstalled) return null

  if (variant === 'compact') {
    return (
      <div className="relative">
        <button
          type="button"
          onClick={triggerInstall}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-teal-600 hover:bg-teal-700 text-white rounded-md transition-colors"
          title="Install PolicyBridge AI App"
        >
          <Download className="w-3.5 h-3.5" />
          <span className="hidden sm:inline">Install App</span>
        </button>
        {installHint && (
          <div className="absolute right-0 mt-2 w-72 z-50 bg-white border border-slate-200 rounded-lg shadow-lg p-3 text-xs text-slate-700">
            <div className="flex items-start justify-between gap-2">
              <p>{installHint}</p>
              <button
                type="button"
                onClick={clearHint}
                className="text-slate-400 hover:text-slate-600 shrink-0"
                aria-label="Close install tip"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        )}
      </div>
    )
  }

  return (
    <div className="card p-4 bg-white/95 space-y-2.5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div className="flex items-center gap-3 min-w-0">
          <span className="w-9 h-9 rounded-lg bg-navy-50 text-navy-800 flex items-center justify-center shrink-0">
            <Smartphone className="w-4 h-4" />
          </span>
          <div className="min-w-0">
            <p className="text-sm font-semibold text-navy-900">Install PolicyBridge AI App</p>
            <p className="text-xs text-slate-500">
              Quick access on Desktop, Tablet, and Mobile
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={triggerInstall}
          className="inline-flex items-center justify-center gap-1.5 px-3.5 py-2 sm:py-1.5 text-xs font-medium bg-navy-800 hover:bg-navy-900 text-white rounded-md shrink-0 transition-colors w-full sm:w-auto"
        >
          <Download className="w-3.5 h-3.5" />
          Install App
        </button>
      </div>

      {installHint && (
        <div className="bg-slate-50 border border-slate-200 rounded-md p-2.5 text-xs text-slate-700 flex items-start justify-between gap-2">
          <span>{installHint}</span>
          <button
            type="button"
            onClick={clearHint}
            className="text-slate-400 hover:text-slate-600 shrink-0"
            aria-label="Dismiss"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      )}
    </div>
  )
}
