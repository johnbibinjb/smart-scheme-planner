import {
  ArrowLeft,
  CalendarDays,
  CheckCircle2,
  Compass,
  FileText,
  Landmark,
  MapPin,
  Pencil,
  ShieldCheck,
  Trash2,
  Wallet,
} from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
import { PageHeader } from '@/components/common/PageHeader'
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
import { ConfirmDialog } from '@/components/ui/confirm-dialog'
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
import { useToast } from '@/contexts/ToastContext'
import { DocumentsPanel } from '@/features/documents/DocumentsPanel'
import { useAsyncData } from '@/hooks/useAsyncData'
import {
  formatCurrency,
  formatDate,
  formatDateTime,
  formatNumber,
  PROJECT_STATUS_LABELS,
} from '@/lib/format'
import { toApiError } from '@/services/api/client'
import {
  deleteProject,
  getProject,
  updateProject,
} from '@/services/api/projects'
import type { ProjectStatus } from '@/types/projects'

const TRANSITIONS: Record<ProjectStatus, ProjectStatus[]> = {
  draft: ['planning', 'archived'],
  planning: ['draft', 'compliance_review', 'archived'],
  compliance_review: ['planning', 'roadmap_ready', 'archived'],
  roadmap_ready: ['compliance_review', 'archived'],
  archived: [],
}

function locationText(project: {
  district: { name: string }
  block: { name: string } | null
  panchayat: { name: string } | null
}): string {
  return [project.panchayat?.name, project.block?.name, project.district.name]
    .filter(Boolean)
    .join(', ')
}

