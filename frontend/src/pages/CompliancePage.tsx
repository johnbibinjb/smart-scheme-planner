import {
  ArrowRight,
  FileSearch,
  FolderKanban,
  History,
  Loader2,
  Play,
  ScanText,
  ShieldCheck,
} from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'

import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
import { PageHeader } from '@/components/common/PageHeader'
import { Pagination } from '@/components/common/Pagination'
import {
  EvidenceBadge,
  ProjectStatusBadge,
  RunStatusBadge,
} from '@/components/common/StatusBadges'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Field, Select } from '@/components/ui/form'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { useAuth } from '@/contexts/AuthContext'
import { DocumentsPanel } from '@/features/documents/DocumentsPanel'
import { FactsPanel } from '@/features/documents/FactsPanel'
import { useAsyncData } from '@/hooks/useAsyncData'
import { formatDate, RUN_STATUS_LABELS } from '@/lib/format'
import { toApiError } from '@/services/api/client'
import { listAssessments, runAssessment } from '@/services/api/compliance'
import { listProjects, getProject } from '@/services/api/projects'
import { listSchemes } from '@/services/api/schemes'
import type { AssessmentSummary, RunStatus } from '@/types/compliance'
import type { Project } from '@/types/projects'

const RUN_STATUSES = Object.keys(RUN_STATUS_LABELS) as RunStatus[]

