import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { MessageSquare, MapPin, CheckCircle2, Clock } from 'lucide-react'
import { publicApi } from '../services/api'
import { useAuth } from '../hooks/useAuth'
import { LoadingState, ErrorAlert, EmptyState } from '../components/common/States'
import type { CitizenFeedbackItem } from '../types'

const STATUS_BADGE: Record<CitizenFeedbackItem['status'], string> = {
  new: 'bg-amber-100 text-amber-800',
  reviewed: 'bg-blue-100 text-blue-800',
  addressed: 'bg-emerald-100 text-emerald-800',
}

export function CitizenFeedbackPage() {
  const { user } = useAuth()
  const queryClient = useQueryClient()
  const [statusFilter, setStatusFilter] = useState<string>('')

  const canUpdate = user?.role === 'admin' || user?.role === 'analyst'

  const { data, isLoading, isError, refetch } = useQuery<{
    total: number
    items: CitizenFeedbackItem[]
  }>({
    queryKey: ['citizen-feedback', statusFilter],
    queryFn: async () =>
      (await publicApi.listFeedback({ status: statusFilter || undefined })).data,
  })

  const statusMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: 'new' | 'reviewed' | 'addressed' }) =>
      publicApi.updateFeedbackStatus(id, status),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['citizen-feedback'] })
    },
  })

  if (isLoading) return <LoadingState message="Loading citizen barrier reports..." />
  if (isError) {
    return (
      <ErrorAlert
        message="Could not load citizen feedback reports."
        onRetry={() => refetch()}
      />
    )
  }

  const items = data?.items || []

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Citizen Barrier Reports</h1>
          <p className="text-sm text-slate-600 mt-1">
            Real-world administrative hurdles submitted by citizens through the Public Citizen Portal.
          </p>
        </div>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          aria-label="Filter feedback by status"
          className="px-3 py-2 text-sm border border-slate-300 rounded-md bg-white focus:outline-none focus:ring-2 focus:ring-teal-600"
        >
          <option value="">All Statuses</option>
          <option value="new">New</option>
          <option value="reviewed">Reviewed</option>
          <option value="addressed">Addressed</option>
        </select>
      </div>

      {items.length === 0 ? (
        <EmptyState
          title="No citizen barrier reports found"
          description="Submissions from the Public Citizen Portal will appear here for analyst triage."
        />
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <div key={item.id} className="card p-5 space-y-3">
              <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="inline-flex items-center gap-1 text-xs font-medium px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 capitalize">
                      <MessageSquare className="w-3 h-3" />
                      {item.category}
                    </span>
                    <span
                      className={`text-xs font-medium px-2 py-0.5 rounded-full capitalize ${
                        STATUS_BADGE[item.status]
                      }`}
                    >
                      {item.status}
                    </span>
                    {item.location && (
                      <span className="inline-flex items-center gap-1 text-xs text-slate-500">
                        <MapPin className="w-3 h-3" />
                        {item.location}
                      </span>
                    )}
                  </div>
                  <h2 className="text-base font-semibold text-navy-900">{item.scheme_name}</h2>
                </div>

                <div className="flex items-center gap-2 text-xs text-slate-400 shrink-0">
                  <Clock className="w-3.5 h-3.5" />
                  {new Date(item.created_at).toLocaleString()}
                </div>
              </div>

              <p className="text-sm text-slate-700 leading-relaxed">{item.description}</p>

              {canUpdate && (
                <div className="pt-2 border-t border-slate-100 flex flex-wrap items-center gap-2">
                  <span className="text-xs text-slate-500 mr-1">Update status:</span>
                  {(['new', 'reviewed', 'addressed'] as const).map((s) => (
                    <button
                      key={s}
                      type="button"
                      disabled={item.status === s || statusMutation.isPending}
                      onClick={() => statusMutation.mutate({ id: item.id, status: s })}
                      className={`inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium rounded border transition-colors capitalize ${
                        item.status === s
                          ? 'bg-navy-800 text-white border-navy-800'
                          : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-50'
                      }`}
                    >
                      {item.status === s && <CheckCircle2 className="w-3 h-3" />}
                      {s}
                    </button>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
