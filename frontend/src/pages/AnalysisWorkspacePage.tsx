import { useState } from 'react'
import { useParams, Link, useNavigate } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, Clock, XCircle, Loader2, FileBarChart, ArrowRight, Globe, ExternalLink } from 'lucide-react'
import { analysisApi, reportsApi, documentsApi } from '../services/api'
import { useAuth } from '../hooks/useAuth'
import { LoadingState, ErrorAlert, EmptyState } from '../components/common/States'
import { StatusBadge } from '../components/common/StatusBadge'
import type { PolicyRequirement } from '../types'

const PIPELINE_STAGES = [
  { key: 'pending', label: '1. Queued & Document Validation' },
  { key: 'indexing', label: '2. Chunking & Vector Indexing (ChromaDB)' },
  { key: 'extracting_requirements', label: '3. Structured Requirement Extraction' },
  { key: 'assessing_barriers', label: '4. Barrier Assessment & Evidence Retrieval' },
  { key: 'generating_recommendations', label: '5. Alternative Proposals & Safeguards' },
  { key: 'validating', label: '6. Schema & Evidence Verification' },
  { key: 'completed', label: '7. Analysis Complete' },
]

const STAGE_ORDER = PIPELINE_STAGES.map((s) => s.key)

interface StatusPayload {
  analysis_id: string
  document_id?: string
  status: string
  is_published?: boolean
  stage_details?: { stage?: string; requirements_extracted?: number; findings_created?: number }
  error_message?: string
  completed_at?: string
}

interface FindingSummary {
  id: string
  category: string
  title: string
  confidence_label: string
  evidence_status: string
  review_status: string
}

