import {
  Columns3,
  Compass,
  FileBarChart,
  FolderKanban,
  GitMerge,
  LayoutDashboard,
  Lock,
  LogOut,
  Menu,
  Settings2,
  ShieldCheck,
  UserRound,
  X,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'

import { Logo } from '@/components/brand/Logo'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { useAuth } from '@/contexts/AuthContext'
import { useToast } from '@/contexts/ToastContext'
import { isReadOnly, type Capability } from '@/lib/capabilities'
import { getInitials, ROLE_LABELS } from '@/lib/format'
import { cn } from '@/lib/utils'

interface NavItem {
  label: string
  to: string
  icon: LucideIcon
  end?: boolean
  capabilities?: Capability[]
  mode?: 'any' | 'all'
}

interface NavSection {
  label: string
  items: NavItem[]
}

const sections: NavSection[] = [
  {
    label: 'Overview',
    items: [
      { label: 'Dashboard', to: '/', icon: LayoutDashboard, end: true },
      { label: 'Projects', to: '/projects', icon: FolderKanban },
    ],
  },
  {
    label: 'Scheme planning',
    items: [
      {
        label: 'Scheme Discovery',
        to: '/schemes',
        icon: Compass,
        capabilities: ['catalogue:read'],
      },
      {
        label: 'Scheme Comparison',
        to: '/comparison',
        icon: Columns3,
        capabilities: ['catalogue:read'],
      },
      {
        label: 'Scheme Convergence',
        to: '/convergence',
        icon: GitMerge,
        capabilities: ['planning:run'],
      },
    ],
  },
  {
    label: 'Compliance & reports',
    items: [
      {
        label: 'DPR Compliance',
        to: '/compliance',
        icon: ShieldCheck,
        capabilities: ['compliance:run', 'reports:read'],
      },
      {
        label: 'Reports',
        to: '/reports',
        icon: FileBarChart,
        capabilities: ['reports:read'],
      },
    ],
  },
]

function pageContext(pathname: string): string {
  if (pathname === '/') return 'Officer dashboard'
  if (pathname === '/projects') return 'Projects'
  if (pathname === '/projects/new') return 'Create project'
  if (/^\/projects\/[^/]+\/edit$/.test(pathname)) return 'Edit project'
  if (/^\/projects\/[^/]+$/.test(pathname)) return 'Project details'
  if (pathname === '/schemes') return 'Scheme discovery'
  if (/^\/schemes\/[^/]+$/.test(pathname)) return 'Scheme details'
  if (pathname === '/planning') return 'Planning requirements'
  if (pathname === '/planning/recommendations') return 'Scheme recommendations'
  if (pathname === '/comparison') return 'Scheme comparison'
  if (pathname === '/convergence') return 'Convergence assessment'
  if (pathname === '/compliance') return 'DPR compliance'
  if (/^\/compliance\/[^/]+$/.test(pathname)) return 'Assessment details'
  if (pathname === '/reports') return 'Reports'
  if (pathname === '/settings') return 'Settings'
  return 'Decision support workspace'
}

function NavigationContent({ onNavigate }: { onNavigate?: () => void }) {
  const { user, hasCapability } = useAuth()
  const navigate = useNavigate()
  const { signOut } = useAuth()
  const { notify } = useToast()
  const [signingOut, setSigningOut] = useState(false)

  const primaryRole = user?.roles[0]
  const roleLabel = primaryRole
    ? ROLE_LABELS[primaryRole.role_code] ?? primaryRole.role_name
    : 'No role grant'

  const handleSignOut = async () => {
    setSigningOut(true)
    try {
      await signOut()
      notify({ title: 'Signed out', variant: 'success' })
      navigate('/login', { replace: true })
    } catch {
      notify({
        title: 'Sign-out could not reach the authentication provider',
        description: 'The local session was cleared. Close the browser tab if you are on a shared device.',
        variant: 'error',
      })
      navigate('/login', { replace: true })
    } finally {
      setSigningOut(false)
    }
  }

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between border-b border-sidebar-border px-6 py-6">
        <Logo />
      </div>

      <div className="flex-1 overflow-y-auto px-4 py-6">
        {sections.map((section) => {
          const visible = section.items.filter((item) => {
            if (!item.capabilities?.length) return true
            const check =
              item.mode === 'all'
                ? item.capabilities.every((capability) =>
                    hasCapability(capability),
                  )
                : item.capabilities.some((capability) =>
                    hasCapability(capability),
                  )
            return check
          })
          if (visible.length === 0) return null
          return (
            <div key={section.label} className="mb-7">
              <p className="px-3 text-[11px] font-semibold uppercase tracking-[0.18em] text-sidebar-muted">
                {section.label}
              </p>
              <ul className="mt-2 space-y-1">
                {visible.map((item) => (
                  <li key={item.to}>
                    <NavLink
                      to={item.to}
                      end={item.end}
                      onClick={onNavigate}
                      className={({ isActive }) =>
                        cn(
                          'flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors',
                          isActive
                            ? 'bg-white/10 text-white ring-1 ring-white/10'
                            : 'text-sidebar-muted hover:bg-white/5 hover:text-sidebar-foreground',
                        )
                      }
                    >
                      <item.icon className="size-4" aria-hidden="true" />
                      <span className="truncate">{item.label}</span>
                    </NavLink>
                  </li>
                ))}
              </ul>
            </div>
          )
        })}

        <div className="mb-7">
          <p className="px-3 text-[11px] font-semibold uppercase tracking-[0.18em] text-sidebar-muted">
            Account
          </p>
          <ul className="mt-2 space-y-1">
            <li>
              <NavLink
                to="/settings"
                onClick={onNavigate}
                className={({ isActive }) =>
                  cn(
                    'flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors',
                    isActive
                      ? 'bg-white/10 text-white ring-1 ring-white/10'
                      : 'text-sidebar-muted hover:bg-white/5 hover:text-sidebar-foreground',
                  )
                }
              >
                <Settings2 className="size-4" aria-hidden="true" />
                Settings
              </NavLink>
            </li>
          </ul>
        </div>
      </div>

      <div className="space-y-3 border-t border-sidebar-border p-4">
        {user ? (
          <Link
            to="/settings"
            onClick={onNavigate}
            className="flex items-center gap-3 rounded-lg border border-white/10 bg-white/5 p-3 transition-colors hover:bg-white/10"
          >
            <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-sidebar-accent text-xs font-semibold text-white">
              {getInitials(user.full_name)}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-semibold text-sidebar-foreground">
                {user.full_name}
              </span>
              <span className="block truncate text-xs text-sidebar-muted">
                {roleLabel} · {primaryRole?.scope_label ?? 'Unscoped'}
              </span>
            </span>
            <UserRound className="size-4 shrink-0 text-sidebar-muted" aria-hidden="true" />
          </Link>
        ) : null}

        <div className="rounded-lg border border-white/10 bg-white/5 p-3">
          <div className="flex items-center gap-2 text-sidebar-foreground">
            <Lock className="size-3.5" aria-hidden="true" />
            <p className="text-[11px] font-semibold uppercase tracking-[0.12em]">
              Decision support only
            </p>
          </div>
          <p className="mt-1.5 text-xs leading-relaxed text-sidebar-muted">
            No approval, sanction or payment is issued by this application.
          </p>
        </div>

        <Button
          type="button"
          variant="ghost"
          className="w-full justify-start text-sidebar-muted hover:bg-white/5 hover:text-sidebar-foreground"
          onClick={handleSignOut}
          disabled={signingOut}
        >
          <LogOut aria-hidden="true" />
          {signingOut ? 'Signing out…' : 'Sign out'}
        </Button>
      </div>
    </div>
  )
}

