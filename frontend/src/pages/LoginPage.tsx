import { useState, type FormEvent } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { Eye, EyeOff, Lock, Mail, AlertCircle, BookOpen, ArrowRight } from 'lucide-react'
import { useAuth } from '../hooks/useAuth'
import { authApi } from '../services/api'
import { PwaInstallButton } from '../components/common/PwaInstallButton'
import type { UserRole } from '../types'

function getDashboardPath(role: UserRole): string {
  if (role === 'admin') return '/admin/dashboard'
  if (role === 'reviewer') return '/reviewer/dashboard'
  return '/analyst/dashboard'
}

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    setError(null)

    if (!email.trim() || !password) {
      setError('Please enter both your email address and password.')
      return
    }

    setIsSubmitting(true)
    try {
      await login(email.trim(), password)
      // After login() completes, the token is in localStorage; fetch role from /me
      const meRes = await authApi.me()
      const role: UserRole = meRes.data.role
      navigate(getDashboardPath(role), { replace: true })
    } catch (err: unknown) {
      const axiosErr = err as { response?: { status?: number; data?: { detail?: string } }; message?: string }
      if (axiosErr.response?.data?.detail) {
        setError(axiosErr.response.data.detail)
      } else if (!axiosErr.response) {
        setError('Unable to reach the authentication server. Please verify the backend service is running.')
      } else {
        setError('Sign-in failed. Please verify your credentials and try again.')
      }
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col justify-center py-8 sm:py-12 px-4 sm:px-6 lg:px-8">
      <div className="sm:mx-auto sm:w-full sm:max-w-md text-center">
        <img
          src="/logo.png"
          alt="PolicyBridge AI Logo"
          className="mx-auto h-24 sm:h-28 w-auto object-contain drop-shadow-sm mb-3"
        />
        <h1 className="text-2xl font-bold text-navy-900">PolicyBridge AI</h1>
        <p className="mt-1 text-sm text-slate-600">
          Smarter Policies. Stronger India.
        </p>
      </div>

      <div className="mt-6 sm:mx-auto sm:w-full sm:max-w-md">
        <div className="card p-6 sm:p-8">
          <div className="mb-6">
            <h2 className="text-lg font-semibold text-navy-900">Authorised Access Sign-In</h2>
            <p className="text-xs text-slate-500 mt-1">
              Restricted to authorised policy analysts, expert reviewers, and administrators.
            </p>
          </div>

          {error && (
            <div className="mb-5 bg-red-50 border border-red-200 rounded-md p-3 flex items-start gap-2.5 text-sm text-red-800" role="alert">
              <AlertCircle className="w-4 h-4 text-red-600 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-5" noValidate>
            <div>
              <label htmlFor="email" className="block text-sm font-medium text-slate-700 mb-1.5">
                Email Address
              </label>
              <div className="relative">
                <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  id="email"
                  name="email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="analyst@institution.gov"
                  className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-teal-600 focus:border-teal-600"
                />
              </div>
            </div>

            <div>
              <label htmlFor="password" className="block text-sm font-medium text-slate-700 mb-1.5">
                Password
              </label>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  id="password"
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="w-full pl-9 pr-10 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-teal-600 focus:border-teal-600"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1 text-slate-400 hover:text-slate-600"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              className="w-full py-2.5 px-4 bg-navy-800 hover:bg-navy-900 disabled:opacity-60 text-white text-sm font-medium rounded-md transition-colors focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-navy-800"
            >
              {isSubmitting ? 'Signing in...' : 'Sign In'}
            </button>
          </form>

          <div className="mt-6 pt-5 border-t border-slate-200 text-xs text-slate-500 space-y-1">
            <p>Account provisioning is managed by your system administrator.</p>
            <p className="text-slate-400">
              AI-generated findings on this platform are preliminary and require expert human review.
            </p>
          </div>
        </div>

        {/* Public Citizen Portal Entry */}
        <div className="mt-4 card p-4 bg-white/90 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <span className="w-9 h-9 rounded-lg bg-teal-50 text-teal-700 flex items-center justify-center shrink-0">
              <BookOpen className="w-4 h-4" />
            </span>
            <div className="min-w-0">
              <p className="text-sm font-semibold text-navy-900">Are you a citizen?</p>
              <p className="text-xs text-slate-500">
                View approved policy guides or report a barrier
              </p>
            </div>
          </div>
          <Link
            to="/citizen"
            className="inline-flex items-center justify-center gap-1 px-3 py-2 sm:py-1.5 text-xs font-medium bg-teal-700 hover:bg-teal-800 text-white rounded-md shrink-0 transition-colors w-full sm:w-auto"
          >
            Citizen Portal
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        {/* PWA Install Option */}
        <div className="mt-3">
          <PwaInstallButton variant="card" />
        </div>
      </div>
    </div>
  )
}
