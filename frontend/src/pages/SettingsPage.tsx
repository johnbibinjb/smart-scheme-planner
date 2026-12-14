import {
  Building2,
  ExternalLink,
  KeyRound,
  LogOut,
  MapPin,
  ShieldCheck,
  UserRound,
  UsersRound,
} from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { PageHeader } from '@/components/common/PageHeader'
import { Alert } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { ConfirmDialog } from '@/components/ui/confirm-dialog'
import { useAuth } from '@/contexts/AuthContext'
import { useToast } from '@/contexts/ToastContext'
import { getInitials, ROLE_LABELS } from '@/lib/format'
import { getApiDocsUrl, toApiError } from '@/services/api/client'

const CAPABILITY_LABELS: Record<string, string> = {
  'projects:read': 'Read projects',
  'projects:write': 'Create and edit projects',
  'projects:delete': 'Delete projects',
  'documents:read': 'Read private documents',
  'documents:write': 'Upload and delete documents',
  'planning:run': 'Run scheme planning',
  'compliance:run': 'Run compliance assessments',
  'reports:read': 'Read reports',
  'reports:generate': 'Generate reports',
  'catalogue:read': 'Read scheme catalogue',
  'catalogue:write': 'Manage scheme catalogue',
  'audit:read': 'Read audit records',
  'users:manage': 'Manage users and roles',
}

