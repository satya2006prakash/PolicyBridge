import { useState } from 'react'
import { useParams, useNavigate, Link } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  ArrowLeft,
  AlertTriangle,
  Download,
  RefreshCw,
  Play,
  FileText,
  ExternalLink,
  Globe,
} from 'lucide-react'
import { documentsApi, analysisApi } from '../services/api'
import { useAuth } from '../hooks/useAuth'
import { LoadingState, ErrorAlert, EmptyState } from '../components/common/States'
import { StatusBadge } from '../components/common/StatusBadge'
import type { PolicyDocument, DocumentPage } from '../types'

export function DocumentDetailPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { user } = useAuth()
  const canAnalyse = user?.role === 'admin' || user?.role === 'analyst'
  const [selectedPage, setSelectedPage] = useState<number | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [actionSuccess, setActionSuccess] = useState<string | null>(null)

  const { data: doc, isLoading, isError, error, refetch } = useQuery<PolicyDocument>({
    queryKey: ['document', id],
    queryFn: async () => (await documentsApi.get(id!)).data,
    enabled: !!id,
  })

  const { data: pages = [], isLoading: pagesLoading } = useQuery<DocumentPage[]>({
    queryKey: ['document-pages', id],
    queryFn: async () => (await documentsApi.getPages(id!)).data,
    enabled: !!id,
  })

  const reExtractMutation = useMutation({
    mutationFn: () => documentsApi.reExtract(id!),
    onSuccess: () => {
      setActionError(null)
      queryClient.invalidateQueries({ queryKey: ['document', id] })
      queryClient.invalidateQueries({ queryKey: ['document-pages', id] })
    },
    onError: (err: unknown) => {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      setActionError(msg || 'Re-extraction failed.')
    },
  })

  const startAnalysisMutation = useMutation({
    mutationFn: () => analysisApi.start(id!),
    onSuccess: (res) => {
      navigate(`/analyses/${res.data.analysis_id}`)
    },
    onError: (err: unknown) => {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      setActionError(msg || 'Could not start AI analysis.')
    },
  })

  const publishMutation = useMutation({
    mutationFn: () => documentsApi.publish(id!),
    onSuccess: (res) => {
      setActionError(null)
      setActionSuccess(res.data.message || (res.data.is_published ? 'Policy published to Citizen Portal!' : 'Policy unpublished.'))
      queryClient.invalidateQueries({ queryKey: ['document', id] })
      queryClient.invalidateQueries({ queryKey: ['documents'] })
    },
    onError: (err: unknown) => {
      setActionSuccess(null)
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      setActionError(msg || 'Could not update publication status.')
    },
  })

  const handleDownload = async () => {
    if (!doc) return
    try {
      const res = await documentsApi.download(doc.id)
      const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }))
      const link = document.createElement('a')
      link.href = url
      link.setAttribute('download', doc.file_name)
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.URL.revokeObjectURL(url)
    } catch {
      setActionError('Unable to download file.')
    }
  }

  if (isLoading) return <LoadingState message="Loading document details..." />
  if (isError || !doc) {
    return (
      <ErrorAlert
        message={
          (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
          'Document could not be loaded.'
        }
        onRetry={() => refetch()}
      />
    )
  }

  const displayedPages = selectedPage
    ? pages.filter((p) => p.page_number === selectedPage)
    : pages

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="space-y-1">
          <Link to="/documents" className="inline-flex items-center gap-1 text-xs font-medium text-teal-700 hover:text-teal-600">
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Policy Documents
          </Link>
          <h1 className="text-2xl font-bold text-navy-900">{doc.title}</h1>
          <div className="flex flex-wrap items-center gap-2 text-xs text-slate-600">
            <StatusBadge status={doc.processing_status} type="processing" />
            {doc.is_published ? (
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800 border border-emerald-300">
                <Globe className="w-3 h-3" /> Live on Citizen Portal
              </span>
            ) : (
              <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-slate-100 text-slate-600">
                Not Published to Citizen Portal
              </span>
            )}
            <span>• {doc.file_name}</span>
            {doc.total_pages !== undefined && <span>• {doc.total_pages} pages</span>}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={handleDownload}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium bg-white border border-slate-300 text-slate-700 rounded-md hover:bg-slate-50"
          >
            <Download className="w-4 h-4" /> Download PDF
          </button>

          {user?.role === 'admin' && (
            <>
              <button
                type="button"
                onClick={() => publishMutation.mutate()}
                disabled={publishMutation.isPending}
                className={`inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold rounded-md transition-all shadow-sm ${
                  doc.is_published
                    ? 'bg-emerald-50 text-emerald-800 border border-emerald-300 hover:bg-red-50 hover:text-red-700 hover:border-red-300'
                    : 'bg-emerald-600 hover:bg-emerald-700 text-white'
                }`}
                title={doc.is_published ? 'Click to unpublish from Citizen Portal' : 'Make this policy visible to citizens'}
              >
                <Globe className={`w-4 h-4 ${publishMutation.isPending ? 'animate-spin' : ''}`} />
                {publishMutation.isPending
                  ? 'Updating...'
                  : doc.is_published
                  ? '✓ Published to Citizen Portal (Click to Unpublish)'
                  : 'Publish to Citizen Portal'}
              </button>

              {doc.is_published && (
                <Link
                  to="/citizen"
                  className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-teal-700 bg-teal-50 border border-teal-200 hover:bg-teal-100 rounded-md transition-colors"
                >
                  <ExternalLink className="w-3.5 h-3.5" /> View on Citizen Portal
                </Link>
              )}
            </>
          )}

          {canAnalyse && (
            <>
              <button
                type="button"
                onClick={() => reExtractMutation.mutate()}
                disabled={reExtractMutation.isPending}
                className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium bg-white border border-slate-300 text-slate-700 rounded-md hover:bg-slate-50 disabled:opacity-50"
              >
                <RefreshCw className={`w-4 h-4 ${reExtractMutation.isPending ? 'animate-spin' : ''}`} />
                Re-extract Text
              </button>

              <button
                type="button"
                onClick={() => startAnalysisMutation.mutate()}
                disabled={
                  startAnalysisMutation.isPending ||
                  !['extracted', 'ready'].includes(doc.processing_status)
                }
                className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium bg-navy-800 hover:bg-navy-900 disabled:opacity-50 text-white rounded-md transition-colors"
              >
                <Play className="w-4 h-4" />
                {startAnalysisMutation.isPending ? 'Starting Analysis...' : 'Start AI Analysis'}
              </button>
            </>
          )}
        </div>
      </div>

      {actionError && <ErrorAlert message={actionError} />}
      {actionSuccess && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-md p-3 text-sm flex items-center justify-between">
          <span>{actionSuccess}</span>
          <button
            type="button"
            onClick={() => setActionSuccess(null)}
            className="text-emerald-700 hover:text-emerald-900 text-xs font-semibold"
          >
            ✕
          </button>
        </div>
      )}

      {/* Metadata card */}
      <div className="card p-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-sm">
        <div>
          <span className="text-xs text-slate-500 block">Department / Authority</span>
          <span className="font-medium text-navy-900">{doc.department || 'Not specified'}</span>
        </div>
        <div>
          <span className="text-xs text-slate-500 block">Jurisdiction & Region</span>
          <span className="font-medium text-navy-900 capitalize">
            {doc.jurisdiction}{doc.state_region ? ` (${doc.state_region})` : ''}
          </span>
        </div>
        <div>
          <span className="text-xs text-slate-500 block">Domain & Document Type</span>
          <span className="font-medium text-navy-900 capitalize">
            {doc.domain || '—'} • {doc.document_type.replace('_', ' ')}
          </span>
        </div>
        <div>
          <span className="text-xs text-slate-500 block">Source / Dates</span>
          <div className="font-medium text-navy-900 text-xs space-y-0.5">
            {doc.publication_date && <div>Published: {doc.publication_date}</div>}
            {doc.effective_date && <div>Effective: {doc.effective_date}</div>}
            {doc.source_url ? (
              <a
                href={doc.source_url}
                target="_blank"
                rel="noreferrer"
                className="text-teal-700 hover:underline inline-flex items-center gap-1"
              >
                Official Source <ExternalLink className="w-3 h-3" />
              </a>
            ) : (
              !doc.publication_date && !doc.effective_date && <span>—</span>
            )}
          </div>
        </div>
      </div>

      {/* Extraction Warnings */}
      {doc.extraction_warnings && doc.extraction_warnings.length > 0 && (
        <div className="bg-amber-50 border border-amber-200 rounded-lg p-4 space-y-1.5">
          <div className="flex items-center gap-2 text-sm font-semibold text-amber-900">
            <AlertTriangle className="w-4 h-4 text-amber-700" />
            Extraction Warnings ({doc.extraction_warnings.length})
          </div>
          <ul className="list-disc list-inside text-xs text-amber-800 space-y-1">
            {doc.extraction_warnings.map((w, idx) => (
              <li key={idx}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Extracted Pages Preview */}
      <div className="space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <h2 className="text-base font-semibold text-navy-900">Page-by-Page Text Extraction Preview</h2>
          {pages.length > 0 && (
            <select
              value={selectedPage ?? ''}
              onChange={(e) => setSelectedPage(e.target.value ? Number(e.target.value) : null)}
              aria-label="Filter by page number"
              className="px-3 py-1.5 text-xs border border-slate-300 rounded-md bg-white"
            >
              <option value="">All Pages ({pages.length})</option>
              {pages.map((p) => (
                <option key={p.id} value={p.page_number}>
                  Page {p.page_number} ({p.extraction_quality})
                </option>
              ))}
            </select>
          )}
        </div>

        {pagesLoading ? (
          <LoadingState message="Loading extracted pages..." />
        ) : pages.length === 0 ? (
          <EmptyState
            title="No extracted text available"
            description="Text extraction has not completed or failed for this PDF."
            icon={<FileText className="w-6 h-6" />}
          />
        ) : (
          <div className="space-y-4">
            {displayedPages.map((page) => (
              <div key={page.id} className="card overflow-hidden">
                <div className="px-4 py-2.5 bg-slate-50 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2 text-xs">
                  <div className="font-semibold text-navy-900">Page {page.page_number}</div>
                  <div className="flex items-center gap-3 text-slate-600">
                    <span>Method: {page.extraction_method}</span>
                    <span>{page.char_count} chars</span>
                    <span
                      className={`px-2 py-0.5 rounded font-medium ${
                        page.extraction_quality === 'normal'
                          ? 'bg-emerald-50 text-emerald-700'
                          : page.extraction_quality === 'low'
                          ? 'bg-amber-50 text-amber-800'
                          : 'bg-red-50 text-red-700'
                      }`}
                    >
                      {page.extraction_quality === 'normal'
                        ? 'Normal'
                        : page.extraction_quality === 'low'
                        ? 'Low Text'
                        : page.extraction_quality === 'needs_ocr'
                        ? 'Scanned (Needs OCR)'
                        : 'Empty Page'}
                    </span>
                  </div>
                </div>
                {page.extraction_warning && (
                  <div className="px-4 py-2 bg-amber-50 text-xs text-amber-800 border-b border-amber-100">
                    {page.extraction_warning}
                  </div>
                )}
                <div className="p-4">
                  {page.extracted_text?.trim() ? (
                    <pre className="whitespace-pre-wrap font-sans text-xs sm:text-sm text-slate-700 leading-relaxed max-h-96 overflow-y-auto">
                      {page.extracted_text}
                    </pre>
                  ) : (
                    <p className="text-xs italic text-slate-500">
                      No extractable text on this page. Scanned or image-only PDFs require OCR (Phase 2 feature).
                    </p>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
