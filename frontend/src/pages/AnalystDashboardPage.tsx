import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import {
  FileText,
  CheckCircle2,
  ShieldAlert,
  Clock,
  Award,
  FilePlus2,
  ArrowRight,
  XCircle,
  RefreshCw,
  PenLine,
} from 'lucide-react'
import { dashboardApi } from '../services/api'
import { useAuth } from '../hooks/useAuth'
import { LoadingState, ErrorAlert } from '../components/common/States'
import { StatusBadge } from '../components/common/StatusBadge'
import type { AnalystDashboardStats } from '../types'

export function AnalystDashboardPage() {
  const { user } = useAuth()

  const { data, isLoading, isError, error, refetch } = useQuery<AnalystDashboardStats>({
    queryKey: ['analyst-dashboard-stats'],
    queryFn: async () => (await dashboardApi.analystStats()).data,
  })

  if (isLoading) return <LoadingState message="Loading your workspace metrics..." />

  if (isError) {
    const msg =
      (error as { response?: { data?: { detail?: string } }; message?: string })?.response?.data
        ?.detail || 'Could not load analyst dashboard metrics.'
    return <ErrorAlert message={msg} onRetry={() => refetch()} />
  }

  const stats = data!

  const metricCards = [
    {
      label: 'My Uploaded Documents',
      value: stats.my_documents,
      icon: FileText,
      color: 'text-navy-700 bg-navy-50',
      to: '/documents',
    },
    {
      label: 'Analyses Completed',
      value: stats.completed_analyses,
      icon: CheckCircle2,
      color: 'text-teal-700 bg-teal-50',
      to: '/documents',
    },
    {
      label: 'Barriers Identified',
      value: stats.barriers_identified,
      icon: ShieldAlert,
      color: 'text-amber-700 bg-amber-50',
      to: '/findings',
    },
    {
      label: 'Draft Findings',
      value: stats.draft_findings,
      icon: PenLine,
      color: 'text-slate-700 bg-slate-100',
      to: '/findings',
    },
    {
      label: 'Submitted for Review',
      value: stats.submitted_for_review,
      icon: Clock,
      color: 'text-blue-700 bg-blue-50',
      to: '/findings',
    },
    {
      label: 'Approved Findings',
      value: stats.approved_findings,
      icon: Award,
      color: 'text-emerald-700 bg-emerald-50',
      to: '/findings?review_status=approved',
    },
  ]

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Policy Analyst Dashboard</h1>
          <p className="text-sm text-slate-600 mt-1">
            Welcome back, <span className="font-medium">{user?.name}</span> · Your policy analysis
            workspace
          </p>
        </div>
        <Link
          to="/analysis/new"
          className="inline-flex items-center gap-2 px-4 py-2.5 bg-navy-800 hover:bg-navy-900 text-white text-sm font-medium rounded-md transition-colors shadow-xs"
        >
          <FilePlus2 className="w-4 h-4" />
          Upload New Policy
        </Link>
      </div>

      {/* Metrics Grid */}
      <div className="grid grid-cols-2 md:grid-cols-3 gap-3 sm:gap-4">
        {metricCards.map((card) => {
          const Icon = card.icon
          return (
            <Link
              key={card.label}
              to={card.to}
              className="card p-5 hover:border-teal-600/40 transition-colors flex flex-col justify-between"
            >
              <div className="flex items-center justify-between mb-3">
                <span className={`w-9 h-9 rounded-lg flex items-center justify-center ${card.color}`}>
                  <Icon className="w-5 h-5" />
                </span>
              </div>
              <div>
                <div className="text-2xl font-bold text-navy-900 tabular-nums">{card.value}</div>
                <div className="text-xs font-medium text-slate-600 mt-1">{card.label}</div>
              </div>
            </Link>
          )
        })}
      </div>

      {/* Review feedback summary */}
      {(stats.rejected_findings > 0 || stats.changes_requested > 0) && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {stats.rejected_findings > 0 && (
            <div className="card p-4 flex items-center gap-3 border-red-200">
              <span className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0 text-red-700 bg-red-50">
                <XCircle className="w-4 h-4" />
              </span>
              <div>
                <div className="text-xl font-bold text-navy-900 tabular-nums">
                  {stats.rejected_findings}
                </div>
                <div className="text-xs text-slate-500">Rejected — Needs revision</div>
              </div>
            </div>
          )}
          {stats.changes_requested > 0 && (
            <div className="card p-4 flex items-center gap-3 border-orange-200">
              <span className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0 text-orange-700 bg-orange-50">
                <RefreshCw className="w-4 h-4" />
              </span>
              <div>
                <div className="text-xl font-bold text-navy-900 tabular-nums">
                  {stats.changes_requested}
                </div>
                <div className="text-xs text-slate-500">Changes Requested by Reviewer</div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Recent Analyses */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-navy-900">Recent Analyses</h2>
          <Link
            to="/documents"
            className="text-xs font-medium text-teal-700 hover:text-teal-600 inline-flex items-center gap-1"
          >
            View document library <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        {stats.recent_analyses.length === 0 ? (
          <div className="card p-8 text-center space-y-3">
            <ShieldAlert className="w-8 h-8 text-slate-300 mx-auto" />
            <p className="text-sm font-medium text-slate-600">No analyses yet</p>
            <p className="text-xs text-slate-400">
              Upload an official policy PDF to begin your first structured barrier analysis.
            </p>
            <Link
              to="/analysis/new"
              className="inline-flex items-center gap-2 px-4 py-2 bg-navy-800 hover:bg-navy-900 text-white text-sm font-medium rounded-md"
            >
              <FilePlus2 className="w-4 h-4" />
              Start First Analysis
            </Link>
          </div>
        ) : (
          <div className="card overflow-hidden">
            {/* Mobile card list */}
            <div className="divide-y divide-slate-200 md:hidden">
              {stats.recent_analyses.map((a) => (
                <div key={a.id} className="p-4 space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-sm font-medium text-navy-900">{a.document_title}</p>
                    <StatusBadge status={a.status} type="processing" />
                  </div>
                  <div className="flex items-center justify-between text-xs text-slate-500">
                    <span>{new Date(a.created_at).toLocaleDateString()}</span>
                    <Link
                      to={`/analyses/${a.id}`}
                      className="font-medium text-teal-700 hover:text-teal-600"
                    >
                      Open Workspace →
                    </Link>
                  </div>
                </div>
              ))}
            </div>

            {/* Tablet & Desktop table */}
            <div className="hidden md:block overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-left text-xs font-semibold text-slate-600 uppercase tracking-wider">
                  <tr>
                    <th className="px-5 py-3">Policy Document</th>
                    <th className="px-5 py-3">Status</th>
                    <th className="px-5 py-3">Started</th>
                    <th className="px-5 py-3">Completed</th>
                    <th className="px-5 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 bg-white">
                  {stats.recent_analyses.map((a) => (
                    <tr key={a.id} className="hover:bg-slate-50">
                      <td className="px-5 py-3.5 font-medium text-navy-900">{a.document_title}</td>
                      <td className="px-5 py-3.5">
                        <StatusBadge status={a.status} type="processing" />
                      </td>
                      <td className="px-5 py-3.5 text-slate-600 text-xs">
                        {new Date(a.created_at).toLocaleString()}
                      </td>
                      <td className="px-5 py-3.5 text-slate-600 text-xs">
                        {a.completed_at ? new Date(a.completed_at).toLocaleString() : '—'}
                      </td>
                      <td className="px-5 py-3.5 text-right">
                        <Link
                          to={`/analyses/${a.id}`}
                          className="text-xs font-medium text-teal-700 hover:text-teal-600"
                        >
                          Open Workspace →
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>
    </div>
  )
}
