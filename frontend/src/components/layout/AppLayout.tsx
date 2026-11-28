import { useState, type ReactNode } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard,
  FileText,
  FilePlus2,
  ShieldAlert,
  GitCompare,
  ClipboardCheck,
  FileBarChart,
  ScrollText,
  Users,
  Settings,
  LogOut,
  Menu,
  X,
  MessageSquare,
  Globe,
} from 'lucide-react'
import { useAuth } from '../../hooks/useAuth'
import { AiDisclaimerBanner } from '../common/States'
import { PwaInstallButton } from '../common/PwaInstallButton'
import type { UserRole } from '../../types'

interface NavItem {
  label: string
  to: string
  icon: typeof LayoutDashboard
  roles?: Array<'admin' | 'analyst' | 'reviewer'>
  exact?: boolean
}

function getDashboardPath(role: UserRole): string {
  if (role === 'admin') return '/admin/dashboard'
  if (role === 'reviewer') return '/reviewer/dashboard'
  return '/analyst/dashboard'
}

function getRoleBadgeStyle(role: UserRole): string {
  if (role === 'admin') return 'bg-purple-500/20 text-purple-200'
  if (role === 'reviewer') return 'bg-blue-500/20 text-blue-200'
  return 'bg-teal-500/20 text-teal-200'
}

function getRoleLabel(role: UserRole): string {
  if (role === 'admin') return 'Administrator'
  if (role === 'reviewer') return 'Expert Reviewer'
  return 'Policy Analyst'
}

const NAV_ITEMS: NavItem[] = [
  // Dashboard items — each role sees its own
  { label: 'Dashboard', to: '/admin/dashboard', icon: LayoutDashboard, roles: ['admin'], exact: true },
  { label: 'Dashboard', to: '/analyst/dashboard', icon: LayoutDashboard, roles: ['analyst'], exact: true },
  { label: 'Dashboard', to: '/reviewer/dashboard', icon: LayoutDashboard, roles: ['reviewer'], exact: true },
  // Shared items
  { label: 'Policy Documents', to: '/documents', icon: FileText },
  { label: 'New Analysis', to: '/analysis/new', icon: FilePlus2, roles: ['admin', 'analyst'] },
  { label: 'Findings', to: '/findings', icon: ShieldAlert },
  { label: 'Policy Comparison', to: '/comparison', icon: GitCompare, roles: ['admin', 'analyst'] },
  { label: 'Review Queue', to: '/reviews', icon: ClipboardCheck, roles: ['admin', 'reviewer'] },
  { label: 'Reports', to: '/reports', icon: FileBarChart },
  { label: 'Citizen Reports', to: '/citizen-feedback', icon: MessageSquare },
  { label: 'Citizen Portal', to: '/citizen', icon: Globe },
  { label: 'Audit Logs', to: '/audit-logs', icon: ScrollText, roles: ['admin'] },
  { label: 'User Management', to: '/users', icon: Users, roles: ['admin'] },
  { label: 'Settings', to: '/settings', icon: Settings },
]

