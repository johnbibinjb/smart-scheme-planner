import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ClipboardList,
  Compass,
  FileText,
  FolderKanban,
  Pencil,
  ShieldCheck,
} from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'

import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
import { PageHeader } from '@/components/common/PageHeader'
import { PlanningSteps } from '@/components/common/PlanningSteps'
import { ProjectStatusBadge } from '@/components/common/StatusBadges'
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
import { useAsyncData } from '@/hooks/useAsyncData'
import { formatCurrency, formatDate } from '@/lib/format'
import { listProjectDocuments } from '@/services/api/documents'
import { listProjects, getProject } from '@/services/api/projects'
import type { ProjectDocument } from '@/types/documents'
import type { Project } from '@/types/projects'

interface RequirementCheck {
  label: string
  complete: boolean
  detail: string
}

function buildChecks(
  project: Project,
  documents: ProjectDocument[],
): RequirementCheck[] {
  const hasObjectives =
    Boolean(project.objective_text?.trim()) || project.objectives.length > 0
  const hasDpr = documents.some(
    (document) => document.document_type === 'dpr',
  )
  return [
    {
      label: 'Project record',
      complete: true,
      detail: `${project.code} is available in your authorized scope.`,
    },
    {
      label: 'Objectives',
      complete: hasObjectives,
      detail: hasObjectives
        ? `${project.objectives.length} structured objective(s) and an objective summary.`
        : 'Add an objective summary or at least one structured objective.',
    },
    {
      label: 'Activities',
      complete: project.activities.length > 0,
      detail:
        project.activities.length > 0
          ? `${project.activities.length} activit${project.activities.length === 1 ? 'y' : 'ies'} recorded.`
          : 'Add the works or services the project will deliver.',
    },
    {
      label: 'Estimated budget',
      complete: project.estimated_cost !== null,
      detail:
        project.estimated_cost !== null
          ? formatCurrency(project.estimated_cost)
          : 'Add an estimated cost so funding conditions can be screened later.',
    },
    {
      label: 'DPR available',
      complete: hasDpr,
      detail: hasDpr
        ? 'At least one DPR is attached to the project.'
        : 'Upload a DPR before a compliance assessment. Discovery can continue without it.',
    },
  ]
}