export function AppShell() {
  const [mobileOpen, setMobileOpen] = useState(false)
  const location = useLocation()
  const { user } = useAuth()
  const readOnly = isReadOnly(user)
  const contextLabel = pageContext(location.pathname)
  const primaryRole = user?.roles[0]
  const roleLabel = primaryRole
    ? ROLE_LABELS[primaryRole.role_code] ?? primaryRole.role_name
    : ''

  useEffect(() => {
    setMobileOpen(false)
  }, [location.pathname, location.search])

  useEffect(() => {
    if (!mobileOpen) return
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setMobileOpen(false)
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [mobileOpen])

  return (
    <div className="min-h-screen lg:flex">
      <a
        href="#main-content"
        className="sr-only z-[70] rounded-md bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
      >
        Skip to content
      </a>

      <aside className="sticky top-0 hidden h-screen w-[280px] shrink-0 bg-sidebar lg:block">
        <NavigationContent />
      </aside>

      {mobileOpen ? (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div
            className="absolute inset-0 bg-foreground/50 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <div
            id="mobile-navigation"
            className="absolute inset-y-0 left-0 w-[300px] max-w-[85vw] bg-sidebar shadow-elevated"
          >
            <div className="flex items-center justify-between border-b border-sidebar-border px-4 py-3">
              <span className="text-sm font-semibold text-sidebar-foreground">
                Workspace navigation
              </span>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                className="text-sidebar-muted hover:bg-white/5 hover:text-sidebar-foreground"
                onClick={() => setMobileOpen(false)}
                aria-label="Close navigation"
              >
                <X aria-hidden="true" />
              </Button>
            </div>
            <div className="h-[calc(100%-57px)]">
              <NavigationContent onNavigate={() => setMobileOpen(false)} />
            </div>
          </div>
        </div>
      ) : null}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 border-b bg-background/90 backdrop-blur supports-[backdrop-filter]:bg-background/80">
          <div className="flex h-16 items-center justify-between gap-3 px-4 sm:px-6 lg:px-10">
            <div className="flex min-w-0 items-center gap-3">
              <Button
                type="button"
                variant="outline"
                size="icon"
                className="lg:hidden"
                onClick={() => setMobileOpen(true)}
                aria-label="Open navigation"
                aria-expanded={mobileOpen}
                aria-controls="mobile-navigation"
              >
                <Menu aria-hidden="true" />
              </Button>
              <div className="min-w-0">
                <p className="truncate text-[11px] font-semibold uppercase tracking-[0.16em] text-muted-foreground">
                  {contextLabel}
                </p>
                <p className="truncate text-sm font-semibold">
                  KKH-26 · Officer workspace
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              {readOnly ? (
                <Badge variant="warning" className="hidden sm:inline-flex">
                  Read-only role
                </Badge>
              ) : null}
              <Badge variant="secondary" className="hidden md:inline-flex">
                Officer workspace
              </Badge>
              {user ? (
                <Link
                  to="/settings"
                  className="flex items-center gap-2 rounded-full border bg-card py-1 pl-1 pr-3 shadow-sm transition-colors hover:bg-muted"
                  aria-label={`Open profile for ${user.full_name}`}
                >
                  <span className="flex size-8 items-center justify-center rounded-full bg-primary text-xs font-semibold text-primary-foreground">
                    {getInitials(user.full_name)}
                  </span>
                  <span className="hidden text-left sm:block">
                    <span className="block max-w-[160px] truncate text-xs font-semibold leading-tight">
                      {user.full_name}
                    </span>
                    <span className="block max-w-[160px] truncate text-[10px] leading-tight text-muted-foreground">
                      {roleLabel}
                    </span>
                  </span>
                </Link>
              ) : null}
            </div>
          </div>
        </header>

        <main
          id="main-content"
          tabIndex={-1}
          className="flex-1 px-4 py-8 sm:px-6 lg:px-10 lg:py-10"
        >
          <Outlet />
        </main>

        <footer className="border-t px-4 py-5 sm:px-6 lg:px-10">
          <div className="flex flex-col gap-2 text-xs text-muted-foreground sm:flex-row sm:items-center sm:justify-between">
            <p>SchemeWise AI · Tamil Nadu Skill Hackathon KKH-26</p>
            <p>
              Phase 4 decision-support workspace · deterministic rules with
              cited AI assistance
            </p>
          </div>
        </footer>
      </div>
    </div>
  )
}
