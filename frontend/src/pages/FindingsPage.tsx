import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router-dom'
import { ShieldAlert, ArrowRight } from 'lucide-react'
import { findingsApi } from '../services/api'
import { LoadingState, EmptyState, ErrorAlert } from '../components/common/States'
import { StatusBadge } from '../components/common/StatusBadge'
import type { BarrierFinding } from '../types'

export function FindingsPage() {
  const [searchParams] = useSearchParams()
  const [category, setCategory] = useState('')
  const [confidence, setConfidence] = useState('')
  const [reviewStatus, setReviewStatus] = useState(searchParams.get('review_status') || '')

  const { data, isLoading, isError, error, refetch } = useQuery<{ items: BarrierFinding[]; total: number }>({
    queryKey: ['findings', category, confidence, reviewStatus],
    queryFn: async () => {
      const res = await findingsApi.list({
        category: category || undefined,
        confidence: confidence || undefined,
        review_status: reviewStatus || undefined,
      })
      return res.data
    },
  })

  const findings = data?.items || []

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Potential Barrier Findings</h1>
        <p className="text-sm text-slate-600 mt-1">
          Evidence-linked findings requiring expert verification. Confidence scores are indicative only.
        </p>
      </div>

      {/* Filters */}
      <div className="card p-4 grid grid-cols-1 sm:grid-cols-3 gap-3">
        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          aria-label="Filter by barrier category"
          className="px-3 py-2 text-sm border border-slate-300 rounded-md bg-white"
        >
          <option value="">All Categories</option>
          <option value="documentation">Documentation</option>
          <option value="eligibility">Eligibility</option>
          <option value="procedural">Procedural</option>
          <option value="information">Information</option>
          <option value="accessibility">Accessibility</option>
          <option value="coordination">Coordination</option>
          <option value="none">No Barrier Identified</option>
        </select>

        <select
          value={confidence}
          onChange={(e) => setConfidence(e.target.value)}
          aria-label="Filter by confidence level"
          className="px-3 py-2 text-sm border border-slate-300 rounded-md bg-white"
        >
          <option value="">All Confidence Levels</option>
          <option value="high">High (Indicative)</option>
          <option value="medium">Medium (Indicative)</option>
          <option value="low">Low (Indicative)</option>
        </select>

        <select
          value={reviewStatus}
          onChange={(e) => setReviewStatus(e.target.value)}
          aria-label="Filter by review status"
          className="px-3 py-2 text-sm border border-slate-300 rounded-md bg-white"
        >
          <option value="">All Review Statuses</option>
          <option value="draft">Draft</option>
          <option value="pending_review">Pending Review</option>
          <option value="approved">Approved</option>
          <option value="rejected">Rejected</option>
          <option value="changes_requested">Changes Requested</option>
        </select>
      </div>

      {isLoading ? (
        <LoadingState message="Loading findings..." />
      ) : isError ? (
        <ErrorAlert
          message={(error as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Failed to load findings.'}
          onRetry={() => refetch()}
        />
      ) : findings.length === 0 ? (
        <EmptyState
          title="No findings match your filters"
          description="Upload and analyse a policy document to generate evidence-linked barrier findings."
          icon={<ShieldAlert className="w-6 h-6" />}
        />
      ) : (
        <div className="space-y-4">
          {findings.map((f) => (
            <div key={f.id} className="card p-5 space-y-3 hover:border-teal-600/40 transition-colors">
              <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
                <div className="space-y-1">
                  <Link
                    to={`/findings/${f.id}`}
                    className="text-base font-semibold text-navy-900 hover:text-teal-700"
                  >
                    {f.title}
                  </Link>
                  <p className="text-xs text-slate-500">
                    Finding ID: {f.id.slice(0, 8)} • Requirement: {f.requirement?.title || '—'}
                    {f.requirement?.page_number ? ` (Page ${f.requirement.page_number})` : ''}
                  </p>
                </div>
                <Link
                  to={`/findings/${f.id}`}
                  className="inline-flex items-center gap-1 text-xs font-medium text-teal-700 hover:text-teal-600 shrink-0"
                >
                  Inspect Evidence <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>

              <div className="flex flex-wrap gap-2">
                <StatusBadge status={f.category} type="category" />
                <StatusBadge status={f.evidence_status} type="evidence" />
                <StatusBadge status={f.review_status} type="review" />
                <StatusBadge status={f.confidence_label} type="confidence" />
              </div>

              <p className="text-sm text-slate-700 line-clamp-2">{f.explanation}</p>

              {f.evidence_references?.[0] && (
                <blockquote className="evidence-quote text-xs">
                  [Page {f.evidence_references[0].page_number}] &ldquo;{f.evidence_references[0].quote}&rdquo;
                </blockquote>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
