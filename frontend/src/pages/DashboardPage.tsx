import {
  ArrowRight,
  Columns3,
  Compass,
  FileBarChart,
  FolderKanban,
  GitMerge,
  Plus,
  ShieldCheck,
  Sparkles,
  type LucideIcon,
} from 'lucide-react'
import { Link } from 'react-router-dom'

import { PageHeader } from '@/components/common/PageHeader'
import { ErrorState } from '@/components/common/ErrorState'
import { ProjectStatusBadge, RunStatusBadge } from '@/components/common/StatusBadges'
import { ApiStatus } from '@/components/status/ApiStatus'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { useAuth } from '@/contexts/AuthContext'
import { useAsyncData } from '@/hooks/useAsyncData'
import {
  formatDateTime,
  formatNumber,
  PROJECT_STATUS_LABELS,
  ROLE_LABELS,
} from '@/lib/format'
import { listAssessments } from '@/services/api/compliance'
import { listProjects } from '@/services/api/projects'
import { listSchemes } from '@/services/api/schemes'
import type { Page } from '@/types/api'
import type { AssessmentSummary } from '@/types/compliance'
import type { Project, ProjectStatus } from '@/types/projects'

const PROJECT_STATUSES: ProjectStatus[] = [
  'draft',
  'planning',
  'compliance_review',
  'roadmap_ready',
  'archived',
]

const PENDING_RUN_STATUSES = ['queued', 'running', 'needs_review'] as const

interface DashboardData {
  projects: Page<Project>
  assessments: Page<AssessmentSummary>
  schemeTotal: number
  statusCounts: Record<ProjectStatus, number>
  pendingAssessments: number
}

function greeting(): string {
  const hour = new Date().getHours()
  if (hour < 12) return 'Good morning'
  if (hour < 17) return 'Good afternoon'
  return 'Good evening'
}

function StatCard({
  label,
  value,
  hint,
  icon: Icon,
  action,
}: {
  label: string
  value: string
  hint: string
  icon: LucideIcon
  action?: { to: string; label: string }
}) {
  return (
    <Card className="h-full">
      <CardContent className="flex h-full flex-col p-5">
        <div className="flex items-start justify-between gap-3">
          <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
            {label}
          </p>
          <span className="flex size-9 items-center justify-center rounded-lg bg-primary/10 text-primary">
            <Icon className="size-4" aria-hidden="true" />
          </span>
        </div>
        <p className="mt-4 font-display text-3xl font-semibold tracking-tight">
          {value}
        </p>
        <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
          {hint}
        </p>
        {action ? (
          <Link
            to={action.to}
            className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-primary underline-offset-4 hover:underline"
          >
            {action.label}
            <ArrowRight className="size-3.5" aria-hidden="true" />
          </Link>
        ) : null}
      </CardContent>
    </Card>
  )
}

