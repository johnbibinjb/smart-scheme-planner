import {
  AlertTriangle,
  ArrowRight,
  BookOpen,
  Eye,
  EyeOff,
  Loader2,
  LockKeyhole,
  Scale,
  ShieldCheck,
} from 'lucide-react'
import type { FormEvent } from 'react'
import { useState } from 'react'
import { Navigate, useNavigate, useSearchParams } from 'react-router-dom'

import { Logo } from '@/components/brand/Logo'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Field, Input } from '@/components/ui/form'
import { useAuth } from '@/contexts/AuthContext'
import { useToast } from '@/contexts/ToastContext'
import { getApiDocsUrl, toApiError } from '@/services/api/client'
import { validateLogin } from '@/lib/validation'

const guardrails = [
  {
    icon: Scale,
    title: 'Rules decide, AI explains',
    description:
      'Eligibility outcomes come from deterministic, versioned rules — never a language model.',
  },
  {
    icon: BookOpen,
    title: 'Every result is cited',
    description:
      'Recommendations and checks trace to a scheme version, guideline clause and page.',
  },
  {
    icon: LockKeyhole,
    title: 'Private by default',
    description:
      'Documents stay in private storage behind authenticated, audited access.',
  },
]

function redirectTarget(value: string | null): string {
  if (!value || !value.startsWith('/') || value.startsWith('//')) return '/'
  if (value.startsWith('/login')) return '/'
  return value
}

