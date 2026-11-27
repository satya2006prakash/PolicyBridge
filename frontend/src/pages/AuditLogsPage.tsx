import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ScrollText } from 'lucide-react'
import { auditApi } from '../services/api'
import { LoadingState, EmptyState, ErrorAlert } from '../components/common/States'
import type { AuditLog } from '../types'

export function AuditLogsPage() {
  const [actionFilter, setActionFilter] = useState('')

  const { data, isLoading, isError, error, refetch } = useQuery<{ items: AuditLog[]; total: number }>({
    queryKey: ['audit-logs', actionFilter],
    queryFn: async () => (await auditApi.list({ action: actionFilter || undefined, limit: 100 })).data,
  })

  const logs = data?.items || []

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Audit Logs</h1>
          <p className="text-sm text-slate-600 mt-1">
            Non-sensitive trace of uploads, analyses, edits, reviews, exports, and user management actions.
          </p>
        </div>
        <input
          type="text"
          value={actionFilter}
          onChange={(e) => setActionFilter(e.target.value)}
          placeholder="Filter by action..."
          className="px-3 py-2 text-sm border border-slate-300 rounded-md bg-white sm:w-64"
        />
      </div>

      {isLoading ? (
        <LoadingState message="Loading audit trail..." />
      ) : isError ? (
        <ErrorAlert
          message={(error as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Failed to load audit logs.'}
          onRetry={() => refetch()}
        />
      ) : logs.length === 0 ? (
        <EmptyState title="No audit events recorded" description="Actions taken on the platform will appear here." icon={<ScrollText className="w-6 h-6" />} />
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold text-slate-600 uppercase">
                <tr>
                  <th className="px-4 py-3">Timestamp</th>
                  <th className="px-4 py-3">Actor</th>
                  <th className="px-4 py-3">Action</th>
                  <th className="px-4 py-3">Entity</th>
                  <th className="px-4 py-3">Metadata</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 bg-white">
                {logs.map((log) => (
                  <tr key={log.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 text-slate-600 whitespace-nowrap">
                      {new Date(log.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3 font-medium text-navy-900">{log.user_name || 'System'}</td>
                    <td className="px-4 py-3 font-mono text-teal-700">{log.action}</td>
                    <td className="px-4 py-3 text-slate-600">
                      {log.entity_type ? `${log.entity_type} (${log.entity_id?.slice(0, 8) || '—'})` : '—'}
                    </td>
                    <td className="px-4 py-3 text-slate-500 font-mono max-w-xs truncate">
                      {log.metadata_json ? JSON.stringify(log.metadata_json) : '—'}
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
