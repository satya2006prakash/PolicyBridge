import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import {
  FileText,
  FilePlus2,
  Search,
  Download,
  Trash2,
  Eye,
  AlertTriangle,
  Globe,
  CheckCircle2,
  ExternalLink,
} from 'lucide-react'
import { documentsApi } from '../services/api'
import { useAuth } from '../hooks/useAuth'
import { LoadingState, EmptyState, ErrorAlert } from '../components/common/States'
import { StatusBadge } from '../components/common/StatusBadge'

interface DocListItem {
  id: string
  title: string
  department?: string
  domain?: string
  jurisdiction: string
  document_type: string
  processing_status: string
  is_published?: boolean
  total_pages?: number
  file_name: string
  uploader?: { id: string; name: string; email: string; role: string }
  created_at: string
}

export function DocumentsPage() {
  const { user } = useAuth()
  const queryClient = useQueryClient()
  const canUpload = user?.role === 'admin' || user?.role === 'analyst'
  const isAdmin = user?.role === 'admin'

  const [search, setSearch] = useState('')
  const [jurisdiction, setJurisdiction] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [domainFilter, setDomainFilter] = useState('')
  const [publishingId, setPublishingId] = useState<string | null>(null)
  const [toastMessage, setToastMessage] = useState<string | null>(null)
  const [toastError, setToastError] = useState<string | null>(null)

  const { data: documents = [], isLoading, isError, error, refetch } = useQuery<DocListItem[]>({
    queryKey: ['documents', search, jurisdiction, statusFilter, domainFilter],
    queryFn: async () => {
      const res = await documentsApi.list({
        search: search || undefined,
        jurisdiction: jurisdiction || undefined,
        status: statusFilter || undefined,
        domain: domainFilter || undefined,
      })
      return res.data
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => documentsApi.delete(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['documents'] }),
  })

  const publishMutation = useMutation({
    mutationFn: async (id: string) => {
      setPublishingId(id)
      return documentsApi.publish(id)
    },
    onSuccess: (res, docId) => {
      setToastError(null)
      setToastMessage(res.data.message || (res.data.is_published ? 'Policy published to Citizen Portal!' : 'Policy unpublished.'))
      queryClient.setQueryData<DocListItem[]>(
        ['documents', search, jurisdiction, statusFilter, domainFilter],
        (old) => (old ? old.map((d) => (d.id === docId ? { ...d, is_published: res.data.is_published } : d)) : [])
      )
      queryClient.invalidateQueries({ queryKey: ['documents'] })
    },
    onError: (err: unknown) => {
      setToastMessage(null)
      const msg = (err as { response?: { data?: { detail?: string } }; message?: string })?.response?.data?.detail || (err as { message?: string })?.message
      setToastError(msg || 'Failed to update publication status.')
    },
    onSettled: () => {
      setPublishingId(null)
    },
  })

  const handleDownload = async (id: string, fileName: string) => {
    try {
      const res = await documentsApi.download(id)
      const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }))
      const link = document.createElement('a')
      link.href = url
      link.setAttribute('download', fileName)
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.URL.revokeObjectURL(url)
    } catch {
      alert('Failed to download document. Please check your permissions.')
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Policy Documents</h1>
          <p className="text-sm text-slate-600 mt-1">
            Official policy documents stored privately for text extraction and analysis.
          </p>
        </div>
        {canUpload && (
          <Link
            to="/analysis/new"
            className="inline-flex items-center justify-center gap-2 px-4 py-2.5 bg-navy-800 hover:bg-navy-900 text-white text-sm font-medium rounded-md transition-colors"
          >
            <FilePlus2 className="w-4 h-4" />
            Upload Policy PDF
          </Link>
        )}
      </div>

      {toastMessage && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-900 rounded-lg p-3 text-sm flex items-center justify-between">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
            <span>{toastMessage}</span>
          </div>
          <div className="flex items-center gap-2">
            <Link to="/citizen" className="text-teal-700 hover:text-teal-900 text-xs font-semibold inline-flex items-center gap-1">
              <ExternalLink className="w-3 h-3" /> View Citizen Portal
            </Link>
            <button
              type="button"
              onClick={() => setToastMessage(null)}
              className="text-slate-400 hover:text-slate-600 text-xs ml-2"
            >
              ✕
            </button>
          </div>
        </div>
      )}

      {toastError && (
        <div className="bg-red-50 border border-red-200 text-red-800 rounded-lg p-3 text-sm flex items-center justify-between">
          <span>{toastError}</span>
          <button
            type="button"
            onClick={() => setToastError(null)}
            className="text-red-600 hover:text-red-800 text-xs font-semibold"
          >
            ✕
          </button>
        </div>
      )}

      {/* Filters */}
      <div className="card p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search title or department..."
            className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-teal-600"
          />
        </div>

        <select
          value={jurisdiction}
          onChange={(e) => setJurisdiction(e.target.value)}
          aria-label="Filter by jurisdiction"
          className="px-3 py-2 text-sm border border-slate-300 rounded-md bg-white focus:outline-none focus:ring-2 focus:ring-teal-600"
        >
          <option value="">All Jurisdictions</option>
          <option value="central">Central</option>
          <option value="state">State</option>
          <option value="district">District</option>
          <option value="other">Other</option>
        </select>

        <input
          type="text"
          value={domainFilter}
          onChange={(e) => setDomainFilter(e.target.value)}
          placeholder="Filter by domain (e.g. Housing)..."
          className="px-3 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-teal-600"
        />

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          aria-label="Filter by processing status"
          className="px-3 py-2 text-sm border border-slate-300 rounded-md bg-white focus:outline-none focus:ring-2 focus:ring-teal-600"
        >
          <option value="">All Statuses</option>
          <option value="uploaded">Uploaded</option>
          <option value="extracted">Extracted</option>
          <option value="ready">Ready</option>
          <option value="failed">Failed</option>
        </select>
      </div>

      {/* Document list */}
      {isLoading ? (
        <LoadingState message="Loading policy documents..." />
      ) : isError ? (
        <ErrorAlert
          message={
            (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
            'Unable to fetch policy documents.'
          }
          onRetry={() => refetch()}
        />
      ) : documents.length === 0 ? (
        <EmptyState
          title="No policy documents found"
          description={
            search || jurisdiction || statusFilter || domainFilter
              ? 'No documents match your active filters. Try clearing filters.'
              : 'Upload an official government policy PDF to inspect extracted text and run barrier assessments.'
          }
          icon={<FileText className="w-6 h-6" />}
          action={
            canUpload && !search && !jurisdiction && !statusFilter && !domainFilter ? (
              <Link
                to="/analysis/new"
                className="inline-flex items-center gap-2 px-4 py-2 bg-navy-800 hover:bg-navy-900 text-white text-sm font-medium rounded-md"
              >
                <FilePlus2 className="w-4 h-4" />
                Upload First Document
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
                  <th className="px-5 py-3">Document Title & File</th>
                  <th className="px-5 py-3">Metadata</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3">Pages</th>
                  <th className="px-5 py-3">Uploaded</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 bg-white">
                {documents.map((doc) => (
                  <tr key={doc.id} className="hover:bg-slate-50">
                    <td className="px-5 py-4">
                      <Link
                        to={`/documents/${doc.id}`}
                        className="font-semibold text-navy-900 hover:text-teal-700 block"
                      >
                        {doc.title}
                      </Link>
                      <span className="text-xs text-slate-500">{doc.file_name}</span>
                    </td>
                    <td className="px-5 py-4 text-xs text-slate-600 space-y-0.5">
                      <div>{doc.department || 'Department not specified'}</div>
                      <div className="capitalize">
                        {doc.jurisdiction} • {doc.document_type.replace('_', ' ')}
                        {doc.domain ? ` • ${doc.domain}` : ''}
                      </div>
                    </td>
                    <td className="px-5 py-4">
                      <div className="flex flex-col gap-1">
                        <StatusBadge status={doc.processing_status} type="processing" />
                        {doc.is_published ? (
                          <span className="inline-flex items-center gap-0.5 px-2 py-0.5 rounded text-[11px] font-semibold bg-emerald-100 text-emerald-800 border border-emerald-300 w-fit">
                            <Globe className="w-2.5 h-2.5" /> Published
                          </span>
                        ) : (
                          <span className="text-[11px] text-slate-400">
                            Unpublished
                          </span>
                        )}
                        {doc.processing_status === 'failed' && (
                          <div className="flex items-center gap-1 text-xs text-red-600 mt-0.5">
                            <AlertTriangle className="w-3 h-3" /> Check warnings
                          </div>
                        )}
                      </div>
                    </td>
                    <td className="px-5 py-4 text-slate-700 tabular-nums">
                      {doc.total_pages ?? '—'}
                    </td>
                    <td className="px-5 py-4 text-xs text-slate-600">
                      <div>{new Date(doc.created_at).toLocaleDateString()}</div>
                      {doc.uploader && <div className="text-slate-400">by {doc.uploader.name}</div>}
                    </td>
                    <td className="px-5 py-4 text-right space-x-2 whitespace-nowrap">
                      <Link
                        to={`/documents/${doc.id}`}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-medium text-navy-800 bg-navy-50 hover:bg-navy-100 rounded"
                      >
                        <Eye className="w-3.5 h-3.5" /> Inspect
                      </Link>
                      {isAdmin && (
                        <button
                          type="button"
                          onClick={() => publishMutation.mutate(doc.id)}
                          disabled={publishingId === doc.id}
                          className={`inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-medium rounded transition-colors ${
                            doc.is_published
                              ? 'bg-emerald-50 text-emerald-800 hover:bg-red-50 hover:text-red-700 border border-emerald-300'
                              : 'bg-teal-600 hover:bg-teal-700 text-white'
                          }`}
                          title={doc.is_published ? 'Click to unpublish from Citizen Portal' : 'Publish to Citizen Portal'}
                        >
                          <Globe className={`w-3 h-3 ${publishingId === doc.id ? 'animate-spin' : ''}`} />
                          {publishingId === doc.id
                            ? 'Updating...'
                            : doc.is_published
                            ? 'Published'
                            : 'Publish'}
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => handleDownload(doc.id, doc.file_name)}
                        title="Download original PDF"
                        className="inline-flex items-center p-1.5 text-slate-600 hover:text-navy-900 hover:bg-slate-100 rounded"
                      >
                        <Download className="w-4 h-4" />
                      </button>
                      {isAdmin && (
                        <button
                          type="button"
                          onClick={() => {
                            if (window.confirm(`Delete "${doc.title}"? This removes all pages and findings.`)) {
                              deleteMutation.mutate(doc.id)
                            }
                          }}
                          title="Delete document (Admin)"
                          className="inline-flex items-center p-1.5 text-red-600 hover:bg-red-50 rounded"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