export function AppLayout({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [sidebarOpen, setSidebarOpen] = useState(false)

  const visibleItems = NAV_ITEMS.filter(
    (item) => !item.roles || (user && item.roles.includes(user.role))
  )

  const dashboardPath = user ? getDashboardPath(user.role) : '/'

  const renderNavLinks = (onNavigate?: () => void) => (
    <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto" aria-label="Main navigation">
      {visibleItems.map((item) => {
        const Icon = item.icon
        return (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.exact ?? false}
            onClick={onNavigate}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded-md text-sm font-medium transition-colors ${
                isActive
                  ? 'bg-navy-700 text-white border-l-2 border-teal-400'
                  : 'text-slate-300 hover:bg-navy-800 hover:text-white'
              }`
            }
          >
            <Icon className="w-4 h-4 shrink-0" />
            <span>{item.label}</span>
          </NavLink>
        )
      })}
    </nav>
  )

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:flex-col lg:w-64 bg-navy-900 text-white shrink-0 border-r border-navy-800">
        <div
          onClick={() => navigate(dashboardPath)}
          className="px-5 py-4 border-b border-navy-800 cursor-pointer flex items-center gap-3 bg-navy-950/40"
        >
          <img
            src="/logo.png"
            alt="PolicyBridge AI Logo"
            className="w-10 h-10 object-contain rounded bg-white/10 p-0.5 shrink-0"
          />
          <div className="min-w-0">
            <div className="text-sm font-bold tracking-tight text-white leading-tight">PolicyBridge AI</div>
            <div className="text-[10px] text-teal-300 leading-tight mt-0.5">Smarter Policies. Stronger India.</div>
          </div>
        </div>

        {renderNavLinks()}

        <div className="p-4 border-t border-navy-800 bg-navy-900/80">
          {user && (
            <div className="flex items-center justify-between gap-2">
              <div className="min-w-0">
                <p className="text-sm font-medium text-white truncate">{user.name}</p>
                <span
                  className={`text-[10px] font-medium px-1.5 py-0.5 rounded-full ${getRoleBadgeStyle(user.role)}`}
                >
                  {getRoleLabel(user.role)}
                </span>
              </div>
              <button
                type="button"
                onClick={logout}
                title="Sign out"
                aria-label="Sign out"
                className="p-2 text-slate-400 hover:text-white hover:bg-navy-800 rounded-md transition-colors"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          )}
        </div>
      </aside>

      {/* Mobile / Tablet Drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-slate-900/50"
            onClick={() => setSidebarOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative w-64 max-w-full bg-navy-900 text-white flex flex-col z-10">
            <div className="px-5 py-4 border-b border-navy-800 flex items-center justify-between bg-navy-950/40">
              <div className="flex items-center gap-2.5">
                <img
                  src="/logo.png"
                  alt="PolicyBridge AI Logo"
                  className="w-8 h-8 object-contain rounded bg-white/10 p-0.5 shrink-0"
                />
                <div>
                  <span className="font-bold text-white text-sm">PolicyBridge AI</span>
                  <div className="text-[10px] text-teal-300 leading-none">Smarter Policies. Stronger India.</div>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setSidebarOpen(false)}
                className="p-1.5 text-slate-300 hover:text-white rounded"
                aria-label="Close menu"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            {renderNavLinks(() => setSidebarOpen(false))}
            {user && (
              <div className="p-4 border-t border-navy-800 flex items-center justify-between">
                <div className="min-w-0">
                  <p className="text-sm font-medium text-white truncate">{user.name}</p>
                  <span
                    className={`text-[10px] font-medium px-1.5 py-0.5 rounded-full ${getRoleBadgeStyle(user.role)}`}
                  >
                    {getRoleLabel(user.role)}
                  </span>
                </div>
                <button
                  type="button"
                  onClick={logout}
                  className="p-2 text-slate-400 hover:text-white rounded-md"
                  aria-label="Sign out"
                >
                  <LogOut className="w-4 h-4" />
                </button>
              </div>
            )}
          </aside>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="bg-white border-b border-slate-200 px-4 sm:px-6 py-3 flex items-center justify-between gap-4 sticky top-0 z-30">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden p-2 text-slate-600 hover:text-navy-900 hover:bg-slate-100 rounded-md"
              aria-label="Open navigation menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="lg:hidden flex items-center gap-2">
              <img src="/logo.png" alt="PolicyBridge AI Logo" className="h-7 w-auto object-contain" />
              <div className="font-bold text-navy-900 text-sm">PolicyBridge AI</div>
            </div>
          </div>

          <div className="hidden md:block flex-1 max-w-2xl">
            <AiDisclaimerBanner compact />
          </div>

          <div className="flex items-center gap-2 sm:gap-3 text-xs text-slate-600 shrink-0">
            <PwaInstallButton variant="compact" />
            {user && (
              <>
                <span className="hidden sm:inline text-slate-500 truncate max-w-[140px]">{user.name}</span>
                <span className="px-2 sm:px-2.5 py-1 rounded-full bg-navy-50 text-navy-800 font-medium capitalize border border-navy-100">
                  {getRoleLabel(user.role)}
                </span>
              </>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-4">
          <div className="md:hidden">
            <AiDisclaimerBanner compact />
          </div>
          {children}
        </main>
      </div>
    </div>
  )
}
