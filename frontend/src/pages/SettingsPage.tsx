import { useState, type FormEvent } from 'react'
import { KeyRound, CheckCircle2, AlertCircle } from 'lucide-react'
import { authApi } from '../services/api'
import { useAuth } from '../hooks/useAuth'

export function SettingsPage() {
  const { user } = useAuth()
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  const handlePasswordChange = async (e: FormEvent) => {
    e.preventDefault()
    setMessage(null)
    setError(null)
    if (newPassword.length < 8) {
      setError('New password must be at least 8 characters.')
      return
    }
    setSaving(true)
    try {
      await authApi.changePassword(currentPassword, newPassword)
      setMessage('Password updated successfully.')
      setCurrentPassword('')
      setNewPassword('')
    } catch (err: unknown) {
      setError((err as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Password update failed.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Account & System Settings</h1>
        <p className="text-sm text-slate-600 mt-1">Manage your credentials and review account permissions.</p>
      </div>

      {user && (
        <div className="card p-6 grid grid-cols-1 sm:grid-cols-3 gap-4 text-sm">
          <div>
            <span className="text-xs text-slate-500 block">Name</span>
            <span className="font-medium text-navy-900">{user.name}</span>
          </div>
          <div>
            <span className="text-xs text-slate-500 block">Email</span>
            <span className="font-medium text-navy-900">{user.email}</span>
          </div>
          <div>
            <span className="text-xs text-slate-500 block">Assigned Role</span>
            <span className="font-medium text-navy-900 capitalize">{user.role}</span>
          </div>
        </div>
      )}

      <form onSubmit={handlePasswordChange} className="card p-6 space-y-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-navy-900">
          <KeyRound className="w-4 h-4 text-teal-600" /> Change Password
        </div>

        {message && (
          <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs p-3 rounded flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" /> {message}
          </div>
        )}
        {error && (
          <div className="bg-red-50 border border-red-200 text-red-800 text-xs p-3 rounded flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" /> {error}
          </div>
        )}

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">Current Password</label>
          <input
            type="password"
            value={currentPassword}
            onChange={(e) => setCurrentPassword(e.target.value)}
            required
            className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">New Password (min 8 characters)</label>
          <input
            type="password"
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            required
            className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md"
          />
        </div>

        <button
          type="submit"
          disabled={saving}
          className="px-4 py-2 bg-navy-800 hover:bg-navy-900 disabled:opacity-50 text-white text-sm font-medium rounded-md"
        >
          {saving ? 'Updating...' : 'Update Password'}
        </button>
      </form>
    </div>
  )
}
