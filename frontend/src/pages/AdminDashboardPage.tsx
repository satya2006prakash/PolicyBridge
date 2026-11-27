import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import {
  Users,
  FileText,
  CheckCircle2,
  Clock,
  ShieldAlert,
  UserCog,
  FilePlus2,
  ArrowRight,
  XCircle,
  RefreshCw,
} from 'lucide-react'
import { dashboardApi } from '../services/api'
import { useAuth } from '../hooks/useAuth'
import { LoadingState, ErrorAlert } from '../components/common/States'
import { StatusBadge } from '../components/common/StatusBadge'
import type { AdminDashboardStats, UserRole } from '../types'

const ROLE_BADGE: Record<UserRole, string> = {
  admin: 'bg-purple-100 text-purple-800',
  analyst: 'bg-teal-100 text-teal-800',
  reviewer: 'bg-blue-100 text-blue-800',
}

export function AdminDashboardPage() {
  const { user } = useAuth()

  const { data, isLoading, isError, error, refetch } = useQuery<AdminDashboardStats>({
    queryKey: ['admin-dashboard-stats'],
    queryFn: async () => (await dashboardApi.adminStats()).data,
  })

  if (isLoading) return <LoadingState message="Loading platform metrics..." />

  if (isError) {
    const msg =
      (error as { response?: { data?: { detail?: string } }; message?: string })?.response?.data
        ?.detail || 'Could not load admin dashboard metrics.'
    return <ErrorAlert message={msg} onRetry={() => refetch()} />
  }

  const stats = data!

  const metricCards = [
    {
      label: 'Total Active Users',
      value: stats.total_users,
      icon: Users,
      color: 'text-purple-700 bg-purple-50',
      to: '/users',
    },
    {
      label: 'Policy Analysts',
      value: stats.total_analysts,
      icon: FilePlus2,
      color: 'text-teal-700 bg-teal-50',
      to: '/users',
    },
    {
      label: 'Expert Reviewers',
      value: stats.total_reviewers,
      icon: UserCog,
      color: 'text-blue-700 bg-blue-50',
      to: '/users',
    },
    {
      label: 'Uploaded Documents',
      value: stats.total_documents,
      icon: FileText,
      color: 'text-navy-700 bg-navy-50',
      to: '/documents',
    },
    {
      label: 'Analyses Completed',
      value: stats.analyses_completed,
      icon: CheckCircle2,
      color: 'text-emerald-700 bg-emerald-50',
      to: '/documents',
    },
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
      color: 'text-green-700 bg-green-50',
      to: '/findings',
    },
    {
      label: 'Barriers Identified',
      value: stats.total_findings,
      icon: ShieldAlert,
      color: 'text-red-700 bg-red-50',
      to: '/findings',
    },
  ]

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Admin Dashboard</h1>
          <p className="text-sm text-slate-600 mt-1">
            Welcome back, <span className="font-medium">{user?.name}</span> · Full platform
            management overview
          </p>
        </div>
        <Link
          to="/users"
          className="inline-flex items-center gap-2 px-4 py-2.5 bg-navy-800 hover:bg-navy-900 text-white text-sm font-medium rounded-md transition-colors shadow-xs"
        >
          <Users className="w-4 h-4" />
          Manage Users
        </Link>
      </div>

      {/* Metrics Grid */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 sm:gap-4">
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

      {/* Review status breakdown */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {[
          { label: 'Drafts', value: stats.draft_findings, color: 'text-slate-600 bg-slate-50', icon: FileText },
          { label: 'Pending Review', value: stats.pending_reviews, color: 'text-amber-700 bg-amber-50', icon: Clock },
          { label: 'Changes Requested', value: stats.changes_requested, color: 'text-orange-700 bg-orange-50', icon: RefreshCw },
          { label: 'Rejected', value: stats.rejected_findings, color: 'text-red-700 bg-red-50', icon: XCircle },
        ].map((s) => {
          const Icon = s.icon
          return (
            <div key={s.label} className="card p-4 flex items-center gap-3">
              <span className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 ${s.color}`}>
                <Icon className="w-4 h-4" />
              </span>
              <div>
                <div className="text-xl font-bold text-navy-900 tabular-nums">{s.value}</div>
                <div className="text-xs text-slate-500">{s.label}</div>
              </div>
            </div>
          )
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Recent Analyses */}
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-navy-900">Recent Analyses</h2>
            <Link
              to="/documents"
              className="text-xs font-medium text-teal-700 hover:text-teal-600 inline-flex items-center gap-1"
            >
              All documents <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
          <div className="card overflow-hidden">
            {stats.recent_analyses.length === 0 ? (
              <p className="p-5 text-sm text-slate-500">No analyses yet.</p>
            ) : (
              <div className="divide-y divide-slate-100">
                {stats.recent_analyses.map((a) => (
                  <div key={a.id} className="px-4 sm:px-5 py-3.5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                    <div className="min-w-0">
                      <p className="text-sm font-medium text-navy-900 truncate">{a.document_title}</p>
                      <p className="text-xs text-slate-500 mt-0.5">by {a.uploader_name}</p>
                    </div>
                    <div className="flex items-center justify-between sm:justify-end gap-3 shrink-0">
                      <StatusBadge status={a.status} type="processing" />
                      <Link
                        to={`/analyses/${a.id}`}
                        className="text-xs text-teal-700 hover:text-teal-600 font-medium"
                      >
                        Open →
                      </Link>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>

        {/* Recently Created Users */}
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-navy-900">Recently Created Accounts</h2>
            <Link
              to="/users"
              className="text-xs font-medium text-teal-700 hover:text-teal-600 inline-flex items-center gap-1"
            >
              All users <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
          <div className="card overflow-hidden">
            {stats.recent_users.length === 0 ? (
              <p className="p-5 text-sm text-slate-500">No users yet.</p>
            ) : (
              <div className="divide-y divide-slate-100">
                {stats.recent_users.map((u) => (
                  <div key={u.id} className="px-4 sm:px-5 py-3.5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                    <div className="min-w-0">
                      <p className="text-sm font-medium text-navy-900 truncate">{u.name}</p>
                      <p className="text-xs text-slate-500 truncate">{u.email}</p>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <span
                        className={`text-xs font-medium px-2 py-0.5 rounded-full capitalize ${ROLE_BADGE[u.role]}`}
                      >
                        {u.role}
                      </span>
                      {!u.is_active && (
                        <span className="text-xs text-red-600 font-medium">Inactive</span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  )
}