function ProjectPicker({ projects }: { projects: Project[] }) {
  return (
    <Card>
      <CardHeader className="border-b bg-muted/30">
        <CardTitle className="text-lg">Choose a project</CardTitle>
        <CardDescription>
          Compliance is assessed against a project, a selected scheme version
          and the uploaded DPR evidence.
        </CardDescription>
      </CardHeader>
      <CardContent className="pt-5">
        {projects.length === 0 ? (
          <div className="space-y-4">
            <p className="text-sm text-muted-foreground">
              No projects are visible in your authorized scope.
            </p>
            <Button asChild>
              <Link to="/projects/new">Create project</Link>
            </Button>
          </div>
        ) : (
          <ul className="grid gap-2 md:grid-cols-2">
            {projects.map((project) => (
              <li key={project.id}>
                <Link
                  to={`/compliance?project=${project.id}`}
                  className="group flex items-start justify-between gap-3 rounded-lg border bg-background p-3 transition-colors hover:bg-muted/40"
                >
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-semibold group-hover:text-primary">
                      {project.title}
                    </span>
                    <span className="mt-0.5 block font-mono text-[11px] text-muted-foreground">
                      {project.code} · {project.district.name}
                    </span>
                  </span>
                  <ProjectStatusBadge status={project.status} />
                </Link>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}

function AssessmentHistory({
  assessments,
  loading,
  error,
  onRetry,
  projectId,
  statusFilter,
  page,
  onStatusChange,
  onPageChange,
  pages,
  total,
}: {
  assessments: AssessmentSummary[] | null
  loading: boolean
  error: string | null
  onRetry: () => void
  projectId: string | null
  statusFilter: RunStatus | ''
  page: number
  onStatusChange: (status: RunStatus | '') => void
  onPageChange: (page: number) => void
  pages: number
  total: number
}) {
  return (
    <Card>
      <CardHeader className="border-b bg-muted/30">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <div className="flex items-center gap-2">
              <History className="size-4 text-primary" aria-hidden="true" />
              <CardTitle className="text-lg">Assessment history</CardTitle>
            </div>
            <CardDescription>
              Stored runs with their evidence sufficiency. New runs are evaluated
              deterministically against the selected verified scheme version.
            </CardDescription>
          </div>
          <Field id="assessment-status-filter" label="Run status" className="w-full sm:w-48">
            <Select
              id="assessment-status-filter"
              value={statusFilter}
              onChange={(event) =>
                onStatusChange(event.target.value as RunStatus | '')
              }
            >
              <option value="">All statuses</option>
              {RUN_STATUSES.map((value) => (
                <option key={value} value={value}>
                  {RUN_STATUS_LABELS[value]}
                </option>
              ))}
            </Select>
          </Field>
        </div>
      </CardHeader>
      <CardContent className="space-y-4 pt-5">
        {loading && !assessments ? (
          <LoadingState label="Loading assessment history" rows={3} />
        ) : null}

        {error ? (
          <ErrorState message={error} onRetry={onRetry} />
        ) : null}

        {assessments && assessments.length === 0 ? (
          <div className="rounded-lg border border-dashed bg-muted/20 p-6 text-center">
            <p className="text-sm font-semibold">No assessment runs recorded</p>
            <p className="mx-auto mt-1 max-w-lg text-xs leading-relaxed text-muted-foreground">
              {projectId
                ? 'No stored assessment exists for this project yet. Extract and review DPR facts, then run an assessment from the panel on the right.'
                : 'No stored assessment runs exist in your visible scope.'}
            </p>
          </div>
        ) : null}

        {assessments && assessments.length > 0 ? (
          <>
            <Table aria-label="Assessment history">
              <TableHeader>
                <TableRow>
                  <TableHead>Project</TableHead>
                  <TableHead>Scheme version</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="hidden md:table-cell">Evidence</TableHead>
                  <TableHead className="hidden sm:table-cell">Created</TableHead>
                  <TableHead className="text-right">Open</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {assessments.map((assessment) => (
                  <TableRow key={assessment.id}>
                    <TableCell>
                      <Link
                        to={`/compliance/${assessment.id}`}
                        className="font-semibold underline-offset-4 hover:text-primary hover:underline"
                      >
                        {assessment.project_title}
                      </Link>
                    </TableCell>
                    <TableCell>
                      <p className="text-sm">
                        {assessment.scheme_code === '—'
                          ? 'Unavailable'
                          : assessment.scheme_name}
                      </p>
                      <p className="mt-0.5 text-[11px] text-muted-foreground">
                        {assessment.scheme_code} · v
                        {assessment.scheme_version_no}
                      </p>
                    </TableCell>
                    <TableCell>
                      <RunStatusBadge status={assessment.status} />
                    </TableCell>
                    <TableCell className="hidden md:table-cell">
                      <EvidenceBadge sufficiency={assessment.evidence_sufficiency} />
                    </TableCell>
                    <TableCell className="hidden whitespace-nowrap text-xs text-muted-foreground sm:table-cell">
                      {formatDate(assessment.created_at)}
                    </TableCell>
                    <TableCell className="text-right">
                      <Button asChild variant="ghost" size="sm">
                        <Link to={`/compliance/${assessment.id}`}>View</Link>
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
            <Pagination
              page={page}
              pages={pages}
              total={total}
              onPageChange={onPageChange}
              disabled={loading}
            />
          </>
        ) : null}
      </CardContent>
    </Card>
  )
}

function AssessmentLauncher({ projectId }: { projectId: string }) {
  const navigate = useNavigate()
  const { hasCapability } = useAuth()
  const [schemeId, setSchemeId] = useState('')
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const { status, data, error: loadError, reload } = useAsyncData(
    (signal) => listSchemes({ page: 1, page_size: 100 }, signal),
    [projectId],
  )

  const schemes = (data?.items ?? []).filter(
    (scheme) => scheme.version.verification_status === 'verified',
  )
  const selected = schemes.find((scheme) => scheme.id === schemeId) ?? null
  const canRun = hasCapability('compliance:run')

  const handleRun = async () => {
    if (!selected) return
    setRunning(true)
    setError(null)
    try {
      const assessment = await runAssessment({
        project_id: projectId,
        scheme_version_id: selected.version.id,
      })
      navigate(`/compliance/${assessment.id}`)
    } catch (runError) {
      setError(toApiError(runError).message)
    } finally {
      setRunning(false)
    }
  }

  return (
    <Card className="border-primary/20">
      <CardHeader className="border-b bg-primary/5">
        <div className="flex items-center gap-2">
          <Play className="size-4 text-primary" aria-hidden="true" />
          <CardTitle className="text-lg">Run a compliance assessment</CardTitle>
        </div>
        <CardDescription>
          The deterministic evaluator loads one verified, effective rule set. It
          uses reviewed facts and uploaded evidence only.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4 pt-5">
        {!canRun ? (
          <Alert variant="warning" title="Your role cannot run compliance">
            Read-only roles can inspect stored assessments but cannot create a new
            run or review facts.
          </Alert>
        ) : null}

        {status === 'loading' && !data ? (
          <LoadingState label="Loading verified scheme versions" rows={2} />
        ) : null}

        {status === 'error' ? (
          <ErrorState
            message={
              loadError?.message ?? 'Verified scheme versions could not be loaded.'
            }
            onRetry={reload}
          />
        ) : null}

        {data && schemes.length === 0 ? (
          <Alert variant="warning" title="No verified scheme version is available">
            An assessment requires a current, verified scheme version and a
            verified rule set. None is available in your scope.
          </Alert>
        ) : null}

        {schemes.length > 0 ? (
          <>
            <Field
              id="assessment-scheme"
              label="Scheme"
              hint="Only the current verified version is shown. The backend re-resolves it when the run starts."
            >
              <Select
                id="assessment-scheme"
                value={schemeId}
                onChange={(event) => setSchemeId(event.target.value)}
                disabled={running || !canRun}
              >
                <option value="">Select a scheme</option>
                {schemes.map((scheme) => (
                  <option key={scheme.id} value={scheme.id}>
                    {scheme.code} · {scheme.name} (v{scheme.version.version_no})
                  </option>
                ))}
              </Select>
            </Field>

            {selected ? (
              <div className="rounded-md border bg-muted/20 p-3 text-xs leading-relaxed text-muted-foreground">
                Effective {formatDate(selected.version.effective_from)} –{' '}
                {formatDate(selected.version.effective_to)} ·{' '}
                {selected.version.is_synthetic
                  ? 'synthetic development data'
                  : 'verified catalogue data'}
              </div>
            ) : null}

            {error ? (
              <Alert variant="error" title="Assessment could not be started">
                {error}
              </Alert>
            ) : null}

            <Button
              type="button"
              className="w-full"
              onClick={handleRun}
              disabled={!selected || running || !canRun}
            >
              {running ? (
                <>
                  <Loader2 className="animate-spin" aria-hidden="true" />
                  Evaluating rules…
                </>
              ) : (
                <>
                  <ShieldCheck aria-hidden="true" />
                  Run assessment
                </>
              )}
            </Button>

            <p className="text-[11px] leading-relaxed text-muted-foreground">
              Missing facts, documents or approvals produce PENDING checks and
              corrective actions. They are never treated as a pass.
            </p>
          </>
        ) : null}
      </CardContent>
    </Card>
  )
}

export function CompliancePage() {
  const [params, setParams] = useSearchParams()
  const { hasCapability } = useAuth()
  const projectId = params.get('project')
  const page = Math.max(1, Number(params.get('page') ?? '1') || 1)
  const statusFilter = (params.get('status') ?? '') as RunStatus | ''
  const [factsVersion, setFactsVersion] = useState(0)

  const projectState = useAsyncData(
    async (signal) => {
      if (projectId) {
        return {
          project: await getProject(projectId, signal),
          projects: [] as Project[],
        }
      }
      const projects = await listProjects(
        { page: 1, page_size: 8, sort: 'updated_at', order: 'desc' },
        signal,
      )
      return { project: null, projects: projects.items }
    },
    [projectId],
  )

  const assessmentState = useAsyncData(
    (signal) =>
      listAssessments(
        {
          page,
          page_size: 10,
          project_id: projectId ?? undefined,
          status: statusFilter || undefined,
        },
        signal,
      ),
    [page, projectId, statusFilter],
  )

  const project = projectState.data?.project ?? null

  const updateStatus = (value: RunStatus | '') => {
    const next = new URLSearchParams(params)
    if (value) next.set('status', value)
    else next.delete('status')
    next.delete('page')
    setParams(next, { replace: true })
  }

  const updatePage = (value: number) => {
    const next = new URLSearchParams(params)
    next.set('page', String(value))
    setParams(next, { replace: true })
  }

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <PageHeader
        eyebrow="DPR compliance"
        title={
          project ? `Compliance workspace · ${project.code}` : 'DPR & compliance'
        }
        description={
          project
            ? project.title
            : 'Upload a DPR, review extracted facts and run deterministic rule assessments against verified scheme guidelines.'
        }
        actions={
          <>
            {project ? (
              <>
                <Button asChild variant="outline">
                  <Link to={`/projects/${project.id}`}>
                    <FolderKanban aria-hidden="true" />
                    Project record
                  </Link>
                </Button>
                <Button asChild variant="ghost">
                  <Link to="/compliance">All assessments</Link>
                </Button>
              </>
            ) : null}
          </>
        }
      />

      {projectState.status === 'error' ? (
        <ErrorState
          message={
            projectState.error?.message ??
            'The compliance workspace could not be loaded.'
          }
          onRetry={projectState.reload}
        />
      ) : null}

      {projectState.status === 'loading' && !projectState.data ? (
        <LoadingState label="Loading compliance workspace" rows={3} />
      ) : null}

      {!projectId && projectState.data ? (
        <ProjectPicker projects={projectState.data.projects} />
      ) : null}

      {project ? (
        <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_360px]">
          <div className="space-y-6">
            <Card>
              <CardHeader className="border-b bg-muted/30">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <FileSearch className="size-4 text-primary" aria-hidden="true" />
                      <CardTitle className="text-lg">DPR &amp; supporting documents</CardTitle>
                    </div>
                    <CardDescription>
                      Private files linked to this project. Uploads are validated
                      by extension, MIME type, size and content by the backend.
                    </CardDescription>
                  </div>
                  <ProjectStatusBadge status={project.status} />
                </div>
              </CardHeader>
              <CardContent className="pt-6">
                <DocumentsPanel
                  projectId={project.id}
                  projectStatus={project.status}
                  canWrite={hasCapability('documents:write')}
                  onExtracted={() => setFactsVersion((value) => value + 1)}
                />
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="border-b bg-muted/30">
                <div className="flex items-center gap-2">
                  <ScanText className="size-4 text-primary" aria-hidden="true" />
                  <CardTitle className="text-lg">Review extracted facts</CardTitle>
                </div>
                <CardDescription>
                  Candidate facts with page references and confidence. Confirm or
                  correct them before a compliance assessment uses them.
                </CardDescription>
              </CardHeader>
              <CardContent className="pt-6">
                <FactsPanel
                  projectId={project.id}
                  canReview={hasCapability('compliance:run')}
                  refreshKey={factsVersion}
                />
              </CardContent>
            </Card>

            <AssessmentHistory
              assessments={assessmentState.data?.items ?? null}
              loading={assessmentState.status === 'loading'}
              error={
                assessmentState.status === 'error'
                  ? assessmentState.error?.message ??
                    'Assessment history could not be loaded.'
                  : null
              }
              onRetry={assessmentState.reload}
              projectId={project.id}
              statusFilter={statusFilter}
              page={page}
              onStatusChange={updateStatus}
              onPageChange={updatePage}
              pages={assessmentState.data?.pages ?? 0}
              total={assessmentState.data?.total ?? 0}
            />
          </div>

          <aside className="space-y-4">
            <AssessmentLauncher projectId={project.id} />

            <Card>
              <CardContent className="space-y-3 p-5">
                <div className="flex items-center gap-2">
                  <ShieldCheck className="size-4 text-primary" aria-hidden="true" />
                  <p className="text-sm font-semibold">How results are read</p>
                </div>
                <p className="text-xs leading-relaxed text-muted-foreground">
                  PASS, FAIL and PENDING are produced only by the deterministic
                  rule evaluator and stored against a guideline version. The
                  interface displays those stored results; it never computes a
                  verdict from a document or an AI explanation.
                </p>
                <Button asChild variant="outline" className="w-full">
                  <Link to={`/reports?project=${project.id}`}>
                    <ArrowRight aria-hidden="true" />
                    Open reports workspace
                  </Link>
                </Button>
              </CardContent>
            </Card>
          </aside>
        </div>
      ) : null}

      {!projectId ? (
        <AssessmentHistory
          assessments={assessmentState.data?.items ?? null}
          loading={assessmentState.status === 'loading'}
          error={
            assessmentState.status === 'error'
              ? assessmentState.error?.message ??
                'Assessment history could not be loaded.'
              : null
          }
          onRetry={assessmentState.reload}
          projectId={null}
          statusFilter={statusFilter}
          page={page}
          onStatusChange={updateStatus}
          onPageChange={updatePage}
          pages={assessmentState.data?.pages ?? 0}
          total={assessmentState.data?.total ?? 0}
        />
      ) : null}
    </div>
  )
}