function ProjectPicker({ projects }: { projects: Project[] }) {
  return (
    <div className="space-y-4">
      <Alert variant="info" title="Start with a project record">
        Requirements are read from the project record rather than typed again.
        Select a project to review its planning inputs. The planning engine
        receives the same structured record plus an optional brief.
      </Alert>
      {projects.length === 0 ? (
        <EmptyState
          icon={FolderKanban}
          title="No projects are available"
          description="Create a development project first. Scheme planning always starts from a project record so its evidence can be traced."
          action={
            <Button asChild>
              <Link to="/projects/new">Create project</Link>
            </Button>
          }
        />
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {projects.map((project) => (
            <Link
              key={project.id}
              to={`/planning?project=${project.id}`}
              className="group rounded-lg border bg-card p-4 shadow-soft transition-colors hover:bg-muted/30"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="font-semibold group-hover:text-primary">
                    {project.title}
                  </p>
                  <p className="mt-1 font-mono text-[11px] text-muted-foreground">
                    {project.code}
                  </p>
                </div>
                <ProjectStatusBadge status={project.status} />
              </div>
              <p className="mt-3 text-xs text-muted-foreground">
                {[project.block?.name, project.district.name]
                  .filter(Boolean)
                  .join(', ')}{' '}
                · updated {formatDate(project.updated_at)}
              </p>
              <p className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-primary">
                Review requirements
                <ArrowRight className="size-3.5" aria-hidden="true" />
              </p>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}

export function PlanningRequirementsPage() {
  const [searchParams] = useSearchParams()
  const projectId = searchParams.get('project')

  const { status, data, error, reload } = useAsyncData(
    async (signal) => {
      if (!projectId) {
        const projects = await listProjects(
          { page: 1, page_size: 50, sort: 'updated_at', order: 'desc' },
          signal,
        )
        return { mode: 'picker' as const, projects: projects.items }
      }
      const [project, documents] = await Promise.all([
        getProject(projectId, signal),
        listProjectDocuments(projectId, signal),
      ])
      return { mode: 'project' as const, project, documents }
    },
    [projectId],
  )

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <PageHeader
        eyebrow="Scheme planning · Step 1"
        title="Project requirements"
        description="Review the structured project inputs that drive scheme discovery, recommendations, comparison and convergence checks. No ranking or eligibility decision is made on this page."
        actions={
          data?.mode === 'project' ? (
            <>
              <Button asChild variant="outline">
                <Link to={`/projects/${data.project.id}`}>
                  <FolderKanban aria-hidden="true" />
                  Project record
                </Link>
              </Button>
              <Button asChild variant="outline">
                <Link to={`/projects/${data.project.id}/edit`}>
                  <Pencil aria-hidden="true" />
                  Edit inputs
                </Link>
              </Button>
            </>
          ) : null
        }
      />

      <PlanningSteps current={1} />

      {status === 'loading' && !data ? (
        <LoadingState label="Loading planning requirements" rows={4} />
      ) : null}

      {status === 'error' ? (
        <ErrorState
          message={error?.message ?? 'The planning requirements could not be loaded.'}
          onRetry={reload}
        />
      ) : null}

      {data?.mode === 'picker' ? (
        <ProjectPicker projects={data.projects} />
      ) : null}

      {data?.mode === 'project' ? (
        <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_360px]">
          <div className="space-y-6">
            <Card>
              <CardHeader className="border-b bg-muted/30">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-primary">
                      Selected project
                    </p>
                    <CardTitle className="pt-1">{data.project.title}</CardTitle>
                    <CardDescription>
                      {data.project.code} · {data.project.district.name}
                      {data.project.block ? `, ${data.project.block.name}` : ''}
                      {data.project.panchayat
                        ? `, ${data.project.panchayat.name}`
                        : ''}
                    </CardDescription>
                  </div>
                  <ProjectStatusBadge status={data.project.status} />
                </div>
              </CardHeader>
              <CardContent className="space-y-5 pt-6">
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                    Objective summary
                  </p>
                  <p className="mt-2 whitespace-pre-line text-sm leading-relaxed">
                    {data.project.objective_text || 'No objective summary recorded.'}
                  </p>
                </div>
                <div className="grid gap-4 sm:grid-cols-3">
                  <div className="rounded-lg border bg-background p-3">
                    <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                      Estimated cost
                    </p>
                    <p className="mt-1 font-semibold">
                      {formatCurrency(data.project.estimated_cost)}
                    </p>
                  </div>
                  <div className="rounded-lg border bg-background p-3">
                    <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                      Activities
                    </p>
                    <p className="mt-1 font-semibold">
                      {data.project.activities.length}
                    </p>
                  </div>
                  <div className="rounded-lg border bg-background p-3">
                    <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                      Documents
                    </p>
                    <p className="mt-1 font-semibold">{data.documents.length}</p>
                  </div>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="border-b bg-muted/30">
                <div className="flex items-center gap-2">
                  <ClipboardList className="size-4 text-primary" aria-hidden="true" />
                  <CardTitle className="text-lg">Planning inputs</CardTitle>
                </div>
                <CardDescription>
                  A workflow readiness check, not an eligibility test.
                </CardDescription>
              </CardHeader>
              <CardContent className="pt-6">
                <ul className="space-y-3">
                  {buildChecks(data.project, data.documents).map((check) => (
                    <li
                      key={check.label}
                      className="flex items-start gap-3 rounded-lg border bg-background p-3"
                    >
                      {check.complete ? (
                        <CheckCircle2
                          className="mt-0.5 size-4 shrink-0 text-success"
                          aria-hidden="true"
                        />
                      ) : (
                        <AlertTriangle
                          className="mt-0.5 size-4 shrink-0 text-warning"
                          aria-hidden="true"
                        />
                      )}
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <p className="text-sm font-semibold">{check.label}</p>
                          <Badge variant={check.complete ? 'success' : 'warning'}>
                            {check.complete ? 'Ready' : 'Missing'}
                          </Badge>
                        </div>
                        <p className="mt-0.5 text-xs leading-relaxed text-muted-foreground">
                          {check.detail}
                        </p>
                      </div>
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="border-b bg-muted/30">
                <CardTitle className="text-lg">Recorded activities</CardTitle>
                <CardDescription>
                  These are the catalogue-matching inputs used by the planning
                  engine.
                </CardDescription>
              </CardHeader>
              <CardContent className="pt-6">
                {data.project.activities.length === 0 ? (
                  <p className="text-sm text-muted-foreground">
                    No activities recorded. Add them to improve discovery
                    quality.
                  </p>
                ) : (
                  <ul className="space-y-2">
                    {data.project.activities.map((activity) => (
                      <li
                        key={activity.id}
                        className="flex flex-col gap-1 rounded-md border bg-background px-3 py-2 text-sm sm:flex-row sm:items-center sm:justify-between"
                      >
                        <span>{activity.description}</span>
                        <span className="shrink-0 text-xs text-muted-foreground">
                          {activity.activity_code ?? 'No code'}
                          {activity.estimated_cost
                            ? ` · ${formatCurrency(activity.estimated_cost)}`
                            : ''}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>
          </div>

          <aside className="space-y-4">
            <Card className="border-primary/20 bg-primary/5">
              <CardContent className="space-y-3 p-5">
                <div className="flex items-center gap-2">
                  <Compass className="size-4 text-primary" aria-hidden="true" />
                  <p className="text-sm font-semibold">Next: discovery</p>
                </div>
                <p className="text-xs leading-relaxed text-muted-foreground">
                  Browse current verified scheme versions. Catalogue facts are
                  real API data. Relevance ranking is available on the
                  recommendations step.
                </p>
                <Button asChild className="w-full">
                  <Link to={`/schemes?project=${data.project.id}`}>
                    Browse verified schemes
                    <ArrowRight aria-hidden="true" />
                  </Link>
                </Button>
                <Button asChild variant="outline" className="w-full">
                  <Link to={`/planning/recommendations?project=${data.project.id}`}>
                    Run scheme recommendations
                  </Link>
                </Button>
              </CardContent>
            </Card>

            <Card>
              <CardContent className="space-y-3 p-5">
                <div className="flex items-center gap-2">
                  <ShieldCheck className="size-4 text-primary" aria-hidden="true" />
                  <p className="text-sm font-semibold">Before compliance</p>
                </div>
                <p className="text-xs leading-relaxed text-muted-foreground">
                  A DPR and supporting approvals are needed for a compliance
                  assessment. Document extraction, officer fact review and
                  deterministic rule evaluation are available in the compliance
                  workspace.
                </p>
                <Button asChild variant="outline" className="w-full">
                  <Link to={`/compliance?project=${data.project.id}`}>
                    <FileText aria-hidden="true" />
                    Open DPR workspace
                  </Link>
                </Button>
              </CardContent>
            </Card>

            <Alert variant="info" title="No engine call is made from this step">
              The requirements screen reads only the project and document APIs.
              It does not call <code>/planning/analyze</code> and does not invent
              a planning brief.
            </Alert>
          </aside>
        </div>
      ) : null}
    </div>
  )
}