export function AnalysisWorkspacePage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { user } = useAuth()
  const canGenerateReviewed = user?.role === 'admin' || user?.role === 'reviewer'
  const [publishSuccess, setPublishSuccess] = useState<string | null>(null)
  const [publishError, setPublishError] = useState<string | null>(null)

  const { data: statusData, isLoading, isError, error, refetch } = useQuery<StatusPayload>({
    queryKey: ['analysis-status', id],
    queryFn: async () => (await analysisApi.status(id!)).data,
    enabled: !!id,
    refetchInterval: (query) => {
      const s = query.state.data?.status
      return s && s !== 'completed' && s !== 'failed' ? 2500 : false
    },
  })

  const isCompleted = statusData?.status === 'completed'

  const { data: requirements = [] } = useQuery<PolicyRequirement[]>({
    queryKey: ['analysis-requirements', id],
    queryFn: async () => (await analysisApi.requirements(id!)).data,
    enabled: !!id && isCompleted,
  })

  const { data: findings = [] } = useQuery<FindingSummary[]>({
    queryKey: ['analysis-findings', id],
    queryFn: async () => (await analysisApi.findings(id!)).data,
    enabled: !!id && isCompleted,
  })

  const generateReportMutation = useMutation({
    mutationFn: (mode?: 'draft' | 'reviewed') => reportsApi.generate(id!, mode),
    onSuccess: () => navigate('/reports'),
  })

  const publishMutation = useMutation({
    mutationFn: async () => {
      // 1. Try direct analysis publish endpoint (most robust as id is right in URL)
      try {
        const res = await analysisApi.publish(id!)
        return res.data
      } catch (err: unknown) {
        // 2. Fallback to documentsApi publish with document_id or id
        const targetId = statusData?.document_id || id!
        try {
          const res = await documentsApi.publish(targetId)
          return res.data
        } catch {
          // Re-throw initial or secondary error with clean detail
          const msg =
            (err as { response?: { data?: { detail?: string } }; message?: string })?.response?.data?.detail ||
            (err as { message?: string })?.message ||
            'Could not publish policy to Citizen Portal.'
          throw new Error(msg)
        }
      }
    },
    onSuccess: (data) => {
      setPublishError(null)
      setPublishSuccess(data.message || 'All findings approved and published to the Citizen Portal!')
      queryClient.invalidateQueries({ queryKey: ['analysis-findings', id] })
      queryClient.invalidateQueries({ queryKey: ['analysis-status', id] })
      queryClient.invalidateQueries({ queryKey: ['documents'] })
    },
    onError: (err: unknown) => {
      setPublishSuccess(null)
      const msg = (err as { response?: { data?: { detail?: string } }; message?: string })?.response?.data?.detail || (err as { message?: string })?.message
      setPublishError(msg || 'Could not publish to Citizen Portal.')
    },
  })

  if (isLoading) return <LoadingState message="Loading analysis workspace..." />
  if (isError || !statusData) {
    return (
      <ErrorAlert
        message={
          (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
          'Unable to load analysis status.'
        }
        onRetry={() => refetch()}
      />
    )
  }

  const currentIdx = STAGE_ORDER.indexOf(statusData.status)

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Analysis Workspace</h1>
          <p className="text-xs text-slate-500 mt-1">Analysis ID: {statusData.analysis_id}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge status={statusData.status} type="processing" />
          {statusData.is_published && (
            <span className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-semibold rounded bg-emerald-50 text-emerald-700 border border-emerald-200">
              <CheckCircle2 className="w-3.5 h-3.5" /> Published to Citizen Portal
            </span>
          )}
          {isCompleted && (
            <>
              {user?.role === 'admin' && (
                <button
                  type="button"
                  onClick={() => publishMutation.mutate()}
                  disabled={publishMutation.isPending}
                  className={`inline-flex items-center gap-1.5 px-3.5 py-2 disabled:opacity-50 text-white text-xs font-semibold rounded-md shadow-sm transition-colors ${
                    statusData.is_published
                      ? 'bg-amber-600 hover:bg-amber-700'
                      : 'bg-emerald-600 hover:bg-emerald-700'
                  }`}
                >
                  <Globe className={`w-4 h-4 ${publishMutation.isPending ? 'animate-spin' : ''}`} />
                  {publishMutation.isPending
                    ? 'Processing...'
                    : statusData.is_published
                    ? 'Unpublish from Citizen Portal'
                    : 'Approve & Publish to Citizen Portal'}
                </button>
              )}
              {statusData.is_published && (
                <Link
                  to="/citizen"
                  className="inline-flex items-center gap-1.5 px-3 py-2 bg-emerald-50 border border-emerald-300 hover:bg-emerald-100 text-emerald-800 text-xs font-medium rounded-md transition-colors"
                >
                  <ExternalLink className="w-3.5 h-3.5" />
                  View on Portal
                </Link>
              )}
              <button
                type="button"
                onClick={() => generateReportMutation.mutate('draft')}
                disabled={generateReportMutation.isPending}
                className="inline-flex items-center gap-2 px-3 py-2 bg-white border border-slate-300 hover:bg-slate-50 disabled:opacity-50 text-navy-900 text-xs font-medium rounded-md"
              >
                <FileBarChart className="w-4 h-4" />
                {generateReportMutation.isPending ? 'Generating...' : 'Generate Draft Report'}
              </button>
              {canGenerateReviewed && (
                <button
                  type="button"
                  onClick={() => generateReportMutation.mutate('reviewed')}
                  disabled={generateReportMutation.isPending}
                  className="inline-flex items-center gap-2 px-3 py-2 bg-navy-800 hover:bg-navy-900 disabled:opacity-50 text-white text-xs font-medium rounded-md"
                >
                  <FileBarChart className="w-4 h-4" />
                  Generate Reviewed Report
                </button>
              )}
            </>
          )}
        </div>
      </div>

      {publishSuccess && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-900 rounded-lg p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div className="flex items-center gap-2 text-sm font-semibold">
            <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0" />
            <span>{publishSuccess}</span>
          </div>
          <Link
            to="/citizen"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-medium rounded shadow-sm transition-colors shrink-0"
          >
            <ExternalLink className="w-3.5 h-3.5" /> View on Citizen Portal
          </Link>
        </div>
      )}

      {publishError && <ErrorAlert title="Publishing Failed" message={publishError} />}

      {statusData.status === 'failed' && (
        <ErrorAlert message={statusData.error_message || 'Analysis pipeline failed.'} />
      )}

      {/* Real Backend Stage Timeline */}
      <div className="card p-6 space-y-4">
        <h2 className="text-base font-semibold text-navy-900">Pipeline Progress</h2>
        <div className="space-y-3">
          {PIPELINE_STAGES.map((stage, idx) => {
            const isDone = statusData.status === 'completed' || (currentIdx > idx && statusData.status !== 'failed')
            const isCurrent = stage.key === statusData.status && statusData.status !== 'completed' && statusData.status !== 'failed'
            const isFailed = statusData.status === 'failed' && currentIdx === idx

            return (
              <div key={stage.key} className="flex items-center gap-3 text-sm">
                {isDone ? (
                  <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0" />
                ) : isCurrent ? (
                  <Loader2 className="w-5 h-5 text-teal-600 animate-spin shrink-0" />
                ) : isFailed ? (
                  <XCircle className="w-5 h-5 text-red-600 shrink-0" />
                ) : (
                  <Clock className="w-5 h-5 text-slate-300 shrink-0" />
                )}
                <span
                  className={
                    isDone
                      ? 'text-navy-900 font-medium'
                      : isCurrent
                      ? 'text-teal-700 font-semibold'
                      : 'text-slate-400'
                  }
                >
                  {stage.label}
                </span>
              </div>
            )
          })}
        </div>
      </div>

      {isCompleted && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Extracted Requirements */}
          <div className="space-y-3">
            <h2 className="text-base font-semibold text-navy-900">
              Extracted Requirements ({requirements.length})
            </h2>
            {requirements.length === 0 ? (
              <EmptyState title="No requirements extracted" description="No explicit requirements were found in the extracted text." />
            ) : (
              <div className="space-y-3">
                {requirements.map((req) => (
                  <div key={req.id} className="card p-4 space-y-2">
                    <div className="flex items-start justify-between gap-2">
                      <h3 className="text-sm font-semibold text-navy-900">{req.title}</h3>
                      <span className="text-xs px-2 py-0.5 bg-slate-100 text-slate-700 rounded capitalize shrink-0">
                        {req.mandatory_status}
                      </span>
                    </div>
                    <p className="text-xs text-slate-700">{req.requirement_text}</p>
                    <div className="text-xs text-slate-500 flex items-center gap-3">
                      <span>Type: {req.requirement_type}</span>
                      <span>Page: {req.page_number ?? '—'}</span>
                      {req.section_reference && <span>Section: {req.section_reference}</span>}
                    </div>
                    {req.evidence_quote && (
                      <blockquote className="evidence-quote text-xs">
                        &ldquo;{req.evidence_quote}&rdquo;
                      </blockquote>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Barrier Findings */}
          <div className="space-y-3">
            <h2 className="text-base font-semibold text-navy-900">
              Potential Barrier Findings ({findings.length})
            </h2>
            {findings.length === 0 ? (
              <EmptyState title="No findings created" description="No potential barrier findings were generated." />
            ) : (
              <div className="space-y-3">
                {findings.map((f) => (
                  <Link
                    key={f.id}
                    to={`/findings/${f.id}`}
                    className="card p-4 block hover:border-teal-600/50 transition-colors space-y-2"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <h3 className="text-sm font-semibold text-navy-900">{f.title}</h3>
                      <ArrowRight className="w-4 h-4 text-slate-400 shrink-0" />
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <StatusBadge status={f.category} type="category" />
                      <StatusBadge status={f.evidence_status} type="evidence" />
                      <StatusBadge status={f.review_status} type="review" />
                      <StatusBadge status={f.confidence_label} type="confidence" />
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
