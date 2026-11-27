import { useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, Send, Edit3, Save, X, RefreshCw, AlertOctagon } from 'lucide-react'
import { findingsApi, reviewsApi } from '../services/api'
import { useAuth } from '../hooks/useAuth'
import { LoadingState, ErrorAlert } from '../components/common/States'
import { StatusBadge } from '../components/common/StatusBadge'
import type { BarrierFinding, Review } from '../types'

export function FindingDetailPage() {
  const { id } = useParams<{ id: string }>()
  const queryClient = useQueryClient()
  const { user } = useAuth()
  const isAnalystOrAdmin = user?.role === 'admin' || user?.role === 'analyst'
  const isReviewerOrAdmin = user?.role === 'admin' || user?.role === 'reviewer'

  const [isEditing, setIsEditing] = useState(false)
  const [editTitle, setEditTitle] = useState('')
  const [editExplanation, setEditExplanation] = useState('')
  const [editImpact, setEditImpact] = useState('')

  const [isEditingRec, setIsEditingRec] = useState(false)
  const [editProposal, setEditProposal] = useState('')
  const [editRationale, setEditRationale] = useState('')
  const [editBenefit, setEditBenefit] = useState('')
  const [editSafeguards, setEditSafeguards] = useState('')
  const [editRisks, setEditRisks] = useState('')

  const [actionMessage, setActionMessage] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)

  const { data: finding, isLoading, isError, error, refetch } = useQuery<BarrierFinding>({
    queryKey: ['finding', id],
    queryFn: async () => (await findingsApi.get(id!)).data,
    enabled: !!id,
  })

  const { data: history = [] } = useQuery<Review[]>({
    queryKey: ['finding-review-history', id],
    queryFn: async () => (await reviewsApi.history(id!)).data,
    enabled: !!id,
  })

  const updateMutation = useMutation({
    mutationFn: () =>
      findingsApi.update(id!, {
        title: editTitle,
        explanation: editExplanation,
        impact_text: editImpact,
      }),
    onSuccess: () => {
      setIsEditing(false)
      setActionError(null)
      setActionMessage('Draft finding updated.')
      queryClient.invalidateQueries({ queryKey: ['finding', id] })
    },
    onError: (err: unknown) => {
      setActionError((err as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Update failed.')
    },
  })

  const updateRecMutation = useMutation({
    mutationFn: () =>
      findingsApi.updateRecommendation(id!, {
        proposal: editProposal,
        rationale: editRationale,
        expected_benefit: editBenefit,
        safeguards_json: editSafeguards.split('\n').map((s) => s.trim()).filter(Boolean),
        risks_json: editRisks.split('\n').map((s) => s.trim()).filter(Boolean),
      }),
    onSuccess: () => {
      setIsEditingRec(false)
      setActionError(null)
      setActionMessage('Recommendation updated and logged.')
      queryClient.invalidateQueries({ queryKey: ['finding', id] })
    },
    onError: (err: unknown) => {
      setActionError((err as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Failed to update recommendation.')
    },
  })

  const markInsufficientMutation = useMutation({
    mutationFn: () => findingsApi.markInsufficientEvidence(id!),
    onSuccess: () => {
      setActionError(null)
      setActionMessage('Finding marked as Insufficient Evidence.')
      queryClient.invalidateQueries({ queryKey: ['finding', id] })
    },
    onError: (err: unknown) => {
      setActionError((err as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Action failed.')
    },
  })

  const submitMutation = useMutation({
    mutationFn: () => findingsApi.submitForReview(id!),
    onSuccess: () => {
      setActionError(null)
      setActionMessage('Finding submitted to expert review queue.')
      queryClient.invalidateQueries({ queryKey: ['finding', id] })
    },
    onError: (err: unknown) => {
      setActionError((err as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Submit failed.')
    },
  })

  const regenMutation = useMutation({
    mutationFn: () => findingsApi.requestRegeneration(id!),
    onSuccess: (res) => {
      setActionError(null)
      setActionMessage(res.data.message)
    },
  })

  if (isLoading) return <LoadingState message="Loading finding details..." />
  if (isError || !finding) {
    return (
      <ErrorAlert
        message={(error as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Finding not found.'}
        onRetry={() => refetch()}
      />
    )
  }

  const startEdit = () => {
    setEditTitle(finding.title)
    setEditExplanation(finding.explanation)
    setEditImpact(finding.impact_text || '')
    setIsEditing(true)
  }

  const startEditRec = () => {
    if (!finding.recommendation) return
    setEditProposal(finding.recommendation.proposal)
    setEditRationale(finding.recommendation.rationale || '')
    setEditBenefit(finding.recommendation.expected_benefit || '')
    setEditSafeguards((finding.recommendation.safeguards_json || []).join('\n'))
    setEditRisks((finding.recommendation.risks_json || []).join('\n'))
    setIsEditingRec(true)
  }

  const canModifyDraft = isAnalystOrAdmin && ['draft', 'changes_requested'].includes(finding.review_status)
  const canEditRecommendation =
    !!finding.recommendation &&
    ((isAnalystOrAdmin && ['draft', 'changes_requested'].includes(finding.review_status)) ||
      (isReviewerOrAdmin && ['pending_review', 'changes_requested'].includes(finding.review_status)))

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="space-y-1">
          <Link to="/findings" className="inline-flex items-center gap-1 text-xs font-medium text-teal-700 hover:text-teal-600">
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Findings
          </Link>
          <h1 className="text-2xl font-bold text-navy-900">{finding.title}</h1>
          <div className="flex flex-wrap gap-2 pt-1">
            <StatusBadge status={finding.category} type="category" />
            <StatusBadge status={finding.evidence_status} type="evidence" />
            <StatusBadge status={finding.review_status} type="review" />
            <StatusBadge status={finding.confidence_label} type="confidence" />
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {finding.evidence_status !== 'insufficient' && (
            <button
              type="button"
              onClick={() => markInsufficientMutation.mutate()}
              disabled={markInsufficientMutation.isPending}
              className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium bg-white border border-amber-300 text-amber-800 rounded-md hover:bg-amber-50"
            >
              <AlertOctagon className="w-3.5 h-3.5" /> Mark Insufficient Evidence
            </button>
          )}
          {canModifyDraft && (
            <>
              {!isEditing && (
                <button
                  type="button"
                  onClick={startEdit}
                  className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium bg-white border border-slate-300 text-slate-700 rounded-md hover:bg-slate-50"
                >
                  <Edit3 className="w-3.5 h-3.5" /> Edit Draft
                </button>
              )}
              <button
                type="button"
                onClick={() => regenMutation.mutate()}
                className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium bg-white border border-slate-300 text-slate-700 rounded-md hover:bg-slate-50"
              >
                <RefreshCw className="w-3.5 h-3.5" /> Request Regeneration
              </button>
              <button
                type="button"
                onClick={() => submitMutation.mutate()}
                disabled={submitMutation.isPending}
                className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium bg-navy-800 hover:bg-navy-900 text-white rounded-md"
              >
                <Send className="w-3.5 h-3.5" /> Submit for Review
              </button>
            </>
          )}
        </div>
      </div>

      {actionMessage && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-900 text-sm px-4 py-3 rounded-md">
          {actionMessage}
        </div>
      )}
      {actionError && <ErrorAlert message={actionError} />}

      {/* Two-Column Source vs AI Interpretation */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left: Original Source */}
        <div className="card p-6 space-y-5">
          <div className="border-b border-slate-200 pb-3">
            <h2 className="text-base font-semibold text-navy-900">Original Source & Policy Requirement</h2>
            <p className="text-xs text-slate-500">Extracted directly from the uploaded policy document</p>
          </div>

          {finding.requirement && (
            <div className="space-y-2">
              <div className="text-xs font-semibold text-slate-500 uppercase">Extracted Requirement</div>
              <p className="text-sm font-medium text-navy-900">{finding.requirement.title}</p>
              <p className="text-sm text-slate-700">{finding.requirement.requirement_text}</p>
              <div className="text-xs text-slate-500">
                Page {finding.requirement.page_number ?? '—'}
                {finding.requirement.section_reference ? ` • ${finding.requirement.section_reference}` : ''}
              </div>
            </div>
          )}

          <div className="space-y-3">
            <div className="text-xs font-semibold text-slate-500 uppercase">
              Retrieved Evidence Passages ({finding.evidence_references.length})
            </div>
            {finding.evidence_references.length === 0 ? (
              <p className="text-xs text-red-700 bg-red-50 p-3 rounded">
                Insufficient evidence retrieved from source document.
              </p>
            ) : (
              finding.evidence_references.map((ev) => (
                <div key={ev.id} className="space-y-1">
                  <div className="flex items-center justify-between text-xs text-slate-500">
                    <span>
                      Page {ev.page_number}
                      {ev.section_reference ? ` • ${ev.section_reference}` : ''}
                    </span>
                    <StatusBadge status={ev.verification_status} type="evidence" />
                  </div>
                  <blockquote className="evidence-quote text-xs">&ldquo;{ev.quote}&rdquo;</blockquote>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Right: AI Interpretation & Recommendation */}
        <div className="card p-6 space-y-5">
          <div className="border-b border-slate-200 pb-3">
            <h2 className="text-base font-semibold text-navy-900">AI Assessment & Proposed Safeguards</h2>
            <p className="text-xs text-slate-500">
              Preliminary interpretation — requires expert human review
            </p>
          </div>

          {isEditing ? (
            <div className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Finding Title</label>
                <input
                  value={editTitle}
                  onChange={(e) => setEditTitle(e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Explanation</label>
                <textarea
                  rows={4}
                  value={editExplanation}
                  onChange={(e) => setEditExplanation(e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Potential Impact</label>
                <textarea
                  rows={2}
                  value={editImpact}
                  onChange={(e) => setEditImpact(e.target.value)}
                  className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md"
                />
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => updateMutation.mutate()}
                  className="inline-flex items-center gap-1 px-3 py-1.5 bg-navy-800 text-white text-xs rounded"
                >
                  <Save className="w-3.5 h-3.5" /> Save Changes
                </button>
                <button
                  type="button"
                  onClick={() => setIsEditing(false)}
                  className="inline-flex items-center gap-1 px-3 py-1.5 border border-slate-300 text-xs rounded"
                >
                  <X className="w-3.5 h-3.5" /> Cancel
                </button>
              </div>
            </div>
          ) : (
            <div className="space-y-4 text-sm">
              <div>
                <div className="text-xs font-semibold text-slate-500 uppercase mb-1">Assessment Explanation</div>
                <p className="text-slate-700 leading-relaxed">{finding.explanation}</p>
              </div>

              {finding.policy_objective && (
                <div>
                  <div className="text-xs font-semibold text-slate-500 uppercase mb-1">Identified Policy Objective</div>
                  <p className="text-slate-700">{finding.policy_objective}</p>
                </div>
              )}

              {finding.affected_groups_json && finding.affected_groups_json.length > 0 && (
                <div>
                  <div className="text-xs font-semibold text-slate-500 uppercase mb-1.5">Potentially Affected Groups</div>
                  <ul className="space-y-2">
                    {finding.affected_groups_json.map((g, i) => (
                      <li key={i} className="bg-slate-50 p-3 rounded border border-slate-200 text-xs">
                        <div className="font-semibold text-navy-900">{g.group}</div>
                        <div className="text-slate-700 mt-0.5">{g.reasoning}</div>
                        <div className="text-slate-400 mt-1">Basis: {g.basis.replace('_', ' ')}</div>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {finding.confidence_explanation && (
                <div className="bg-slate-50 p-3 rounded text-xs text-slate-600">
                  <strong>Confidence note (indicative):</strong> {finding.confidence_explanation}
                </div>
              )}

              {finding.recommendation && (
                <div className="border-t border-slate-200 pt-4 space-y-3">
                  <div className="flex items-center justify-between">
                    <div className="text-xs font-semibold text-teal-700 uppercase">
                      AI-Proposed Alternative (Not Enacted Rule)
                    </div>
                    {canEditRecommendation && !isEditingRec && (
                      <button
                        type="button"
                        onClick={startEditRec}
                        className="inline-flex items-center gap-1 text-xs font-medium text-teal-700 hover:underline"
                      >
                        <Edit3 className="w-3 h-3" /> Edit Recommendation
                      </button>
                    )}
                  </div>

                  {isEditingRec ? (
                    <div className="space-y-3 bg-slate-50 p-3 rounded border border-slate-200">
                      <div>
                        <label className="block text-xs font-medium text-slate-700 mb-1">Proposal</label>
                        <textarea
                          rows={2}
                          value={editProposal}
                          onChange={(e) => setEditProposal(e.target.value)}
                          className="w-full px-2.5 py-1.5 text-xs border border-slate-300 rounded bg-white"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-medium text-slate-700 mb-1">Rationale</label>
                        <textarea
                          rows={2}
                          value={editRationale}
                          onChange={(e) => setEditRationale(e.target.value)}
                          className="w-full px-2.5 py-1.5 text-xs border border-slate-300 rounded bg-white"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-medium text-slate-700 mb-1">Expected Benefit</label>
                        <input
                          value={editBenefit}
                          onChange={(e) => setEditBenefit(e.target.value)}
                          className="w-full px-2.5 py-1.5 text-xs border border-slate-300 rounded bg-white"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-medium text-slate-700 mb-1">Safeguards (one per line)</label>
                        <textarea
                          rows={3}
                          value={editSafeguards}
                          onChange={(e) => setEditSafeguards(e.target.value)}
                          className="w-full px-2.5 py-1.5 text-xs border border-slate-300 rounded bg-white"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-medium text-slate-700 mb-1">Risks &amp; Trade-offs (one per line)</label>
                        <textarea
                          rows={2}
                          value={editRisks}
                          onChange={(e) => setEditRisks(e.target.value)}
                          className="w-full px-2.5 py-1.5 text-xs border border-slate-300 rounded bg-white"
                        />
                      </div>
                      <div className="flex gap-2">
                        <button
                          type="button"
                          onClick={() => updateRecMutation.mutate()}
                          disabled={updateRecMutation.isPending}
                          className="inline-flex items-center gap-1 px-3 py-1.5 bg-navy-800 text-white text-xs rounded"
                        >
                          <Save className="w-3.5 h-3.5" /> Save Recommendation
                        </button>
                        <button
                          type="button"
                          onClick={() => setIsEditingRec(false)}
                          className="inline-flex items-center gap-1 px-3 py-1.5 border border-slate-300 bg-white text-xs rounded"
                        >
                          <X className="w-3.5 h-3.5" /> Cancel
                        </button>
                      </div>
                    </div>
                  ) : (
                    <>
                      <p className="text-slate-800 font-medium">{finding.recommendation.proposal}</p>
                      {finding.recommendation.safeguards_json && finding.recommendation.safeguards_json.length > 0 && (
                        <div>
                          <div className="text-xs font-semibold text-slate-600">Verification Safeguards:</div>
                          <ul className="list-disc list-inside text-xs text-slate-700 mt-1 space-y-0.5">
                            {finding.recommendation.safeguards_json.map((s, i) => (
                              <li key={i}>{s}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                      {finding.recommendation.risks_json && finding.recommendation.risks_json.length > 0 && (
                        <div>
                          <div className="text-xs font-semibold text-slate-600">Risks &amp; Trade-offs:</div>
                          <ul className="list-disc list-inside text-xs text-slate-700 mt-1 space-y-0.5">
                            {finding.recommendation.risks_json.map((r, i) => (
                              <li key={i}>{r}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Review History */}
      <div className="card p-6 space-y-3">
        <h2 className="text-base font-semibold text-navy-900">Human Review History</h2>
        {history.length === 0 ? (
          <p className="text-xs text-slate-500">No review decisions recorded yet.</p>
        ) : (
          <div className="space-y-3">
            {history.map((rev) => (
              <div key={rev.id} className="border-l-2 border-navy-600 pl-4 py-1 text-sm">
                <div className="flex items-center gap-2 text-xs">
                  <span className="font-semibold text-navy-900 capitalize">{rev.decision.replace('_', ' ')}</span>
                  <span className="text-slate-500">by {rev.reviewer?.name || 'Reviewer'}</span>
                  <span className="text-slate-400">• {new Date(rev.created_at).toLocaleString()}</span>
                </div>
                {rev.comment && <p className="text-xs text-slate-700 mt-1">{rev.comment}</p>}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
