import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { GitCompare, ArrowRight, AlertTriangle } from 'lucide-react'
import { findingsApi } from '../services/api'
import { LoadingState, EmptyState, ErrorAlert } from '../components/common/States'
import { StatusBadge } from '../components/common/StatusBadge'
import type { BarrierFinding } from '../types'

function highlightDifferences(originalText: string, proposedText: string) {
  const origWords = new Set(
    originalText
      .toLowerCase()
      .replace(/[^\w\s]/g, '')
      .split(/\s+/)
      .filter((w) => w.length > 2)
  )
  return proposedText.split(/(\s+)/).map((token, idx) => {
    const clean = token.toLowerCase().replace(/[^\w]/g, '')
    if (clean.length > 2 && !origWords.has(clean)) {
      return (
        <mark key={idx} className="bg-teal-100 text-teal-900 px-0.5 rounded font-medium">
          {token}
        </mark>
      )
    }
    return <span key={idx}>{token}</span>
  })
}

export function ComparisonPage() {
  const { data, isLoading, isError, error, refetch } = useQuery<{ items: BarrierFinding[] }>({
    queryKey: ['findings-comparison'],
    queryFn: async () => (await findingsApi.list({ limit: 50 })).data,
  })

  const findingsWithProposals = (data?.items || []).filter((f) => !!f.recommendation)

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Policy Comparison</h1>
        <p className="text-sm text-slate-600 mt-1">
          Side-by-side comparison of existing policy requirements and AI-proposed alternatives. Changed wording is highlighted for review.
        </p>
      </div>

      <div className="bg-amber-50 border border-amber-200 rounded-md px-4 py-2.5 text-xs text-amber-900 flex items-center gap-2">
        <AlertTriangle className="w-4 h-4 text-amber-700 shrink-0" />
        <span>
          <strong>Important:</strong> Proposed alternatives are preliminary suggestions requiring expert review and do not represent officially enacted government rules.
        </span>
      </div>

      {isLoading ? (
        <LoadingState message="Loading policy comparisons..." />
      ) : isError ? (
        <ErrorAlert
          message={(error as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Failed to load comparisons.'}
          onRetry={() => refetch()}
        />
      ) : findingsWithProposals.length === 0 ? (
        <EmptyState
          title="No alternatives available for comparison"
          description="Run an analysis on an uploaded policy PDF to compare existing requirements with AI-proposed alternatives."
          icon={<GitCompare className="w-6 h-6" />}
        />
      ) : (
        <div className="space-y-6">
          {findingsWithProposals.map((f) => {
            const origText = f.requirement?.requirement_text || ''
            const propText = f.recommendation?.proposal || ''

            return (
              <div key={f.id} className="card overflow-hidden">
                <div className="px-5 py-3.5 bg-slate-50 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-sm text-navy-900">{f.title}</span>
                    <StatusBadge status={f.category} type="category" />
                    <StatusBadge status={f.review_status} type="review" />
                  </div>
                  <Link
                    to={`/findings/${f.id}`}
                    className="text-xs font-medium text-teal-700 hover:text-teal-600 inline-flex items-center gap-1"
                  >
                    Inspect Full Finding <ArrowRight className="w-3.5 h-3.5" />
                  </Link>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 divide-y md:divide-y-0 md:divide-x divide-slate-200">
                  {/* Left: Existing Requirement */}
                  <div className="p-5 space-y-4">
                    <div className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
                      Existing Requirement (Source Policy)
                    </div>
                    <p className="text-sm text-slate-900 font-medium">{origText || '—'}</p>

                    {f.requirement?.evidence_quote && (
                      <blockquote className="evidence-quote text-xs">
                        &ldquo;{f.requirement.evidence_quote}&rdquo;
                      </blockquote>
                    )}

                    <div className="text-xs text-slate-500">
                      <strong>Source reference:</strong> Page {f.requirement?.page_number ?? '—'}
                      {f.requirement?.section_reference ? ` • ${f.requirement.section_reference}` : ''}
                    </div>

                    <div className="text-xs text-slate-700 bg-slate-50 p-3 rounded border border-slate-200 space-y-1.5">
                      <div>
                        <strong>Intended Policy Objective:</strong>{' '}
                        {f.policy_objective || 'Not explicitly specified in source'}
                      </div>
                      <div>
                        <strong>Existing Verification Method:</strong>{' '}
                        {f.requirement?.requirement_text || 'As stated in policy requirement'}
                      </div>
                    </div>
                  </div>

                  {/* Right: Proposed Alternative */}
                  <div className="p-5 space-y-4 bg-teal-50/20">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-teal-800 uppercase tracking-wider">
                        AI-Proposed Alternative (Not Enacted Rule)
                      </span>
                      <span className="text-[11px] px-2 py-0.5 rounded bg-amber-100 text-amber-900 font-medium">
                        Preliminary Proposal
                      </span>
                    </div>

                    <p className="text-sm text-navy-900 leading-relaxed">
                      {highlightDifferences(origText, propText)}
                    </p>

                    {(f.recommendation?.rationale || f.recommendation?.expected_benefit) && (
                      <div className="text-xs text-slate-700 space-y-1">
                        {f.recommendation.rationale && (
                          <div>
                            <strong>Rationale:</strong> {f.recommendation.rationale}
                          </div>
                        )}
                        {f.recommendation.expected_benefit && (
                          <div>
                            <strong>Expected Accessibility Benefit:</strong> {f.recommendation.expected_benefit}
                          </div>
                        )}
                      </div>
                    )}

                    <div className="text-xs text-slate-700 bg-white p-3 rounded border border-teal-200 space-y-1.5">
                      <div>
                        <strong>Objective Preserved:</strong>{' '}
                        {f.recommendation?.policy_objective_preserved || f.policy_objective || 'Preserves original objective'}
                      </div>
                      {f.recommendation?.safeguards_json && f.recommendation.safeguards_json.length > 0 && (
                        <div>
                          <strong>Proposed Verification Method &amp; Safeguards:</strong>
                          <ul className="list-disc list-inside mt-1 space-y-0.5">
                            {f.recommendation.safeguards_json.map((s, idx) => (
                              <li key={idx}>{s}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
