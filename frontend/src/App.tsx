import type { ReactNode } from 'react'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { AuthProvider, useAuth } from './hooks/useAuth'
import { AppLayout } from './components/layout/AppLayout'
import { LoadingState } from './components/common/States'
import { LoginPage } from './pages/LoginPage'
import { AdminDashboardPage } from './pages/AdminDashboardPage'
import { AnalystDashboardPage } from './pages/AnalystDashboardPage'
import { ReviewerDashboardPage } from './pages/ReviewerDashboardPage'
import { DocumentsPage } from './pages/DocumentsPage'
import { NewAnalysisPage } from './pages/NewAnalysisPage'
import { DocumentDetailPage } from './pages/DocumentDetailPage'
import { AnalysisWorkspacePage } from './pages/AnalysisWorkspacePage'
import { FindingsPage } from './pages/FindingsPage'
import { FindingDetailPage } from './pages/FindingDetailPage'
import { ComparisonPage } from './pages/ComparisonPage'
import { ReviewQueuePage } from './pages/ReviewQueuePage'
import { ReportsPage } from './pages/ReportsPage'
import { AuditLogsPage } from './pages/AuditLogsPage'
import { UsersPage } from './pages/UsersPage'
import { SettingsPage } from './pages/SettingsPage'
import { CitizenPortalPage } from './pages/CitizenPortalPage'
import { CitizenFeedbackPage } from './pages/CitizenFeedbackPage'
import type { UserRole } from './types'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
})

function getDashboardPath(role: UserRole): string {
  if (role === 'admin') return '/admin/dashboard'
  if (role === 'reviewer') return '/reviewer/dashboard'
  return '/analyst/dashboard'
}

/** Wraps a route: redirects to /login if unauthenticated, to correct dashboard if wrong role */
function ProtectedRoute({
  children,
  roles,
}: {
  children: ReactNode
  roles?: UserRole[]
}) {
  const { isAuthenticated, isLoading, user } = useAuth()

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50">
        <LoadingState message="Verifying session..." />
      </div>
    )
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  if (roles && user && !roles.includes(user.role)) {
    // Redirect wrong-role users to their correct dashboard
    return <Navigate to={getDashboardPath(user.role)} replace />
  }

  return <AppLayout>{children}</AppLayout>
}

function PublicRoute({ children }: { children: ReactNode }) {
  const { isAuthenticated, isLoading, user } = useAuth()

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50">
        <LoadingState message="Checking session..." />
      </div>
    )
  }

  if (isAuthenticated && user) {
    return <Navigate to={getDashboardPath(user.role)} replace />
  }

  return <>{children}</>
}

/** Root "/" redirect — sends authenticated users to their role dashboard */
function RootRedirect() {
  const { isAuthenticated, isLoading, user } = useAuth()

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50">
        <LoadingState message="Loading..." />
      </div>
    )
  }

  if (!isAuthenticated || !user) {
    return <Navigate to="/login" replace />
  }

  return <Navigate to={getDashboardPath(user.role)} replace />
}

function AppRoutes() {
  return (
    <Routes>
      {/* Public */}
      <Route
        path="/login"
        element={
          <PublicRoute>
            <LoginPage />
          </PublicRoute>
        }
      />
      <Route path="/citizen" element={<CitizenPortalPage />} />
      <Route path="/citizen-portal" element={<CitizenPortalPage />} />
      <Route path="/portal" element={<CitizenPortalPage />} />

      {/* Root redirect */}
      <Route path="/" element={<RootRedirect />} />

      {/* Role-specific dashboards */}
      <Route
        path="/admin/dashboard"
        element={
          <ProtectedRoute roles={['admin']}>
            <AdminDashboardPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/analyst/dashboard"
        element={
          <ProtectedRoute roles={['analyst', 'admin']}>
            <AnalystDashboardPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/reviewer/dashboard"
        element={
          <ProtectedRoute roles={['reviewer', 'admin']}>
            <ReviewerDashboardPage />
          </ProtectedRoute>
        }
      />

      {/* Legacy /dashboard — redirect to role dashboard */}
      <Route path="/dashboard" element={<RootRedirect />} />

      {/* Shared protected routes */}
      <Route
        path="/documents"
        element={
          <ProtectedRoute>
            <DocumentsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/documents/:id"
        element={
          <ProtectedRoute>
            <DocumentDetailPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/analysis/new"
        element={
          <ProtectedRoute roles={['admin', 'analyst']}>
            <NewAnalysisPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/analyses/:id"
        element={
          <ProtectedRoute>
            <AnalysisWorkspacePage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/findings"
        element={
          <ProtectedRoute>
            <FindingsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/findings/:id"
        element={
          <ProtectedRoute>
            <FindingDetailPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/comparison"
        element={
          <ProtectedRoute>
            <ComparisonPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/reviews"
        element={
          <ProtectedRoute roles={['admin', 'reviewer']}>
            <ReviewQueuePage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/reports"
        element={
          <ProtectedRoute>
            <ReportsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/citizen-feedback"
        element={
          <ProtectedRoute>
            <CitizenFeedbackPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/audit-logs"
        element={
          <ProtectedRoute roles={['admin']}>
            <AuditLogsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/users"
        element={
          <ProtectedRoute roles={['admin']}>
            <UsersPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/settings"
        element={
          <ProtectedRoute>
            <SettingsPage />
          </ProtectedRoute>
        }
      />

      {/* Catch-all */}
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  )
}
