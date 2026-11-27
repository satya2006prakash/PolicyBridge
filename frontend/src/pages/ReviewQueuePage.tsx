import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { ClipboardCheck, Check, X, RotateCcw, ArrowRight } from 'lucide-react'
import { reviewsApi } from '../services/api'
import { LoadingState, EmptyState, ErrorAlert } from '../components/common/States'
import { StatusBadge } from '../components/common/StatusBadge'

interface QueueItem {
  id: string
  category: string
  title: string
  confidence_label: string
  evidence_status: string
  review_status: string
  created_at: string
  requirement?: { title: string; page_number?: number }
}

export function ReviewQueuePage() {
  const queryClient = useQueryClient()
  const [comments, setComments] = useState<Record<string, string>>({})
  const [actionError, setActionError] = useState<string | null>(null)

  const { data: queue = [], isLoading, isError, error, refetch } = useQuery<QueueItem[]>({
    queryKey: ['review-queue'],
    queryFn: async () => (await reviewsApi.queue()).data,
  })

  const reviewMutation = useMutation({
    mutationFn: ({ findingId, decision, comment }: { findingId: string; decision: string; comment?: string }) =>
      reviewsApi.submit(findingId, decision, comment),
    onSuccess: () => {
      setActionError(null)
      queryClient.invalidateQueries({ queryKey: ['review-queue'] })
      queryClient.invalidateQueries({ queryKey: ['findings'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-stats'] })
    },
    onError: (err: unknown) => {
      setActionError((err as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Review submission failed.')
    },
  })

  const submitDecision = (findingId: string, decision: 'approve' | 'reject' | 'request_changes') => {
    const comment = (comments[findingId] || '').trim()
    if ((decision === 'reject' || decision === 'request_changes') && !comment) {
      setActionError('A reviewer comment is required when rejecting or requesting changes.')
      return
    }
    reviewMutation.mutate({ findingId, decision, comment: comment || undefined })
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Expert Review Queue</h1>
        <p className="text-sm text-slate-600 mt-1">
          Evaluate evidence-linked findings submitted by analysts before inclusion in reviewed reports.
        </p>
      </div>

      {actionError && <ErrorAlert message={actionError} />}

      {isLoading ? (
        <LoadingState message="Loading review queue..." />
      ) : isError ? (
        <ErrorAlert
          message={(error as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Unable to load review queue.'}
          onRetry={() => refetch()}
        />
      ) : queue.length === 0 ? (
        <EmptyState
          title="Review queue is empty"
          description="No findings are currently awaiting expert review."
          icon={<ClipboardCheck className="w-6 h-6" />}
        />
      ) : (
        <div className="space-y-4">
          {queue.map((item) => (
            <div key={item.id} className="card p-5 space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
                <div>
                  <Link to={`/findings/${item.id}`} className="text-base font-semibold text-navy-900 hover:text-teal-700">
                    {item.title}
                  </Link>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Requirement: {item.requirement?.title || '—'}
                    {item.requirement?.page_number ? ` (Page ${item.requirement.page_number})` : ''}
                  </p>
                </div>
                <Link to={`/findings/${item.id}`} className="inline-flex items-center gap-1 text-xs font-medium text-teal-700">
                  Inspect Source & Safeguards <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>

              <div className="flex flex-wrap gap-2">
                <StatusBadge status={item.category} type="category" />
                <StatusBadge status={item.evidence_status} type="evidence" />
                <StatusBadge status={item.confidence_label} type="confidence" />
              </div>

              <div className="space-y-2 pt-2 border-t border-slate-100">
                <label className="block text-xs font-medium text-slate-700">
                  Reviewer Comment (mandatory for Reject or Request Changes)
                </label>
                <textarea
                  rows={2}
                  value={comments[item.id] || ''}
                  onChange={(e) => setComments((prev) => ({ ...prev, [item.id]: e.target.value }))}
                  placeholder="Record evaluation rationale, verification notes, or requested revisions..."
                  className="w-full px-3 py-2 text-xs border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-teal-600"
                />
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => submitDecision(item.id, 'approve')}
                    disabled={reviewMutation.isPending}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-emerald-700 hover:bg-emerald-800 text-white rounded"
                  >
                    <Check className="w-3.5 h-3.5" /> Approve
                  </button>
                  <button
                    type="button"
                    onClick={() => submitDecision(item.id, 'request_changes')}
                    disabled={reviewMutation.isPending}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-amber-600 hover:bg-amber-700 text-white rounded"
                  >
                    <RotateCcw className="w-3.5 h-3.5" /> Request Changes
                  </button>
                  <button
                    type="button"
                    onClick={() => submitDecision(item.id, 'reject')}
                    disabled={reviewMutation.isPending}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-red-700 hover:bg-red-800 text-white rounded"
                  >
                    <X className="w-3.5 h-3.5" /> Reject
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
