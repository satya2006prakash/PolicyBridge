import { useQuery } from '@tanstack/react-query'
import { FileBarChart, Download } from 'lucide-react'
import { reportsApi } from '../services/api'
import { LoadingState, EmptyState, ErrorAlert } from '../components/common/States'
import type { Report } from '../types'

export function ReportsPage() {
  const { data: reports = [], isLoading, isError, error, refetch } = useQuery<Report[]>({
    queryKey: ['reports'],
    queryFn: async () => (await reportsApi.list()).data,
  })

  const handleDownload = async (id: string) => {
    try {
      const res = await reportsApi.download(id)
      const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }))
      const link = document.createElement('a')
      link.href = url
      link.setAttribute('download', `policybridge_report_${id.slice(0, 8)}.pdf`)
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.URL.revokeObjectURL(url)
    } catch {
      alert('Failed to download report.')
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Generated Policy Reports</h1>
        <p className="text-sm text-slate-600 mt-1">
          Downloadable PDF policy barrier reports. Draft reports are labelled Unreviewed AI Analysis; Reviewed reports include only approved findings.
        </p>
      </div>

      {isLoading ? (
        <LoadingState message="Loading reports..." />
      ) : isError ? (
        <ErrorAlert
          message={(error as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Failed to load reports.'}
          onRetry={() => refetch()}
        />
      ) : reports.length === 0 ? (
        <EmptyState
          title="No reports generated yet"
          description="Complete an analysis and generate a PDF report from the Analysis Workspace."
          icon={<FileBarChart className="w-6 h-6" />}
        />
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold text-slate-600 uppercase">
                <tr>
                  <th className="px-5 py-3">Report ID</th>
                  <th className="px-5 py-3">Classification</th>
                  <th className="px-5 py-3">Findings</th>
                  <th className="px-5 py-3">Generated</th>
                  <th className="px-5 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 bg-white">
                {reports.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50">
                    <td className="px-5 py-3.5 font-mono text-xs text-navy-900">{r.id.slice(0, 8).toUpperCase()}</td>
                    <td className="px-5 py-3.5">
                      <span
                        className={`px-2 py-0.5 rounded text-xs font-medium ${
                          r.report_type === 'reviewed'
                            ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                            : 'bg-amber-50 text-amber-800 border border-amber-200'
                        }`}
                      >
                        {r.report_type === 'reviewed' ? 'Reviewed' : 'Unreviewed AI Analysis'}
                      </span>
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-600">
                      {r.approved_finding_count} approved / {r.finding_count} total
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-600">
                      {new Date(r.created_at).toLocaleString()}
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <button
                        type="button"
                        onClick={() => handleDownload(r.id)}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-navy-800 hover:bg-navy-900 text-white rounded"
                      >
                        <Download className="w-3.5 h-3.5" /> Download PDF
                      </button>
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
