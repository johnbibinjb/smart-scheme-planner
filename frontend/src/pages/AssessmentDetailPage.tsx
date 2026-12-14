import {
  ArrowLeft,
  BookMarked,
  ClipboardList,
  Download,
  FileCheck2,
  FileText,
  Info,
  Link2,
  Loader2,
  Send,
  ShieldAlert,
} from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router-dom'

import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
import { PageHeader } from '@/components/common/PageHeader'
import {
  CheckStatusBadge,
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
import { Field, Textarea } from '@/components/ui/form'
import { useAuth } from '@/contexts/AuthContext'
import { useToast } from '@/contexts/ToastContext'
import { useAsyncData } from '@/hooks/useAsyncData'
import {
  formatDateTime,
  formatNumber,
  MISSING_ITEM_LABELS,
  RULE_CATEGORY_LABELS,
} from '@/lib/format'
import { toApiError } from '@/services/api/client'
import {
  generateAssessmentReport,
  getAssessment,
  reviewAssessment,
} from '@/services/api/compliance'
import { listProjectDocuments } from '@/services/api/documents'
import { getProject } from '@/services/api/projects'
import type {
  Assessment,
  AssessmentReport,
  CheckResult,
  CheckStatus,
} from '@/types/compliance'
import type { ProjectDocument } from '@/types/documents'
import type { Project } from '@/types/projects'

interface AssessmentData {
  assessment: Assessment
  project: Project | null
  documents: ProjectDocument[]
}

const STATUS_FILTERS: Array<CheckStatus | 'ALL'> = ['ALL', 'PASS', 'FAIL', 'PENDING']

function statusCounts(results: CheckResult[]): Record<CheckStatus, number> {
  return results.reduce(
    (counts, result) => {
      counts[result.status] += 1
      return counts
    },
    { PASS: 0, FAIL: 0, PENDING: 0 } as Record<CheckStatus, number>,
  )
}

function ResultCard({
  result,
  documentName,
}: {
  result: CheckResult
  documentName: string | null
}) {
  return (
    <li className="rounded-lg border bg-card p-4">
      <div className="flex flex-wrap items-center gap-2">
        <CheckStatusBadge status={result.status} />
        <Badge variant="outline">{RULE_CATEGORY_LABELS[result.category]}</Badge>
        <Badge variant="secondary">{result.severity}</Badge>
        <span className="font-mono text-[11px] text-muted-foreground">
          {result.rule_code}
        </span>
      </div>

      <p className="mt-2 text-sm font-semibold">{result.title}</p>
      <p className="mt-1 text-sm leading-relaxed text-muted-foreground">
        {result.reason}
      </p>

      <dl className="mt-3 grid gap-2 border-t pt-3 text-xs sm:grid-cols-2">
        <div>
          <dt className="font-semibold uppercase tracking-[0.1em] text-muted-foreground">
            Guideline reference
          </dt>
          <dd className="mt-1">
            {result.clause_no ?? result.clause_id ?? 'No clause reference recorded'}
          </dd>
        </div>
        <div>
          <dt className="font-semibold uppercase tracking-[0.1em] text-muted-foreground">
            Evidence
          </dt>
          <dd className="mt-1">
            {documentName
              ? `${documentName}${
                  result.evidence_page_no
                    ? ` · page ${result.evidence_page_no}`
                    : ''
                }`
              : result.evidence_document_id
                ? `Document ${result.evidence_document_id.slice(0, 8)}${
                    result.evidence_page_no
                      ? ` · page ${result.evidence_page_no}`
                      : ''
                  }`
                : 'No evidence record linked'}
          </dd>
        </div>
      </dl>

      {result.explanation ? (
        <div className="mt-3 rounded-md border border-info/20 bg-info/5 px-3 py-2">
          <p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-info">
            Stored explanation · does not change the result
          </p>
          <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
            {result.explanation}
          </p>
        </div>
      ) : null}

      {Object.keys(result.inputs_used ?? {}).length > 0 ? (
        <details className="mt-3 text-xs">
          <summary className="cursor-pointer font-semibold text-muted-foreground">
            Inputs used by the evaluator
          </summary>
          <pre className="mt-2 overflow-x-auto rounded-md bg-muted/50 p-3 text-[11px] leading-relaxed">
            {JSON.stringify(result.inputs_used, null, 2)}
          </pre>
        </details>
      ) : null}
    </li>
  )
}

export function AssessmentDetailPage() {
  const { assessmentId } = useParams<{ assessmentId: string }>()
  const [filter, setFilter] = useState<CheckStatus | 'ALL'>('ALL')
  const { hasCapability } = useAuth()
  const { notify } = useToast()
  const [reviewNote, setReviewNote] = useState('')
  const [disagrees, setDisagrees] = useState(false)
  const [reviewing, setReviewing] = useState(false)
  const [reviewError, setReviewError] = useState<string | null>(null)
  const [report, setReport] = useState<AssessmentReport | null>(null)
  const [reportBusy, setReportBusy] = useState(false)
  const [reportError, setReportError] = useState<string | null>(null)

  const canRun = hasCapability('compliance:run')

  const { status, data, error, reload } = useAsyncData<AssessmentData>(
    async (signal) => {
      if (!assessmentId) throw new Error('No assessment identifier was provided.')
      const assessment = await getAssessment(assessmentId, signal)
      let project: Project | null = null
      let documents: ProjectDocument[] = []
      try {
        const context = await Promise.all([
          getProject(assessment.project_id, signal),
          listProjectDocuments(assessment.project_id, signal),
        ])
        project = context[0]
        documents = context[1]
      } catch {
        // The stored assessment is still readable if contextual records fail.
      }
      return { assessment, project, documents }
    },
    [assessmentId],
  )

  const handleReview = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!assessmentId) return
    setReviewError(null)
    if (reviewNote.trim().length < 3) {
      setReviewError('Enter a review note of at least 3 characters.')
      return
    }
    setReviewing(true)
    try {
      await reviewAssessment(assessmentId, {
        note: reviewNote.trim(),
        disagrees_with_result: disagrees,
      })
      notify({
        title: 'Officer review recorded',
        description:
          'The note is stored alongside the deterministic results. It does not rewrite a PASS, FAIL or PENDING status.',
        variant: 'success',
      })
      setReviewNote('')
      setDisagrees(false)
      reload()
    } catch (reviewRequestError) {
      setReviewError(toApiError(reviewRequestError).message)
    } finally {
      setReviewing(false)
    }
  }

  const handleReport = async () => {
    if (!assessmentId) return
    setReportBusy(true)
    setReportError(null)
    try {
      const generated = await generateAssessmentReport(assessmentId)
      setReport(generated)
      notify({
        title: 'Draft report generated',
        description:
          'The report is an immutable snapshot of stored results. It is not an approval.',
        variant: 'success',
      })
    } catch (reportRequestError) {
      setReportError(toApiError(reportRequestError).message)
    } finally {
      setReportBusy(false)
    }
  }

  const downloadReport = () => {
    if (!report) return
    const blob = new Blob([JSON.stringify(report.content_snapshot, null, 2)], {
      type: 'application/json',
    })
    const url = URL.createObjectURL(blob)
    try {
      const link = document.createElement('a')
      link.href = url
      link.download = `schemewise-assessment-${report.assessment_run_id ?? report.id}.json`
      document.body.appendChild(link)
      link.click()
      link.remove()
    } finally {
      URL.revokeObjectURL(url)
    }
  }

  if (status === 'loading' && !data) {
    return (
      <div className="mx-auto max-w-6xl">
        <LoadingState label="Loading assessment" rows={5} />
      </div>
    )
  }

  if (status === 'error' || !data) {
    return (
      <div className="mx-auto max-w-5xl space-y-4">
        <PageHeader
          eyebrow="Compliance"
          title="Assessment could not be opened"
          actions={
            <Button asChild variant="outline">
              <Link to="/compliance">
                <ArrowLeft aria-hidden="true" />
                Compliance workspace
              </Link>
            </Button>
          }
        />
        <ErrorState
          message={
            error?.message ??
            'The assessment does not exist or is outside your authorized scope.'
          }
          onRetry={reload}
        />
      </div>
    )
  }

  const { assessment, project, documents } = data
  const documentNames = new Map(
    documents.map((document) => [document.id, document.original_filename]),
  )
  const counts = statusCounts(assessment.results)
  const visibleResults =
    filter === 'ALL'
      ? assessment.results
      : assessment.results.filter((result) => result.status === filter)

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <PageHeader
        eyebrow="Stored compliance assessment"
        title={
          project
            ? `Assessment · ${project.code}`
            : 'Assessment detail'
        }
        description={
          <span className="flex flex-wrap items-center gap-2">
            <RunStatusBadge status={assessment.status} />
            <EvidenceBadge sufficiency={assessment.evidence_sufficiency} />
            <span>{formatDateTime(assessment.created_at)}</span>
          </span>
        }
        actions={
          <>
            <Button asChild variant="outline">
              <Link to="/compliance">
                <ArrowLeft aria-hidden="true" />
                Compliance
              </Link>
            </Button>
            {project ? (
              <Button asChild variant="outline">
                <Link to={`/projects/${project.id}`}>
                  <FileText aria-hidden="true" />
                  Project
                </Link>
              </Button>
            ) : null}
          </>
        }
      />

      <Alert variant="info" title="Stored deterministic results">
        This page renders the assessment record returned by the API. It does not
        re-run rules or infer a summary verdict. Individual PASS, FAIL and PENDING
        results remain traceable to their rule, guideline reference and evidence.
        Officer notes never rewrite a stored result.
      </Alert>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardContent className="p-5">
            <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
              Checks stored
            </p>
            <p className="mt-2 font-display text-3xl font-semibold">
              {formatNumber(assessment.results.length)}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-5">
            <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-success">
              Pass
            </p>
            <p className="mt-2 font-display text-3xl font-semibold">
              {formatNumber(counts.PASS)}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-5">
            <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-destructive">
              Fail
            </p>
            <p className="mt-2 font-display text-3xl font-semibold">
              {formatNumber(counts.FAIL)}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-5">
            <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-warning">
              Pending
            </p>
            <p className="mt-2 font-display text-3xl font-semibold">
              {formatNumber(counts.PENDING)}
            </p>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_330px]">
        <div className="space-y-6">
          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
                <div>
                  <div className="flex items-center gap-2">
                    <ClipboardList className="size-4 text-primary" aria-hidden="true" />
                    <CardTitle className="text-lg">Rule results</CardTitle>
                  </div>
                  <CardDescription>
                    Filter by result status. The counts are descriptive only; no
                    overall compliance verdict is derived.
                  </CardDescription>
                </div>
                <div
                  role="group"
                  aria-label="Filter rule results by status"
                  className="flex flex-wrap gap-1"
                >
                  {STATUS_FILTERS.map((value) => (
                    <Button
                      key={value}
                      type="button"
                      size="sm"
                      variant={filter === value ? 'default' : 'outline'}
                      aria-pressed={filter === value}
                      onClick={() => setFilter(value)}
                    >
                      {value === 'ALL' ? 'All' : value}
                      <span className="text-[11px] opacity-80">
                        {value === 'ALL'
                          ? assessment.results.length
                          : counts[value]}
                      </span>
                    </Button>
                  ))}
                </div>
              </div>
            </CardHeader>
            <CardContent className="pt-5">
              {visibleResults.length === 0 ? (
                <p className="rounded-lg border border-dashed bg-muted/20 p-6 text-center text-sm text-muted-foreground">
                  No checks match this filter.
                </p>
              ) : (
                <ul className="space-y-3">
                  {visibleResults.map((result) => (
                    <ResultCard
                      key={result.id}
                      result={result}
                      documentName={
                        result.evidence_document_id
                          ? documentNames.get(result.evidence_document_id) ?? null
                          : null
                      }
                    />
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex items-center gap-2">
                <ShieldAlert className="size-4 text-warning" aria-hidden="true" />
                <CardTitle className="text-lg">Missing documents &amp; actions</CardTitle>
              </div>
              <CardDescription>
                Items the stored assessment flagged as missing or unresolved.
              </CardDescription>
            </CardHeader>
            <CardContent className="pt-5">
              {assessment.missing_items.length === 0 ? (
                <p className="rounded-lg border border-dashed bg-muted/20 p-6 text-center text-sm text-muted-foreground">
                  No missing items were recorded. That does not by itself mean the
                  project is compliant.
                </p>
              ) : (
                <ul className="space-y-2">
                  {[...assessment.missing_items]
                    .sort((left, right) => left.priority - right.priority)
                    .map((item) => (
                      <li
                        key={item.id}
                        className="rounded-lg border border-warning/20 bg-warning/5 p-3"
                      >
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge variant="warning">
                            {MISSING_ITEM_LABELS[item.item_type]}
                          </Badge>
                          <span className="text-[11px] font-semibold text-muted-foreground">
                            Priority {item.priority}
                          </span>
                          {item.required_document_code ? (
                            <span className="font-mono text-[11px] text-muted-foreground">
                              {item.required_document_code}
                            </span>
                          ) : null}
                        </div>
                        <p className="mt-1.5 text-sm font-medium">
                          {item.description}
                        </p>
                        {item.corrective_action ? (
                          <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
                            Corrective action: {item.corrective_action}
                          </p>
                        ) : (
                          <p className="mt-1 text-xs text-muted-foreground">
                            No corrective action was recorded.
                          </p>
                        )}
                      </li>
                    ))}
                </ul>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex items-center gap-2">
                <BookMarked className="size-4 text-primary" aria-hidden="true" />
                <CardTitle className="text-lg">Officer review notes</CardTitle>
              </div>
              <CardDescription>
                Recorded reviews attached to this assessment.
              </CardDescription>
            </CardHeader>
            <CardContent className="pt-5">
              {canRun ? (
                <form
                  onSubmit={handleReview}
                  className="mb-4 space-y-3 rounded-lg border bg-muted/20 p-4"
                  aria-label="Record officer review"
                >
                  <Field
                    id="review-note"
                    label="Review note"
                    required
                    hint="Record observations, corrections needed or grounds for disagreement."
                  >
                    <Textarea
                      id="review-note"
                      value={reviewNote}
                      onChange={(event) => setReviewNote(event.target.value)}
                      maxLength={4000}
                      disabled={reviewing}
                    />
                  </Field>
                  <label className="flex items-start gap-2 text-xs leading-relaxed">
                    <input
                      type="checkbox"
                      className="mt-0.5 size-4"
                      checked={disagrees}
                      onChange={(event) => setDisagrees(event.target.checked)}
                      disabled={reviewing}
                    />
                    <span>
                      I disagree with at least one deterministic result. The
                      disagreement is recorded; it does not change the stored
                      status.
                    </span>
                  </label>
                  {reviewError ? (
                    <p role="alert" className="text-xs font-medium text-destructive">
                      {reviewError}
                    </p>
                  ) : null}
                  <Button type="submit" size="sm" disabled={reviewing}>
                    {reviewing ? (
                      <Loader2 className="animate-spin" aria-hidden="true" />
                    ) : (
                      <Send aria-hidden="true" />
                    )}
                    Record review
                  </Button>
                </form>
              ) : (
                <p className="mb-4 rounded-md border bg-muted/20 p-3 text-xs text-muted-foreground">
                  Your role can read this assessment but cannot record an officer
                  review.
                </p>
              )}

              {assessment.reviews.length === 0 ? (
                <p className="rounded-lg border border-dashed bg-muted/20 p-6 text-center text-sm text-muted-foreground">
                  No officer review has been recorded for this assessment.
                </p>
              ) : (
                <ul className="space-y-2">
                  {assessment.reviews.map((review) => (
                    <li key={review.id} className="rounded-lg border p-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="text-sm font-semibold">
                          {review.reviewer_name ?? 'Officer review'}
                        </p>
                        <div className="flex items-center gap-2">
                          {review.disagrees_with_result ? (
                            <Badge variant="warning">Disagrees</Badge>
                          ) : (
                            <Badge variant="outline">Noted</Badge>
                          )}
                          <span className="text-[11px] text-muted-foreground">
                            {formatDateTime(review.created_at)}
                          </span>
                        </div>
                      </div>
                      <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                        {review.note}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>
        </div>

        <aside className="space-y-4">
          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex items-center gap-2">
                <Info className="size-4 text-primary" aria-hidden="true" />
                <CardTitle className="text-lg">Run record</CardTitle>
              </div>
            </CardHeader>
            <CardContent className="space-y-3 pt-5 text-sm">
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                  Project
                </p>
                <p className="mt-1">
                  {project ? `${project.code} · ${project.title}` : assessment.project_id}
                </p>
              </div>
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                  Scheme version
                </p>
                <p className="mt-1">
                  {assessment.scheme_code} · {assessment.scheme_name} (v
                  {assessment.scheme_version_no})
                </p>
                <p className="mt-1 break-all font-mono text-[10px] text-muted-foreground">
                  {assessment.scheme_version_id}
                </p>
              </div>
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                  Guideline document
                </p>
                <p className="mt-1 break-all font-mono text-[11px]">
                  {assessment.guideline_document_id}
                </p>
              </div>
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                  Rule set
                </p>
                <p className="mt-1 break-all font-mono text-[11px]">
                  {assessment.rule_set_id}
                </p>
              </div>
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                  Started / completed
                </p>
                <p className="mt-1 text-xs">
                  {formatDateTime(assessment.started_at)} /{' '}
                  {formatDateTime(assessment.completed_at)}
                </p>
              </div>
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                  Model / prompt
                </p>
                <p className="mt-1 text-xs">
                  {assessment.model_provider
                    ? `${assessment.model_provider} / ${assessment.model_name ?? 'unknown model'}`
                    : 'No model was recorded'}
                  {assessment.prompt_version
                    ? ` · prompt ${assessment.prompt_version}`
                    : ''}
                </p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex items-center gap-2">
                <Link2 className="size-4 text-primary" aria-hidden="true" />
                <CardTitle className="text-lg">Evidence register</CardTitle>
              </div>
              <CardDescription>
                Documents referenced by the stored results.
              </CardDescription>
            </CardHeader>
            <CardContent className="pt-5">
              {documents.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No project documents are accessible for this assessment.
                </p>
              ) : (
                <ul className="space-y-2">
                  {documents.map((document) => (
                    <li
                      key={document.id}
                      className="rounded-md border bg-background px-3 py-2 text-xs"
                    >
                      <p className="truncate font-medium">
                        {document.original_filename}
                      </p>
                      <p className="mt-0.5 text-muted-foreground">
                        {document.document_type}
                        {document.page_count
                          ? ` · ${document.page_count} pages`
                          : ''}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex items-center gap-2">
                <FileCheck2 className="size-4 text-primary" aria-hidden="true" />
                <CardTitle className="text-lg">Compliance report</CardTitle>
              </div>
              <CardDescription>
                An immutable draft snapshot of stored results, missing items and
                reviews. It grants no approval.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 pt-5">
              {!canRun ? (
                <p className="text-xs text-muted-foreground">
                  Report generation requires the compliance run capability.
                </p>
              ) : (
                <Button
                  type="button"
                  variant="outline"
                  className="w-full"
                  onClick={handleReport}
                  disabled={reportBusy}
                >
                  {reportBusy ? (
                    <>
                      <Loader2 className="animate-spin" aria-hidden="true" />
                      Generating…
                    </>
                  ) : (
                    <>
                      <FileCheck2 aria-hidden="true" />
                      Generate draft report
                    </>
                  )}
                </Button>
              )}

              {reportError ? (
                <Alert variant="error" title="Report could not be generated">
                  {reportError}
                </Alert>
              ) : null}

              {report ? (
                <div className="space-y-2 rounded-md border bg-muted/20 p-3 text-xs">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="outline">{report.status}</Badge>
                    <Badge variant="secondary">{report.report_type}</Badge>
                  </div>
                  <p className="text-muted-foreground">
                    Generated {formatDateTime(report.generated_at)}
                  </p>
                  {report.checksum_sha256 ? (
                    <p className="break-all font-mono text-[10px] text-muted-foreground">
                      SHA-256 {report.checksum_sha256}
                    </p>
                  ) : null}
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={downloadReport}
                  >
                    <Download aria-hidden="true" />
                    Download JSON snapshot
                  </Button>
                </div>
              ) : null}

              <p className="text-[11px] leading-relaxed text-muted-foreground">
                The report is not a pass certificate or sanction letter. Decisions
                remain with the authorised officer.
              </p>
            </CardContent>
          </Card>
        </aside>
      </div>

      {assessment.results.length === 0 ? (
        <EmptyState
          icon={ClipboardList}
          title="No rule results are stored"
          description="This run has no individual checks recorded. An empty result set is not evidence that the project passes. Ask an administrator to verify the rule set and run record."
        />
      ) : null}
    </div>
  )
}
