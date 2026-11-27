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
} from 'lucide-react'
import { dashboardApi } from '../services/api'
import { useAuth } from '../hooks/useAuth'
import { LoadingState, EmptyState, ErrorAlert } from '../components/common/States'
import { StatusBadge } from '../components/common/StatusBadge'
import type { DashboardStats } from '../types'

export function DashboardPage() {
  const { user } = useAuth()
  const canCreate = user?.role === 'admin' || user?.role === 'analyst'

  const { data, isLoading, isError, error, refetch } = useQuery<DashboardStats>({
    queryKey: ['dashboard-stats'],
    queryFn: async () => (await dashboardApi.stats()).data,
  })

  if (isLoading) {
    return <LoadingState message="Loading workspace metrics..." />
  }

  if (isError) {
    const msg = (error as { response?: { data?: { detail?: string } }; message?: string })
      ?.response?.data?.detail || 'Could not retrieve dashboard metrics from backend.'
    return (
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-navy-900">Workspace Dashboard</h1>
            <p className="text-sm text-slate-600 mt-1">Policy analysis overview and review pipeline status</p>
          </div>
          {canCreate && (
            <Link
              to="/analysis/new"
              className="inline-flex items-center gap-2 px-4 py-2.5 bg-navy-800 hover:bg-navy-900 text-white text-sm font-medium rounded-md transition-colors"
            >
              <FilePlus2 className="w-4 h-4" />
              New Policy Analysis
            </Link>
          )}
        </div>
        <ErrorAlert message={msg} onRetry={() => refetch()} />
      </div>
    )
  }

  const stats = data || {
    total_documents: 0,
    analyses_completed: 0,
    potential_barriers_identified: 0,
    findings_awaiting_review: 0,
    approved_recommendations: 0,
    recent_analyses: [],
  }

  const metricCards = [
    {
      label: 'Uploaded Documents',
      value: stats.total_documents,
      icon: FileText,
      to: '/documents',
      color: 'text-navy-700 bg-navy-50',
    },
    {
      label: 'Analyses Completed',
      value: stats.analyses_completed,
      icon: CheckCircle2,
      to: '/documents',
      color: 'text-teal-700 bg-teal-50',
    },
    {
      label: 'Potential Barriers Identified',
      value: stats.potential_barriers_identified,
      icon: ShieldAlert,
      to: '/findings',
      color: 'text-amber-700 bg-amber-50',
    },
    {
      label: 'Findings Awaiting Review',
      value: stats.findings_awaiting_review,
      icon: Clock,
      to: user?.role === 'analyst' ? '/findings' : '/reviews',
      color: 'text-blue-700 bg-blue-50',
    },
    {
      label: 'Approved Recommendations',
      value: stats.approved_recommendations,
      icon: Award,
      to: '/findings?review_status=approved',
      color: 'text-emerald-700 bg-emerald-50',
    },
  ]

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Workspace Dashboard</h1>
          <p className="text-sm text-slate-600 mt-1">
            Live database summary of policy documents, barrier assessments, and human review decisions.
          </p>
        </div>
        {canCreate && (
          <Link
            to="/analysis/new"
            className="inline-flex items-center justify-center gap-2 px-4 py-2.5 bg-navy-800 hover:bg-navy-900 text-white text-sm font-medium rounded-md transition-colors shadow-xs"
          >
            <FilePlus2 className="w-4 h-4" />
            New Policy Analysis
          </Link>
        )}
      </div>

      {/* Metrics Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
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

      {/* Recent Analyses */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-navy-900">Recent Analyses</h2>
          <Link to="/documents" className="text-xs font-medium text-teal-700 hover:text-teal-600 inline-flex items-center gap-1">
            View document library <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        {stats.recent_analyses.length === 0 ? (
          <EmptyState
            title="No policy analyses run yet"
            description={
              canCreate
                ? 'Upload an official policy PDF document, verify its extracted text, and run your first structured barrier analysis.'
                : 'No analyses have been completed yet. Analysts can upload policy documents to begin.'
            }
            action={
              canCreate ? (
                <Link
                  to="/analysis/new"
                  className="inline-flex items-center gap-2 px-4 py-2 bg-navy-800 hover:bg-navy-900 text-white text-sm font-medium rounded-md"
                >
                  <FilePlus2 className="w-4 h-4" />
                  Start First Analysis
                </Link>
              ) : undefined
            }
          />
        ) : (
          <div className="card overflow-hidden">
            <div className="overflow-x-auto">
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