export function DashboardPage() {
  const { user, hasCapability } = useAuth()
  const { status, data, error, reload } = useAsyncData<DashboardData>(
    async (signal) => {
      const [
        projects,
        assessments,
        schemes,
        ...statusPages
      ] = await Promise.all([
        listProjects(
          { page: 1, page_size: 6, sort: 'updated_at', order: 'desc' },
          signal,
        ),
        listAssessments({ page: 1, page_size: 6 }, signal),
        listSchemes({ page: 1, page_size: 1 }, signal),
        ...PROJECT_STATUSES.map((projectStatus) =>
          listProjects(
            { page: 1, page_size: 1, status: projectStatus },
            signal,
          ),
        ),
        ...PENDING_RUN_STATUSES.map((runStatus) =>
          listAssessments({ page: 1, page_size: 1, status: runStatus }, signal),
        ),
      ])

      const statusCounts = PROJECT_STATUSES.reduce(
        (accumulator, projectStatus, index) => {
          accumulator[projectStatus] = statusPages[index]?.total ?? 0
          return accumulator
        },
        {} as Record<ProjectStatus, number>,
      )
      const pendingAssessments = statusPages
        .slice(PROJECT_STATUSES.length)
        .reduce((sum, page) => sum + page.total, 0)

      return {
        projects,
        assessments,
        schemeTotal: schemes.total,
        statusCounts,
        pendingAssessments,
      }
    },
    [],
  )

  const firstName = user?.full_name.split(/\s+/)[0] ?? 'Officer'
  const primaryRole = user?.roles[0]
  const roleLabel = primaryRole
    ? ROLE_LABELS[primaryRole.role_code] ?? primaryRole.role_name
    : 'Officer'

  const activity = data
    ? [
        ...data.projects.items.map((project) => ({
          key: `project-${project.id}`,
          at: project.updated_at,
          title: `Project ${project.code} updated`,
          detail: project.title,
          to: `/projects/${project.id}`,
          badge: <ProjectStatusBadge status={project.status} />,
        })),
        ...data.assessments.items.map((assessment) => ({
          key: `assessment-${assessment.id}`,
          at: assessment.created_at,
          title: `Assessment ${assessment.scheme_code} · v${assessment.scheme_version_no}`,
          detail: assessment.project_title,
          to: `/compliance/${assessment.id}`,
          badge: <RunStatusBadge status={assessment.status} />,
        })),
      ]
        .sort((left, right) => right.at.localeCompare(left.at))
        .slice(0, 7)
    : []

  return (
    <div className="mx-auto max-w-7xl space-y-8">
      <PageHeader
        eyebrow="Officer workspace"
        title="Dashboard"
        description={
          <>
            {greeting()}, {firstName}. You are signed in as{' '}
            <span className="font-semibold text-foreground">{roleLabel}</span>
            {primaryRole ? ` for ${primaryRole.scope_label}` : ''}. Figures below
            reflect only projects, schemes and assessments your role may access.
          </>
        }
        actions={
          hasCapability('projects:write') ? (
            <Button asChild>
              <Link to="/projects/new">
                <Plus aria-hidden="true" />
                New project
              </Link>
            </Button>
          ) : null
        }
      />

      {status === 'error' ? (
        <ErrorState
          message={
            error?.message ??
            'The dashboard data could not be loaded from the API.'
          }
          onRetry={reload}
        />
      ) : null}

      {status === 'loading' && !data ? (
        <div
          aria-label="Loading dashboard"
          className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"
        >
          {Array.from({ length: 4 }).map((_, index) => (
            <Skeleton key={index} className="h-44 w-full" />
          ))}
        </div>
      ) : null}

      {data ? (
        <>
          <section aria-label="Key figures" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              label="Total projects"
              value={formatNumber(data.projects.total)}
              hint="Projects in your authorized geographic scope."
              icon={FolderKanban}
              action={{ to: '/projects', label: 'Open projects' }}
            />
            <StatCard
              label="Verified schemes"
              value={formatNumber(data.schemeTotal)}
              hint="Current effective versions only. Draft and superseded versions are excluded."
              icon={Compass}
              action={{ to: '/schemes', label: 'Browse catalogue' }}
            />
            <StatCard
              label="Pending assessments"
              value={formatNumber(data.pendingAssessments)}
              hint="Stored runs that are queued, running or waiting for review."
              icon={ShieldCheck}
              action={{ to: '/compliance', label: 'View compliance' }}
            />
            <Card className="h-full border-dashed bg-muted/20">
              <CardContent className="flex h-full flex-col p-5">
                <div className="flex items-start justify-between gap-3">
                  <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
                    Recommendations
                  </p>
                  <span className="flex size-9 items-center justify-center rounded-lg bg-warning/10 text-warning">
                    <Sparkles className="size-4" aria-hidden="true" />
                  </span>
                </div>
                <div className="mt-4 flex items-center gap-2">
                  <p className="font-display text-3xl font-semibold tracking-tight">
                    —
                  </p>
                  <Badge variant="info">Per project</Badge>
                </div>
                <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
                  Recommendations are generated and stored per project. No
                  aggregate count is invented.
                </p>
                <Link
                  to="/projects"
                  className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-primary underline-offset-4 hover:underline"
                >
                  Open projects
                  <ArrowRight className="size-3.5" aria-hidden="true" />
                </Link>
              </CardContent>
            </Card>
          </section>

          <div className="grid gap-6 xl:grid-cols-3">
            <Card className="xl:col-span-2">
              <CardHeader className="border-b bg-muted/30">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <CardTitle>Recent activity</CardTitle>
                    <CardDescription>
                      The latest project and stored-assessment updates visible to
                      you. There is no audit-feed endpoint in this build.
                    </CardDescription>
                  </div>
                  <Badge variant="outline">Live API data</Badge>
                </div>
              </CardHeader>
              <CardContent className="pt-5">
                {activity.length === 0 ? (
                  <p className="rounded-lg border border-dashed bg-muted/20 p-6 text-center text-sm text-muted-foreground">
                    No project or assessment activity is visible yet. Create a
                    project or open the scheme catalogue to begin.
                  </p>
                ) : (
                  <ol className="space-y-3">
                    {activity.map((item) => (
                      <li key={item.key}>
                        <Link
                          to={item.to}
                          className="flex flex-col gap-2 rounded-lg border bg-background p-3 transition-colors hover:bg-muted/40 sm:flex-row sm:items-center sm:justify-between"
                        >
                          <div className="min-w-0">
                            <p className="truncate text-sm font-semibold">
                              {item.title}
                            </p>
                            <p className="mt-0.5 truncate text-xs text-muted-foreground">
                              {item.detail}
                            </p>
                          </div>
                          <div className="flex shrink-0 items-center gap-2">
                            {item.badge}
                            <span className="text-xs text-muted-foreground">
                              {formatDateTime(item.at)}
                            </span>
                          </div>
                        </Link>
                      </li>
                    ))}
                  </ol>
                )}
              </CardContent>
            </Card>

            <div className="space-y-6">
              <Card>
                <CardHeader className="border-b bg-muted/30">
                  <CardTitle className="text-lg">Project status</CardTitle>
                  <CardDescription>
                    Distribution of projects currently visible to your role.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-4 pt-5">
                  {data.projects.total === 0 ? (
                    <p className="text-sm text-muted-foreground">
                      No projects have been created in your scope.
                    </p>
                  ) : (
                    PROJECT_STATUSES.map((projectStatus) => {
                      const count = data.statusCounts[projectStatus]
                      const percentage =
                        data.projects.total > 0
                          ? (count / data.projects.total) * 100
                          : 0
                      return (
                        <div key={projectStatus}>
                          <div className="flex items-center justify-between gap-2 text-xs">
                            <span className="font-medium">
                              {PROJECT_STATUS_LABELS[projectStatus]}
                            </span>
                            <span className="text-muted-foreground">
                              {formatNumber(count)}
                            </span>
                          </div>
                          <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-muted">
                            <div
                              className="h-full rounded-full bg-primary"
                              style={{ width: `${percentage}%` }}
                            />
                          </div>
                        </div>
                      )
                    })
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="border-b bg-muted/30">
                  <CardTitle className="text-lg">Quick actions</CardTitle>
                  <CardDescription>
                    Only implemented workflows are listed.
                  </CardDescription>
                </CardHeader>
                <CardContent className="grid gap-2 pt-5">
                  {hasCapability('planning:run') ? (
                    <Button asChild variant="outline" className="justify-start">
                      <Link to="/planning">
                        <GitMerge aria-hidden="true" />
                        Start scheme planning
                      </Link>
                    </Button>
                  ) : null}
                  <Button asChild variant="outline" className="justify-start">
                    <Link to="/comparison">
                      <Columns3 aria-hidden="true" />
                      Compare selected schemes
                    </Link>
                  </Button>
                  <Button asChild variant="outline" className="justify-start">
                    <Link to="/compliance">
                      <ShieldCheck aria-hidden="true" />
                      DPR &amp; compliance
                    </Link>
                  </Button>
                  <Button asChild variant="outline" className="justify-start">
                    <Link to="/reports">
                      <FileBarChart aria-hidden="true" />
                      Reports
                    </Link>
                  </Button>
                </CardContent>
              </Card>
            </div>
          </div>

          <Card>
            <CardContent className="flex flex-col gap-4 p-5 lg:flex-row lg:items-center lg:justify-between">
              <div className="max-w-2xl">
                <p className="text-sm font-semibold">Backend connectivity</p>
                <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
                  The workspace reads live Phase 2 APIs. Planning,
                  recommendation, extraction, convergence and report-generation
                  endpoints remain deferred and are shown as unavailable rather
                  than simulated.
                </p>
              </div>
              <ApiStatus className="w-full lg:max-w-md" />
            </CardContent>
          </Card>
        </>
      ) : null}
    </div>
  )
}
