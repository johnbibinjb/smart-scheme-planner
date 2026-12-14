import {
  ArrowRight,
  FileBarChart,
  FileClock,
  FileText,
  FolderKanban,
  ShieldCheck,
} from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'

import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
import { PageHeader } from '@/components/common/PageHeader'
import { Pagination } from '@/components/common/Pagination'
import {
  EvidenceBadge,
  RunStatusBadge,
} from '@/components/common/StatusBadges'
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
import { Field, Select } from '@/components/ui/form'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { useAsyncData } from '@/hooks/useAsyncData'
import { formatDate } from '@/lib/format'
import { listAssessments } from '@/services/api/compliance'
import { listProjects } from '@/services/api/projects'
import type { AssessmentSummary } from '@/types/compliance'
import type { Project } from '@/types/projects'

interface ReportsData {
  assessments: AssessmentSummary[]
  total: number
  pages: number
  projects: Project[]
}

export function ReportsPage() {
  const [params, setParams] = useSearchParams()
  const projectId = params.get('project') ?? ''
  const page = Math.max(1, Number(params.get('page') ?? '1') || 1)

  const { status, data, error, reload } = useAsyncData<ReportsData>(
    async (signal) => {
      const [assessments, projects] = await Promise.all([
        listAssessments(
          {
            page,
            page_size: 10,
            project_id: projectId || undefined,
          },
          signal,
        ),
        listProjects(
          { page: 1, page_size: 100, sort: 'updated_at', order: 'desc' },
          signal,
        ),
      ])
      return {
        assessments: assessments.items,
        total: assessments.total,
        pages: assessments.pages,
        projects: projects.items,
      }
    },
    [page, projectId],
  )

  const updateFilter = (value: string) => {
    const next = new URLSearchParams(params)
    if (value) next.set('project', value)
    else next.delete('project')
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
        eyebrow="Reports & exports"
        title="Reports workspace"
        description="Open a stored assessment to generate an immutable draft report from its deterministic results, missing items and officer reviews. A report is decision support, never a pass certificate."
      />

      <Alert variant="info" title="Generate a report from an assessment">
        Report generation is available on each assessment detail page. There is no
        global report archive API, so this workspace lists the stored runs from
        which a draft snapshot can be generated.
      </Alert>

      {status === 'loading' && !data ? (
        <LoadingState label="Loading report workspace" rows={4} />
      ) : null}

      {status === 'error' ? (
        <ErrorState
          message={
            error?.message ?? 'The report workspace could not be loaded.'
          }
          onRetry={reload}
        />
      ) : null}

      {data ? (
        <>
          <div className="grid gap-4 md:grid-cols-3">
            <Card>
              <CardContent className="p-5">
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                  Stored assessments
                </p>
                <p className="mt-2 font-display text-3xl font-semibold">
                  {data.total}
                </p>
                <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
                  Runs visible to your role, with optional project filter.
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-5">
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                  Generated reports
                </p>
                <p className="mt-2 flex items-center gap-2 font-display text-3xl font-semibold">
                  Per run
                  <Badge variant="info">Available</Badge>
                </p>
                <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
                  Open an assessment to generate and download a draft snapshot.
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-5">
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                  Evidence traceability
                </p>
                <p className="mt-2 font-display text-3xl font-semibold">
                  Check-by-check
                </p>
                <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
                  Stored assessments retain rule, clause and evidence references.
                </p>
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
                <div>
                  <div className="flex items-center gap-2">
                    <FileClock className="size-4 text-primary" aria-hidden="true" />
                    <CardTitle className="text-lg">Assessment history</CardTitle>
                  </div>
                  <CardDescription>
                    Sourced from the compliance API. Open a run to generate its
                    draft report.
                  </CardDescription>
                </div>
                <Field
                  id="report-project-filter"
                  label="Project"
                  className="w-full sm:w-64"
                >
                  <Select
                    id="report-project-filter"
                    value={projectId}
                    onChange={(event) => updateFilter(event.target.value)}
                  >
                    <option value="">All visible projects</option>
                    {data.projects.map((project) => (
                      <option key={project.id} value={project.id}>
                        {project.code} · {project.title}
                      </option>
                    ))}
                  </Select>
                </Field>
              </div>
            </CardHeader>
            <CardContent className="space-y-4 pt-5">
              {data.assessments.length === 0 ? (
                <EmptyState
                  icon={FileBarChart}
                  title="No stored assessments to report on"
                  description="A report requires a completed assessment run. Start one from the compliance workspace."
                  action={
                    <Button asChild variant="outline">
                      <Link to="/compliance">
                        <ShieldCheck aria-hidden="true" />
                        Open compliance workspace
                      </Link>
                    </Button>
                  }
                />
              ) : (
                <>
                  <Table aria-label="Stored assessments available for reporting">
                    <TableHeader>
                      <TableRow>
                        <TableHead>Project</TableHead>
                        <TableHead>Scheme</TableHead>
                        <TableHead>Status</TableHead>
                        <TableHead className="hidden md:table-cell">Evidence</TableHead>
                        <TableHead className="hidden sm:table-cell">Created</TableHead>
                        <TableHead className="text-right">Open</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {data.assessments.map((assessment) => (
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
                            <EvidenceBadge
                              sufficiency={assessment.evidence_sufficiency}
                            />
                          </TableCell>
                          <TableCell className="hidden whitespace-nowrap text-xs text-muted-foreground sm:table-cell">
                            {formatDate(assessment.created_at)}
                          </TableCell>
                          <TableCell className="text-right">
                            <Button asChild variant="ghost" size="sm">
                              <Link to={`/compliance/${assessment.id}`}>
                                View
                                <ArrowRight aria-hidden="true" />
                              </Link>
                            </Button>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                  <Pagination
                    page={page}
                    pages={data.pages}
                    total={data.total}
                    onPageChange={updatePage}
                    disabled={status === 'loading'}
                  />
                </>
              )}
            </CardContent>
          </Card>

          <div className="grid gap-4 md:grid-cols-2">
            <Card>
              <CardHeader>
                <div className="flex items-center gap-2">
                  <FileText className="size-4 text-primary" aria-hidden="true" />
                  <CardTitle className="text-lg">What a report will contain</CardTitle>
                </div>
                <CardDescription>
                  Contents of the immutable draft snapshot.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <ul className="space-y-2 text-sm text-muted-foreground">
                  <li className="rounded-md border bg-background px-3 py-2">
                    Project identity, location, objectives and budget
                  </li>
                  <li className="rounded-md border bg-background px-3 py-2">
                    Scheme version, guideline document and rule set used
                  </li>
                  <li className="rounded-md border bg-background px-3 py-2">
                    Every PASS, FAIL and PENDING result with its reason
                  </li>
                  <li className="rounded-md border bg-background px-3 py-2">
                    Missing documents, approvals and corrective actions
                  </li>
                  <li className="rounded-md border bg-background px-3 py-2">
                    Evidence references, assessment timestamp and generated-by record
                  </li>
                </ul>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <div className="flex items-center gap-2">
                  <FolderKanban className="size-4 text-primary" aria-hidden="true" />
                  <CardTitle className="text-lg">Safe use of reports</CardTitle>
                </div>
                <CardDescription>
                  Decision support boundaries that apply to any export.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <ul className="space-y-2 text-sm text-muted-foreground">
                  <li className="rounded-md border bg-background px-3 py-2">
                    A report summarizes stored checks; it is not a sanction or
                    eligibility certificate.
                  </li>
                  <li className="rounded-md border bg-background px-3 py-2">
                    PENDING checks stay visible and are never omitted as passes.
                  </li>
                  <li className="rounded-md border bg-background px-3 py-2">
                    Conflicting or superseded guideline versions require human
                    review.
                  </li>
                  <li className="rounded-md border bg-background px-3 py-2">
                    Generated reports must retain source references and timestamps.
                  </li>
                </ul>
              </CardContent>
            </Card>
          </div>
        </>
      ) : null}
    </div>
  )
}