export function SettingsPage() {
  const { user, capabilities, hasCapability, signOut } = useAuth()
  const { notify } = useToast()
  const navigate = useNavigate()
  const [signOutOpen, setSignOutOpen] = useState(false)
  const [signingOut, setSigningOut] = useState(false)

  const handleSignOut = async () => {
    setSigningOut(true)
    try {
      await signOut()
      notify({ title: 'Signed out', variant: 'success' })
      navigate('/login', { replace: true })
    } catch (error) {
      notify({
        title: 'Sign-out did not reach the provider',
        description: toApiError(error).message,
        variant: 'error',
      })
      navigate('/login', { replace: true })
    } finally {
      setSigningOut(false)
    }
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <PageHeader
        eyebrow="Account"
        title="Profile and access"
        description="Your identity, role grants and geographic scope are loaded from the server after sign-in. They cannot be changed from this browser."
        actions={
          <Button type="button" variant="outline" onClick={() => setSignOutOpen(true)}>
            <LogOut aria-hidden="true" />
            Sign out
          </Button>
        }
      />

      {!user ? (
        <Alert variant="error" title="No profile is loaded">
          The authenticated profile is unavailable. Sign out and sign in again, or
          contact an administrator if the problem persists.
        </Alert>
      ) : (
        <>
          <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
            <div className="space-y-6">
              <Card>
                <CardHeader className="border-b bg-muted/30">
                  <div className="flex items-center gap-4">
                    <span className="flex size-14 shrink-0 items-center justify-center rounded-full bg-primary text-lg font-semibold text-primary-foreground">
                      {getInitials(user.full_name)}
                    </span>
                    <div className="min-w-0">
                      <CardTitle className="text-xl">{user.full_name}</CardTitle>
                      <CardDescription>{user.email}</CardDescription>
                    </div>
                  </div>
                </CardHeader>
                <CardContent className="grid gap-4 pt-6 sm:grid-cols-2">
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                      Designation
                    </p>
                    <p className="mt-1 text-sm">
                      {user.designation ?? 'Not recorded'}
                    </p>
                  </div>
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                      Employee code
                    </p>
                    <p className="mt-1 text-sm">
                      {user.employee_code ?? 'Not recorded'}
                    </p>
                  </div>
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                      Department
                    </p>
                    <p className="mt-1 text-sm">
                      {user.department_name ?? 'Not recorded'}
                    </p>
                  </div>
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                      Account status
                    </p>
                    <p className="mt-1">
                      <Badge variant={user.is_active ? 'success' : 'destructive'}>
                        {user.is_active ? 'Active' : 'Inactive'}
                      </Badge>
                    </p>
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="border-b bg-muted/30">
                  <div className="flex items-center gap-2">
                    <MapPin className="size-4 text-primary" aria-hidden="true" />
                    <CardTitle className="text-lg">Role grants &amp; scope</CardTitle>
                  </div>
                  <CardDescription>
                    Effective grants reloaded from the database on each API
                    request. The backend is the authorization authority.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3 pt-5">
                  {user.roles.length === 0 ? (
                    <p className="text-sm text-muted-foreground">
                      No role grants are assigned. Most workspaces will be
                      unavailable.
                    </p>
                  ) : (
                    user.roles.map((grant, index) => (
                      <div
                        key={`${grant.role_code}-${grant.scope_type}-${index}`}
                        className="flex flex-col gap-2 rounded-lg border bg-background p-3 sm:flex-row sm:items-center sm:justify-between"
                      >
                        <div>
                          <p className="text-sm font-semibold">
                            {ROLE_LABELS[grant.role_code] ?? grant.role_name}
                          </p>
                          <p className="mt-0.5 font-mono text-[11px] text-muted-foreground">
                            {grant.role_code}
                          </p>
                        </div>
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge variant="outline">{grant.scope_type}</Badge>
                          <span className="text-xs text-muted-foreground">
                            {grant.scope_label}
                          </span>
                        </div>
                      </div>
                    ))
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="border-b bg-muted/30">
                  <div className="flex items-center gap-2">
                    <ShieldCheck className="size-4 text-primary" aria-hidden="true" />
                    <CardTitle className="text-lg">Interface capabilities</CardTitle>
                  </div>
                  <CardDescription>
                    Controls shown to you are limited to these capabilities. The
                    API independently enforces the same permissions.
                  </CardDescription>
                </CardHeader>
                <CardContent className="pt-5">
                  {capabilities.size === 0 ? (
                    <p className="text-sm text-muted-foreground">
                      No capabilities are available to this profile.
                    </p>
                  ) : (
                    <div className="flex flex-wrap gap-2">
                      {[...capabilities].map((capability) => (
                        <Badge key={capability} variant="secondary">
                          {CAPABILITY_LABELS[capability] ?? capability}
                        </Badge>
                      ))}
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>

            <aside className="space-y-4">
              <Card>
                <CardHeader className="border-b bg-muted/30">
                  <div className="flex items-center gap-2">
                    <UserRound className="size-4 text-primary" aria-hidden="true" />
                    <CardTitle className="text-lg">Account changes</CardTitle>
                  </div>
                </CardHeader>
                <CardContent className="space-y-2 pt-5 text-xs leading-relaxed text-muted-foreground">
                  <p>
                    Name, designation, department, role grants and geographic
                    scope are managed by an administrator in the database.
                  </p>
                  <p>
                    Profile editing, password reset and user administration APIs
                    are not part of this build. No editable control is shown
                    that cannot persist a change.
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="border-b bg-muted/30">
                  <div className="flex items-center gap-2">
                    <KeyRound className="size-4 text-primary" aria-hidden="true" />
                    <CardTitle className="text-lg">Session</CardTitle>
                  </div>
                </CardHeader>
                <CardContent className="space-y-3 pt-5 text-xs leading-relaxed text-muted-foreground">
                  <div className="flex items-start gap-2">
                    <ShieldCheck className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
                    <p>
                      The access token is held in session storage for this tab
                      only. A rejected token clears the session and returns you to
                      sign-in.
                    </p>
                  </div>
                  <div className="flex items-start gap-2">
                    <Building2 className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
                    <p>
                      Use only your own account. Document uploads, assessments and
                      administrative actions are audited against your profile.
                    </p>
                  </div>
                  <Button
                    type="button"
                    variant="outline"
                    className="w-full"
                    onClick={() => setSignOutOpen(true)}
                  >
                    <LogOut aria-hidden="true" />
                    Sign out of this tab
                  </Button>
                </CardContent>
              </Card>

              {hasCapability('users:manage') ? (
                <Card className="border-dashed bg-muted/20">
                  <CardHeader>
                    <div className="flex items-center gap-2">
                      <UsersRound className="size-4 text-warning" aria-hidden="true" />
                      <CardTitle className="text-lg">User administration</CardTitle>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-2 text-xs leading-relaxed text-muted-foreground">
                    <p>
                      Your administrator role can manage users at the database
                      level, but no user administration API is exposed in this
                      build. Role assignment screens are deferred.
                    </p>
                  </CardContent>
                </Card>
              ) : null}

              <Card>
                <CardContent className="space-y-2 p-5 text-xs leading-relaxed text-muted-foreground">
                  <p className="text-sm font-semibold text-foreground">
                    API reference
                  </p>
                  <p>
                    Inspect implemented endpoints and their schemas. Planning,
                    compliance, document extraction and report endpoints are
                    documented in the OpenAPI reference.
                  </p>
                  <a
                    href={getApiDocsUrl()}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 font-semibold text-primary underline-offset-4 hover:underline"
                  >
                    Open API documentation
                    <ExternalLink className="size-3.5" aria-hidden="true" />
                  </a>
                </CardContent>
              </Card>
            </aside>
          </div>

          <Alert variant="info" title="Decision support only">
            SchemeWise AI does not issue administrative, financial or statutory
            approvals. Role capabilities control access to features; they do not
            confer decision authority beyond an officer's existing powers.
          </Alert>
        </>
      )}

      <ConfirmDialog
        open={signOutOpen}
        title="Sign out of SchemeWise AI?"
        description="Your access token will be revoked with the authentication provider where possible and removed from this tab."
        confirmLabel="Sign out"
        busy={signingOut}
        onConfirm={handleSignOut}
        onCancel={() => setSignOutOpen(false)}
      />
    </div>
  )
}