export function ProjectDetailPage() {
  const { projectId } = useParams<{ projectId: string }>()
  const navigate = useNavigate()
  const { hasCapability } = useAuth()
  const { notify } = useToast()
  const { status, data: project, error, reload } = useAsyncData(
    (signal) => {
      if (!projectId) throw new Error('No project identifier was provided.')
      return getProject(projectId, signal)
    },
    [projectId],
  )

  const [statusTarget, setStatusTarget] = useState<ProjectStatus | ''>('')
  const [pendingStatus, setPendingStatus] = useState<ProjectStatus | null>(null)
  const [statusBusy, setStatusBusy] = useState(false)
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [deleteBusy, setDeleteBusy] = useState(false)

  const applyStatus = async () => {
    if (!project || !pendingStatus) return
    setStatusBusy(true)
    try {
      await updateProject(project.id, { status: pendingStatus })
      notify({
        title: 'Project status updated',
        description: `The project is now ${PROJECT_STATUS_LABELS[pendingStatus]}. The change was appended to its status history.`,
        variant: 'success',
      })
      setPendingStatus(null)
      setStatusTarget('')
      reload()
    } catch (statusError) {
      notify({
        title: 'Status change rejected',
        description: toApiError(statusError).message,
        variant: 'error',
      })
    } finally {
      setStatusBusy(false)
    }
  }

  const handleDelete = async () => {
    if (!project) return
    setDeleteBusy(true)
    try {
      await deleteProject(project.id)
      notify({
        title: 'Project deleted',
        description: `${project.code} was removed. This action was audited.`,
        variant: 'success',
      })
      navigate('/projects', { replace: true })
    } catch (deleteError) {
      notify({
        title: 'Project could not be deleted',
        description: toApiError(deleteError).message,
        variant: 'error',
      })
    } finally {
      setDeleteBusy(false)
    }
  }

  if (status === 'loading' && !project) {
    return (
      <div className="mx-auto max-w-7xl">
        <LoadingState label="Loading project" rows={5} />
      </div>
    )
  }

  if (status === 'error' || !project) {
    return (
      <div className="mx-auto max-w-5xl space-y-4">
        <PageHeader
          eyebrow="Projects"
          title="Project could not be opened"
          actions={
            <Button asChild variant="outline">
              <Link to="/projects">
                <ArrowLeft aria-hidden="true" />
                All projects
              </Link>
            </Button>
          }
        />
        <ErrorState
          message={
            error?.message ??
            'The project does not exist or is outside your authorized scope.'
          }
          onRetry={reload}
        />
      </div>
    )
  }

  const canEdit =
    hasCapability('projects:write') &&
    (project.status === 'draft' || project.status === 'planning')
  const canPlan =
    hasCapability('planning:run') && project.status !== 'archived'
  const canCompliance =
    hasCapability('compliance:run') || hasCapability('reports:read')
  const canDelete = hasCapability('projects:delete')
  const transitions = TRANSITIONS[project.status]
  const budgetTotal = project.budgets.reduce(
    (sum, budget) => sum + Number(budget.amount),
    0,
  )

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <PageHeader
        eyebrow="Project details"
        title={project.title}
        description={
          <span className="inline-flex flex-wrap items-center gap-2">
            <span className="font-mono text-xs text-muted-foreground">
              {project.code}
            </span>
            <ProjectStatusBadge status={project.status} />
            <span>{locationText(project)}</span>
          </span>
        }
        actions={
          <>
            <Button asChild variant="outline">
              <Link to="/projects">
                <ArrowLeft aria-hidden="true" />
                Projects
              </Link>
            </Button>
            {canEdit ? (
              <Button asChild variant="outline">
                <Link to={`/projects/${project.id}/edit`}>
                  <Pencil aria-hidden="true" />
                  Edit
                </Link>
              </Button>
            ) : null}
            {canPlan ? (
              <Button asChild>
                <Link to={`/planning?project=${project.id}`}>
                  <Compass aria-hidden="true" />
                  Plan schemes
                </Link>
              </Button>
            ) : null}
          </>
        }
      />

      {project.status === 'archived' ? (
        <Alert variant="warning" title="This project is archived">
          The record remains readable for audit and reporting. It cannot be
          edited, and new documents cannot be uploaded until an authorized
          officer restores a permitted earlier status.
        </Alert>
      ) : null}

      <Card>
        <CardContent className="grid gap-4 p-5 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
              Estimated cost
            </p>
            <p className="mt-1 font-display text-xl font-semibold">
              {formatCurrency(project.estimated_cost)}
            </p>
          </div>
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
              Fiscal year
            </p>
            <p className="mt-1 font-display text-xl font-semibold">
              {project.fiscal_year ?? '—'}
            </p>
          </div>
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
              Department
            </p>
            <p className="mt-1 text-sm font-semibold">
              {project.department?.name ?? 'Not specified'}
            </p>
          </div>
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
              Documents
            </p>
            <p className="mt-1 font-display text-xl font-semibold">
              {formatNumber(project.documents_count)}
            </p>
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_350px]">
        <div className="space-y-6">
          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex items-center gap-2">
                <FileText className="size-4 text-primary" aria-hidden="true" />
                <CardTitle className="text-lg">Project overview</CardTitle>
              </div>
              <CardDescription>
                The officer-authored need and intended outcomes. This is not an
                official approval or a scheme eligibility finding.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-5 pt-6">
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                  Objective summary
                </p>
                <p className="mt-2 whitespace-pre-line text-sm leading-relaxed">
                  {project.objective_text || 'No objective summary was provided.'}
                </p>
              </div>

              <div>
                <div className="flex items-center justify-between gap-2">
                  <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                    Objectives
                  </p>
                  <Badge variant="outline">{project.objectives.length}</Badge>
                </div>
                {project.objectives.length === 0 ? (
                  <p className="mt-2 text-sm text-muted-foreground">
                    No structured objectives recorded.
                  </p>
                ) : (
                  <ol className="mt-3 space-y-2">
                    {[...project.objectives]
                      .sort((left, right) => left.sequence - right.sequence)
                      .map((objective) => (
                        <li
                          key={objective.id}
                          className="flex items-start gap-2 rounded-md border bg-background px-3 py-2 text-sm"
                        >
                          <CheckCircle2
                            className="mt-0.5 size-4 shrink-0 text-success"
                            aria-hidden="true"
                          />
                          {objective.statement}
                        </li>
                      ))}
                  </ol>
                )}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex items-center gap-2">
                <Landmark className="size-4 text-primary" aria-hidden="true" />
                <CardTitle className="text-lg">Activities</CardTitle>
              </div>
              <CardDescription>
                The works or services recorded for this project.
              </CardDescription>
            </CardHeader>
            <CardContent className="pt-6">
              {project.activities.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No activities recorded.
                </p>
              ) : (
                <Table aria-label="Project activities">
                  <TableHeader>
                    <TableRow>
                      <TableHead>Description</TableHead>
                      <TableHead className="hidden sm:table-cell">Code</TableHead>
                      <TableHead className="hidden md:table-cell">Quantity</TableHead>
                      <TableHead>Estimated cost</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {project.activities.map((activity) => (
                      <TableRow key={activity.id}>
                        <TableCell className="min-w-[220px] font-medium">
                          {activity.description}
                        </TableCell>
                        <TableCell className="hidden font-mono text-xs sm:table-cell">
                          {activity.activity_code ?? '—'}
                        </TableCell>
                        <TableCell className="hidden whitespace-nowrap md:table-cell">
                          {activity.quantity
                            ? `${activity.quantity} ${activity.unit ?? ''}`.trim()
                            : '—'}
                        </TableCell>
                        <TableCell className="whitespace-nowrap">
                          {formatCurrency(activity.estimated_cost)}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex items-center gap-2">
                <Wallet className="size-4 text-primary" aria-hidden="true" />
                <CardTitle className="text-lg">Budget components</CardTitle>
              </div>
              <CardDescription>
                Officer-entered estimates. A funding-source hint is not a
                confirmed sanction.
              </CardDescription>
            </CardHeader>
            <CardContent className="pt-6">
              {project.budgets.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No budget breakdown recorded.
                </p>
              ) : (
                <Table aria-label="Project budget components">
                  <TableHeader>
                    <TableRow>
                      <TableHead>Component</TableHead>
                      <TableHead className="hidden sm:table-cell">Funding hint</TableHead>
                      <TableHead className="hidden md:table-cell">Fiscal year</TableHead>
                      <TableHead className="text-right">Amount</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {project.budgets.map((budget) => (
                      <TableRow key={budget.id}>
                        <TableCell className="font-medium">{budget.component}</TableCell>
                        <TableCell className="hidden sm:table-cell">
                          {budget.funding_source_hint ?? '—'}
                        </TableCell>
                        <TableCell className="hidden md:table-cell">
                          {budget.fiscal_year ?? '—'}
                        </TableCell>
                        <TableCell className="whitespace-nowrap text-right">
                          {formatCurrency(budget.amount)}
                        </TableCell>
                      </TableRow>
                    ))}
                    <TableRow>
                      <TableCell className="font-semibold">Total</TableCell>
                      <TableCell className="hidden sm:table-cell" />
                      <TableCell className="hidden md:table-cell" />
                      <TableCell className="whitespace-nowrap text-right font-semibold">
                        {formatCurrency(budgetTotal)}
                      </TableCell>
                    </TableRow>
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <CardTitle className="text-lg">Documents</CardTitle>
                  <CardDescription>
                    Private DPR and supporting evidence, scoped to your role.
                  </CardDescription>
                </div>
                {canCompliance ? (
                  <Button asChild variant="outline" size="sm">
                    <Link to={`/compliance?project=${project.id}`}>
                      <ShieldCheck aria-hidden="true" />
                      Compliance
                    </Link>
                  </Button>
                ) : null}
              </div>
            </CardHeader>
            <CardContent className="pt-6">
              <DocumentsPanel
                projectId={project.id}
                projectStatus={project.status}
                canWrite={hasCapability('documents:write')}
              />
            </CardContent>
          </Card>
        </div>

        <aside className="space-y-6">
          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex items-center gap-2">
                <MapPin className="size-4 text-primary" aria-hidden="true" />
                <CardTitle className="text-lg">Location</CardTitle>
              </div>
            </CardHeader>
            <CardContent className="space-y-3 pt-5 text-sm">
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                  District
                </p>
                <p className="mt-1">{project.district.name}</p>
              </div>
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                  Block
                </p>
                <p className="mt-1">{project.block?.name ?? 'Not specified'}</p>
              </div>
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                  Panchayat / village
                </p>
                <p className="mt-1">{project.panchayat?.name ?? 'Not specified'}</p>
              </div>
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                  Site address
                </p>
                <p className="mt-1">
                  {project.location?.address ?? 'Not specified'}
                </p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex items-center gap-2">
                <CalendarDays className="size-4 text-primary" aria-hidden="true" />
                <CardTitle className="text-lg">Record</CardTitle>
              </div>
            </CardHeader>
            <CardContent className="space-y-3 pt-5 text-sm">
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                  Created by
                </p>
                <p className="mt-1">{project.created_by_name}</p>
              </div>
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                  Created
                </p>
                <p className="mt-1">{formatDateTime(project.created_at)}</p>
              </div>
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                  Last updated
                </p>
                <p className="mt-1">{formatDateTime(project.updated_at)}</p>
              </div>
            </CardContent>
          </Card>

          {transitions.length > 0 && hasCapability('projects:write') ? (
            <Card>
              <CardHeader className="border-b bg-muted/30">
                <CardTitle className="text-lg">Project status</CardTitle>
                <CardDescription>
                  Status changes are checked against the permitted transition map
                  and recorded in history.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 pt-5">
                <Field id="status-target" label="Move to">
                  <Select
                    id="status-target"
                    value={statusTarget}
                    onChange={(event) =>
                      setStatusTarget(event.target.value as ProjectStatus | '')
                    }
                  >
                    <option value="">Select a permitted status</option>
                    {transitions.map((target) => (
                      <option key={target} value={target}>
                        {PROJECT_STATUS_LABELS[target]}
                      </option>
                    ))}
                  </Select>
                </Field>
                <Button
                  type="button"
                  variant="outline"
                  className="w-full"
                  disabled={!statusTarget}
                  onClick={() =>
                    statusTarget && setPendingStatus(statusTarget)
                  }
                >
                  Review status change
                </Button>
                <p className="text-xs leading-relaxed text-muted-foreground">
                  A status change does not create a scheme recommendation or a
                  compliance result. Planning and compliance runs are started
                  separately from their workspaces.
                </p>
              </CardContent>
            </Card>
          ) : null}

          {canCompliance ? (
            <Card>
              <CardContent className="space-y-3 p-5">
                <p className="text-sm font-semibold">Compliance workspace</p>
                <p className="text-xs leading-relaxed text-muted-foreground">
                  Upload the DPR, extract and review facts, then run a
                  deterministic assessment against a verified scheme version.
                </p>
                <Button asChild variant="outline" className="w-full">
                  <Link to={`/compliance?project=${project.id}`}>
                    <ShieldCheck aria-hidden="true" />
                    Open DPR compliance
                  </Link>
                </Button>
              </CardContent>
            </Card>
          ) : null}

          {canDelete ? (
            <Card className="border-destructive/20">
              <CardHeader>
                <CardTitle className="text-lg text-destructive">
                  Delete project
                </CardTitle>
                <CardDescription>
                  Administrator only. Deletion removes the project record and its
                  audit event is retained where the schema allows.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <Button
                  type="button"
                  variant="destructive"
                  className="w-full"
                  onClick={() => setDeleteOpen(true)}
                >
                  <Trash2 aria-hidden="true" />
                  Delete project
                </Button>
              </CardContent>
            </Card>
          ) : null}
        </aside>
      </div>

      <Card>
        <CardHeader className="border-b bg-muted/30">
          <CardTitle className="text-lg">Status history</CardTitle>
          <CardDescription>
            Append-only transitions recorded by the backend.
          </CardDescription>
        </CardHeader>
        <CardContent className="pt-5">
          <ol className="space-y-3">
            {[...project.status_history]
              .sort((left, right) => right.changed_at.localeCompare(left.changed_at))
              .map((entry) => (
                <li
                  key={entry.id}
                  className="flex flex-col gap-1 rounded-lg border bg-background p-3 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="flex flex-wrap items-center gap-2 text-sm">
                    {entry.from_status ? (
                      <>
                        <Badge variant="outline">
                          {PROJECT_STATUS_LABELS[entry.from_status]}
                        </Badge>
                        <span aria-hidden="true">→</span>
                      </>
                    ) : null}
                    <Badge variant="secondary">
                      {PROJECT_STATUS_LABELS[entry.to_status]}
                    </Badge>
                    {entry.note ? (
                      <span className="text-xs text-muted-foreground">
                        {entry.note}
                      </span>
                    ) : null}
                  </div>
                  <span className="shrink-0 text-xs text-muted-foreground">
                    {formatDate(entry.changed_at)}
                  </span>
                </li>
              ))}
          </ol>
        </CardContent>
      </Card>

      <ConfirmDialog
        open={Boolean(pendingStatus)}
        title="Apply this status change?"
        description={
          pendingStatus ? (
            <>
              The project will move from{' '}
              <strong className="font-semibold text-foreground">
                {PROJECT_STATUS_LABELS[project.status]}
              </strong>{' '}
              to{' '}
              <strong className="font-semibold text-foreground">
                {PROJECT_STATUS_LABELS[pendingStatus]}
              </strong>
              . This transition is written to the project status history.
            </>
          ) : null
        }
        confirmLabel="Apply status"
        busy={statusBusy}
        onConfirm={applyStatus}
        onCancel={() => setPendingStatus(null)}
      />

      <ConfirmDialog
        open={deleteOpen}
        title="Delete this project permanently?"
        description={
          <>
            {project.code} · {project.title} will be removed. This action cannot
            be undone from the interface and is restricted to administrators.
          </>
        }
        confirmLabel="Delete project"
        destructive
        busy={deleteBusy}
        onConfirm={handleDelete}
        onCancel={() => setDeleteOpen(false)}
      />
    </div>
  )
}
