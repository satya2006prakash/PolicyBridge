import { useState, type FormEvent } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { UserPlus, AlertCircle } from 'lucide-react'
import { usersApi } from '../services/api'
import { useAuth } from '../hooks/useAuth'
import { LoadingState, ErrorAlert } from '../components/common/States'
import type { User } from '../types'

export function UsersPage() {
  const { user: currentUser } = useAuth()
  const queryClient = useQueryClient()

  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState<'analyst' | 'reviewer' | 'admin'>('analyst')
  const [formError, setFormError] = useState<string | null>(null)

  const { data: users = [], isLoading, isError, error, refetch } = useQuery<User[]>({
    queryKey: ['users'],
    queryFn: async () => (await usersApi.list()).data,
  })

  const createMutation = useMutation({
    mutationFn: () => usersApi.create({ name, email, password, role }),
    onSuccess: () => {
      setName('')
      setEmail('')
      setPassword('')
      setRole('analyst')
      setFormError(null)
      queryClient.invalidateQueries({ queryKey: ['users'] })
    },
    onError: (err: unknown) => {
      setFormError((err as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Could not create user.')
    },
  })

  const toggleStatusMutation = useMutation({
    mutationFn: ({ id, isActive }: { id: string; isActive: boolean }) => usersApi.updateStatus(id, isActive),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['users'] }),
  })

  const handleCreate = (e: FormEvent) => {
    e.preventDefault()
    if (!name.trim() || !email.trim() || password.length < 8) {
      setFormError('Provide name, valid email, and a password of at least 8 characters.')
      return
    }
    createMutation.mutate()
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">User Management</h1>
        <p className="text-sm text-slate-600 mt-1">Provision authorised analyst, reviewer, and administrator accounts.</p>
      </div>

      {/* Create user form */}
      <form onSubmit={handleCreate} className="card p-5 space-y-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-navy-900">
          <UserPlus className="w-4 h-4 text-teal-600" /> Provision New User
        </div>
        {formError && (
          <div className="bg-red-50 border border-red-200 text-red-800 text-xs p-3 rounded flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" /> {formError}
          </div>
        )}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <input
            type="text"
            placeholder="Full Name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
            className="px-3 py-2 text-sm border border-slate-300 rounded-md"
          />
          <input
            type="email"
            placeholder="Email Address"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            className="px-3 py-2 text-sm border border-slate-300 rounded-md"
          />
          <input
            type="password"
            placeholder="Initial Password (min 8 chars)"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            className="px-3 py-2 text-sm border border-slate-300 rounded-md"
          />
          <div className="flex gap-2">
            <select
              value={role}
              onChange={(e) => setRole(e.target.value as 'analyst' | 'reviewer' | 'admin')}
              className="flex-1 px-3 py-2 text-sm border border-slate-300 rounded-md bg-white"
            >
              <option value="analyst">Analyst</option>
              <option value="reviewer">Reviewer</option>
              <option value="admin">Admin</option>
            </select>
            <button
              type="submit"
              disabled={createMutation.isPending}
              className="px-4 py-2 bg-navy-800 hover:bg-navy-900 text-white text-sm font-medium rounded-md"
            >
              Create
            </button>
          </div>
        </div>
      </form>

      {/* Users Table */}
      {isLoading ? (
        <LoadingState message="Loading users..." />
      ) : isError ? (
        <ErrorAlert
          message={(error as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Failed to load users.'}
          onRetry={() => refetch()}
        />
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold text-slate-600 uppercase">
                <tr>
                  <th className="px-5 py-3">Name</th>
                  <th className="px-5 py-3">Email</th>
                  <th className="px-5 py-3">Role</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 bg-white">
                {users.map((u) => (
                  <tr key={u.id} className="hover:bg-slate-50">
                    <td className="px-5 py-3.5 font-medium text-navy-900">{u.name}</td>
                    <td className="px-5 py-3.5 text-slate-600">{u.email}</td>
                    <td className="px-5 py-3.5 capitalize text-slate-700">{u.role}</td>
                    <td className="px-5 py-3.5">
                      <span className={u.is_active ? 'badge-approved' : 'badge-rejected'}>
                        {u.is_active ? 'Active' : 'Deactivated'}
                      </span>
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      {u.role !== 'admin' && u.id !== currentUser?.id ? (
                        <button
                          type="button"
                          onClick={() => toggleStatusMutation.mutate({ id: u.id, isActive: !u.is_active })}
                          className="text-xs font-medium text-teal-700 hover:text-teal-600"
                        >
                          {u.is_active ? 'Deactivate' : 'Activate'}
                        </button>
                      ) : (
                        <span className="text-xs text-slate-400">Protected</span>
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