export function LoginPage() {
  const { status, signIn } = useAuth()
  const { notify } = useToast()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const target = redirectTarget(searchParams.get('redirect'))

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [apiError, setApiError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  if (status === 'checking') {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background">
        <div role="status" className="flex items-center gap-3 text-sm text-muted-foreground">
          <Loader2 className="size-5 animate-spin" aria-hidden="true" />
          Checking your session…
        </div>
      </div>
    )
  }

  if (status === 'authenticated') {
    return <Navigate to={target} replace />
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setApiError(null)
    const validation = validateLogin(email, password)
    setErrors(validation.errors)
    if (!validation.ok) return

    setSubmitting(true)
    try {
      const profile = await signIn(email, password)
      notify({
        title: `Welcome, ${profile.full_name}`,
        description: 'Your role grants and geographic scope were loaded from the database.',
        variant: 'success',
      })
      navigate(target, { replace: true })
    } catch (error) {
      const apiErrorValue = toApiError(error)
      setApiError(
        apiErrorValue.status === 401
          ? 'The email or password was not accepted. Check your credentials and try again.'
          : apiErrorValue.message,
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="grid min-h-screen bg-background lg:grid-cols-[1.05fr_1fr]">
      <section className="relative hidden overflow-hidden bg-sidebar px-10 py-12 lg:flex lg:flex-col">
        <div
          aria-hidden="true"
          className="absolute inset-0 bg-paper-grid opacity-[0.08]"
        />
        <div
          aria-hidden="true"
          className="absolute -right-24 top-1/3 size-[420px] rounded-full bg-sidebar-accent/20 blur-3xl"
        />
        <div className="relative">
          <Logo />
        </div>

        <div className="relative mt-16 max-w-xl">
          <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-sidebar-accent">
            Government scheme planning & compliance
          </p>
          <h1 className="mt-5 text-balance font-display text-4xl font-semibold leading-[1.08] text-sidebar-foreground">
            Evidence before recommendation. Rules before approval.
          </h1>
          <p className="mt-5 text-pretty text-base leading-relaxed text-sidebar-muted">
            SchemeWise AI supports authorised officers in finding verified
            schemes, testing a project against official guidelines, and
            recording exactly which evidence informed each result.
          </p>

          <ul className="mt-10 space-y-4">
            {guardrails.map((item) => (
              <li key={item.title} className="flex items-start gap-3">
                <span className="flex size-9 shrink-0 items-center justify-center rounded-lg border border-white/10 bg-white/5 text-sidebar-foreground">
                  <item.icon className="size-4" aria-hidden="true" />
                </span>
                <div>
                  <p className="text-sm font-semibold text-sidebar-foreground">
                    {item.title}
                  </p>
                  <p className="mt-0.5 text-xs leading-relaxed text-sidebar-muted">
                    {item.description}
                  </p>
                </div>
              </li>
            ))}
          </ul>
        </div>

        <p className="relative mt-auto pt-12 text-xs leading-relaxed text-sidebar-muted">
          Decision support only. No administrative, financial or statutory
          approval is issued by this application.
        </p>
      </section>

      <section className="flex min-h-screen flex-col">
        <div className="border-b px-6 py-5 lg:hidden">
          <Logo compact tone="light" />
        </div>

        <div className="flex flex-1 items-center justify-center px-5 py-10 sm:px-8">
          <div className="w-full max-w-md">
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-primary">
              Authorised access
            </p>
            <h2 className="mt-2 font-display text-3xl font-semibold tracking-tight">
              Sign in to SchemeWise AI
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
              Use the government account provisioned for you. Roles and
              geographic scope are loaded from the database after sign-in.
            </p>

            {apiError ? (
              <Alert
                variant="error"
                title="Sign-in unsuccessful"
                className="mt-6"
              >
                <p>{apiError}</p>
                {apiError.toLowerCase().includes('not configured') ? (
                  <p className="mt-2">
                    The backend authentication provider is not configured in
                    this environment. An administrator must set the Supabase
                    URL and anon key before live sign-in can work.
                  </p>
                ) : null}
              </Alert>
            ) : null}

            <form className="mt-7 space-y-5" onSubmit={handleSubmit} noValidate>
              <Field id="email" label="Official email" required error={errors.email}>
                <Input
                  id="email"
                  name="email"
                  type="email"
                  autoComplete="email"
                  inputMode="email"
                  placeholder="officer@department.gov.in"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  aria-invalid={Boolean(errors.email)}
                  aria-describedby={errors.email ? 'email-error' : undefined}
                  disabled={submitting}
                />
              </Field>

              <Field id="password" label="Password" required error={errors.password}>
                <div className="relative">
                  <Input
                    id="password"
                    name="password"
                    type={showPassword ? 'text' : 'password'}
                    autoComplete="current-password"
                    placeholder="At least 8 characters"
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    aria-invalid={Boolean(errors.password)}
                    aria-describedby={
                      errors.password ? 'password-error' : undefined
                    }
                    disabled={submitting}
                    className="pr-12"
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="absolute right-1 top-0 size-10 text-muted-foreground"
                    onClick={() => setShowPassword((value) => !value)}
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                  >
                    {showPassword ? (
                      <EyeOff aria-hidden="true" />
                    ) : (
                      <Eye aria-hidden="true" />
                    )}
                  </Button>
                </div>
              </Field>

              <Button type="submit" className="w-full" disabled={submitting}>
                {submitting ? (
                  <>
                    <Loader2 className="animate-spin" aria-hidden="true" />
                    Signing in…
                  </>
                ) : (
                  <>
                    Sign in
                    <ArrowRight aria-hidden="true" />
                  </>
                )}
              </Button>
            </form>

            <div className="mt-6 rounded-lg border bg-muted/30 p-4">
              <div className="flex items-start gap-2">
                <ShieldCheck className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
                <p className="text-xs leading-relaxed text-muted-foreground">
                  Passwords are verified by Supabase Auth and never stored by
                  SchemeWise AI. Do not use a shared account; every assessment
                  and document action is audited against your profile.
                </p>
              </div>
            </div>

            <div className="mt-6 flex flex-wrap items-center justify-between gap-3 text-xs text-muted-foreground">
              <span className="inline-flex items-center gap-1.5">
                <AlertTriangle className="size-3.5" aria-hidden="true" />
                Accounts are provisioned by an administrator
              </span>
              <a
                href={getApiDocsUrl()}
                target="_blank"
                rel="noreferrer"
                className="font-semibold text-primary underline-offset-4 hover:underline"
              >
                API status reference
              </a>
            </div>

            <p className="mt-8 border-t pt-4 text-xs leading-relaxed text-muted-foreground">
              Need access? Contact your department administrator. Role grants
              and geographic scope are managed on the server, not in this
              browser.
            </p>
          </div>
        </div>
      </section>
    </div>
  )
}
