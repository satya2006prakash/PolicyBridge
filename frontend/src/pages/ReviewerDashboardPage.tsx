import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import {
  Clock,
  CheckCircle2,
  XCircle,
  RefreshCw,
  ClipboardCheck,
  ArrowRight,
} from 'lucide-react'
import { dashboardApi } from '../services/api'
import { useAuth } from '../hooks/useAuth'
import { LoadingState, ErrorAlert } from '../components/common/States'
import { StatusBadge } from '../components/common/StatusBadge'
import type { ReviewerDashboardStats } from '../types'

const CATEGORY_BADGE: Record<string, string> = {
  documentation: 'bg-slate-100 text-slate-700',
  eligibility: 'bg-red-100 text-red-700',
  procedural: 'bg-orange-100 text-orange-700',
  information: 'bg-blue-100 text-blue-700',
  accessibility: 'bg-purple-100 text-purple-700',
  coordination: 'bg-teal-100 text-teal-700',
  none: 'bg-slate-100 text-slate-500',
}

export function ReviewerDashboardPage() {
  const { user } = useAuth()

  const { data, isLoading, isError, error, refetch } = useQuery<ReviewerDashboardStats>({
    queryKey: ['reviewer-dashboard-stats'],
    queryFn: async () => (await dashboardApi.reviewerStats()).data,
  })

  if (isLoading) return <LoadingState message="Loading review queue metrics..." />

  if (isError) {
    const msg =
      (error as { response?: { data?: { detail?: string } }; message?: string })?.response?.data
        ?.detail || 'Could not load reviewer dashboard metrics.'
    return <ErrorAlert message={msg} onRetry={() => refetch()} />
  }

  const stats = data!

  const globalCards = [
    {
      label: 'Pending Reviews',
      value: stats.pending_reviews,
      icon: Clock,
      color: 'text-amber-700 bg-amber-50',
      to: '/reviews',
    },
    {
      label: 'Approved Findings',
      value: stats.approved_findings,
      icon: CheckCircle2,
      color: 'text-emerald-700 bg-emerald-50',
      to: '/findings?review_status=approved',
    },
    {
      label: 'Rejected Findings',
      value: stats.rejected_findings,
      icon: XCircle,
      color: 'text-red-700 bg-red-50',
      to: '/findings?review_status=rejected',
    },
    {
      label: 'Changes Requested',
      value: stats.changes_requested,
      icon: RefreshCw,
      color: 'text-orange-700 bg-orange-50',
      to: '/findings?review_status=changes_requested',
    },
  ]

  const myCards = [
    {
      label: 'My Total Reviews',
      value: stats.my_reviews_total,
      icon: ClipboardCheck,
      color: 'text-navy-700 bg-navy-50',
    },
    {
      label: 'My Approvals',
      value: stats.my_approved,
      icon: CheckCircle2,
      color: 'text-emerald-700 bg-emerald-50',
    },
    {
      label: 'My Rejections',
      value: stats.my_rejected,
      icon: XCircle,
      color: 'text-red-700 bg-red-50',
    },
    {
      label: 'My Changes Requested',
      value: stats.my_changes,
      icon: RefreshCw,
      color: 'text-orange-700 bg-orange-50',
    },
  ]

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Expert Reviewer Dashboard</h1>
          <p className="text-sm text-slate-600 mt-1">
            Welcome back, <span className="font-medium">{user?.name}</span> · Review queue and
            decision summary
          </p>
        </div>
        <Link
          to="/reviews"
          className="inline-flex items-center gap-2 px-4 py-2.5 bg-navy-800 hover:bg-navy-900 text-white text-sm font-medium rounded-md transition-colors shadow-xs"
        >
          <ClipboardCheck className="w-4 h-4" />
          Open Review Queue
        </Link>
      </div>

      {/* Platform-wide metrics */}
      <div>
        <h2 className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-3">
          Platform Review Status
        </h2>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
          {globalCards.map((card) => {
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
      </div>

      {/* My personal review stats */}
      <div>
        <h2 className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-3">
          My Review Activity
        </h2>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
          {myCards.map((card) => {
            const Icon = card.icon
            return (
              <div key={card.label} className="card p-5 flex flex-col justify-between">
                <div className="flex items-center justify-between mb-3">
                  <span className={`w-9 h-9 rounded-lg flex items-center justify-center ${card.color}`}>
                    <Icon className="w-5 h-5" />
                  </span>
                </div>
                <div>
                  <div className="text-2xl font-bold text-navy-900 tabular-nums">{card.value}</div>
                  <div className="text-xs font-medium text-slate-600 mt-1">{card.label}</div>
                </div>
              </div>
            )
          })}
        </div>
      </div>

      {/* Review Queue */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-navy-900">
            Review Queue{' '}
            {stats.pending_reviews > 0 && (
              <span className="ml-2 text-xs font-medium px-2 py-0.5 rounded-full bg-amber-100 text-amber-800">
                {stats.pending_reviews} pending
              </span>
            )}
          </h2>
          <Link
            to="/reviews"
            className="text-xs font-medium text-teal-700 hover:text-teal-600 inline-flex items-center gap-1"
          >
            Full review queue <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        {stats.review_queue.length === 0 ? (
          <div className="card p-8 text-center space-y-3">
            <CheckCircle2 className="w-8 h-8 text-emerald-300 mx-auto" />
            <p className="text-sm font-medium text-slate-600">Review queue is empty</p>
            <p className="text-xs text-slate-400">
              No findings are currently awaiting expert review. Great work!
            </p>
          </div>
        ) : (
          <div className="card overflow-hidden">
            <div className="divide-y divide-slate-100">
              {stats.review_queue.map((f) => (
                <div key={f.id} className="px-4 sm:px-5 py-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                  <div className="min-w-0 space-y-1">
                    <p className="text-sm font-medium text-navy-900">{f.title}</p>
                    <p className="text-xs text-slate-500 truncate">{f.document_title}</p>
                    <div className="flex items-center gap-2 flex-wrap">
                      <span
                        className={`text-xs font-medium px-2 py-0.5 rounded-full capitalize ${
                          CATEGORY_BADGE[f.category] || 'bg-slate-100 text-slate-600'
                        }`}
                      >
                        {f.category}
                      </span>
                      <StatusBadge status={f.confidence_label} type="confidence" />
                    </div>
                  </div>
                  <div className="flex items-center justify-between sm:justify-end gap-3 shrink-0 pt-2 sm:pt-0 border-t sm:border-t-0 border-slate-100">
                    <span className="text-xs text-slate-400">
                      {new Date(f.created_at).toLocaleDateString()}
                    </span>
                    <Link
                      to={`/findings/${f.id}`}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-navy-800 hover:bg-navy-900 text-white rounded-md transition-colors"
                    >
                      <ClipboardCheck className="w-3.5 h-3.5" />
                      Review
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {stats.pending_reviews > 5 && (
          <p className="text-xs text-slate-400 text-center">
            Showing 5 of {stats.pending_reviews} pending findings.{' '}
            <Link to="/reviews" className="text-teal-700 hover:underline">
              View all in Review Queue →
            </Link>
          </p>
        )}
      </section>
    </div>
  )
}
