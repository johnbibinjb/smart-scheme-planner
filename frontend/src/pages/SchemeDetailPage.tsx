import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Check,
  CircleSlash,
  ClipboardCheck,
  FileText,
  GitCompareArrows,
  Landmark,
  Layers3,
  ListChecks,
  Plus,
  ScrollText,
  ShieldAlert,
  Wallet,
} from 'lucide-react'
import { Link, useParams, useSearchParams } from 'react-router-dom'

import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
import { PageHeader } from '@/components/common/PageHeader'
import {
  SchemeLevelBadge,
  VerificationBadge,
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
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { useComparison } from '@/contexts/ComparisonContext'
import { useToast } from '@/contexts/ToastContext'
import { useAsyncData } from '@/hooks/useAsyncData'
import { formatDate, formatPercent } from '@/lib/format'
import { getScheme } from '@/services/api/schemes'

function ClauseRef({ clauseId }: { clauseId: string | null }) {
  if (!clauseId) {
    return <span className="text-xs text-muted-foreground">No clause reference</span>
  }
  return (
    <span
      className="font-mono text-[11px] text-muted-foreground"
      title={`Guideline clause record ${clauseId}`}
    >
      Clause {clauseId.slice(0, 8)}
    </span>
  )
}

export function SchemeDetailPage() {
  const { schemeId } = useParams<{ schemeId: string }>()
  const [searchParams] = useSearchParams()
  const projectId = searchParams.get('project')
  const { toggle, isSelected, maxSchemes } = useComparison()
  const { notify } = useToast()

  const { status, data: scheme, error, reload } = useAsyncData(
    (signal) => {
      if (!schemeId) throw new Error('No scheme identifier was provided.')
      return getScheme(schemeId, signal)
    },
    [schemeId],
  )

  const projectQuery = projectId ? `?project=${encodeURIComponent(projectId)}` : ''

  if (status === 'loading' && !scheme) {
    return (
      <div className="mx-auto max-w-7xl">
        <LoadingState label="Loading verified scheme" rows={5} />
      </div>
    )
  }

  if (status === 'error' || !scheme) {
    return (
      <div className="mx-auto max-w-5xl space-y-4">
        <PageHeader
          eyebrow="Scheme catalogue"
          title="Scheme could not be opened"
          actions={
            <Button asChild variant="outline">
              <Link to={`/schemes${projectQuery}`}>
                <ArrowLeft aria-hidden="true" />
                Back to discovery
              </Link>
            </Button>
          }
        />
        <ErrorState
          message={
            error?.message ??
            'The scheme does not exist, is not verified, or has no effective version.'
          }
          onRetry={reload}
        />
      </div>
    )
  }

  const inComparison = isSelected(scheme.id)

  const handleToggle = () => {
    const result = toggle({
      id: scheme.id,
      versionId: scheme.version.id,
      code: scheme.code,
      name: scheme.name,
      schemeLevel: scheme.scheme_level,
    })
    if (result === 'limit') {
      notify({
        title: `Comparison is limited to ${maxSchemes} schemes`,
        description: 'Remove a scheme before adding another.',
        variant: 'info',
      })
    } else if (result === 'removed') {
      notify({
        title: `${scheme.code} removed from comparison`,
        variant: 'info',
      })
    } else {
      notify({
        title: `${scheme.code} added to comparison`,
        variant: 'success',
      })
    }
  }

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <PageHeader
        eyebrow="Verified scheme catalogue"
        title={scheme.name}
        description={
          <span className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-xs">{scheme.code}</span>
            <SchemeLevelBadge level={scheme.scheme_level} />
            <VerificationBadge status={scheme.version.verification_status} />
            <span>Version {scheme.version.version_no}</span>
          </span>
        }
        actions={
          <>
            <Button asChild variant="outline">
              <Link to={`/schemes${projectQuery}`}>
                <ArrowLeft aria-hidden="true" />
                Discovery
              </Link>
            </Button>
            <Button
              type="button"
              variant={inComparison ? 'secondary' : 'default'}
              onClick={handleToggle}
            >
              {inComparison ? (
                <>
                  <Check aria-hidden="true" />
                  Selected for comparison
                </>
              ) : (
                <>
                  <Plus aria-hidden="true" />
                  Add to comparison
                </>
              )}
            </Button>
            {inComparison ? (
              <Button asChild variant="outline">
                <Link to={`/comparison${projectQuery}`}>
                  <GitCompareArrows aria-hidden="true" />
                  Compare
                </Link>
              </Button>
            ) : null}
          </>
        }
      />

      {scheme.version.is_synthetic ? (
        <Alert variant="warning" title="This is a synthetic development scheme">
          The version is labelled synthetic by its source record. It exercises
          the application but is not official government guidance and must not
          inform a real administrative decision.
        </Alert>
      ) : null}

      {!scheme.version.source ? (
        <Alert variant="error" title="No source record is attached">
          This version cannot be treated as verified evidence. A source record
          with an official reference is required before the scheme is used in a
          real recommendation or compliance assessment.
        </Alert>
      ) : null}

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_340px]">
        <div className="space-y-6">
          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex items-center gap-2">
                <Layers3 className="size-4 text-primary" aria-hidden="true" />
                <CardTitle className="text-lg">Scheme overview</CardTitle>
              </div>
              <CardDescription>
                Catalogue facts for the current verified version. This is not an
                eligibility result or an approval.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-5 pt-6">
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                  Theme
                </p>
                <p className="mt-1 text-sm">
                  {scheme.theme ?? 'No theme recorded for this version.'}
                </p>
              </div>

              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                  Categories
                </p>
                {scheme.categories.length === 0 ? (
                  <p className="mt-1 text-sm text-muted-foreground">
                    No categories recorded.
                  </p>
                ) : (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {scheme.categories.map((category) => (
                      <Badge key={category.id} variant="outline">
                        {category.name}
                      </Badge>
                    ))}
                  </div>
                )}
              </div>

              <div className="grid gap-4 sm:grid-cols-3">
                <div className="rounded-lg border bg-background p-3">
                  <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                    Effective from
                  </p>
                  <p className="mt-1 text-sm font-semibold">
                    {formatDate(scheme.version.effective_from)}
                  </p>
                </div>
                <div className="rounded-lg border bg-background p-3">
                  <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                    Effective to
                  </p>
                  <p className="mt-1 text-sm font-semibold">
                    {formatDate(scheme.version.effective_to)}
                  </p>
                </div>
                <div className="rounded-lg border bg-background p-3">
                  <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                    Catalogue status
                  </p>
                  <p className="mt-1 text-sm font-semibold">
                    {scheme.is_active ? 'Active scheme' : 'Inactive scheme'}
                  </p>
                </div>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex items-center gap-2">
                <ListChecks className="size-4 text-primary" aria-hidden="true" />
                <CardTitle className="text-lg">Eligibility criteria</CardTitle>
              </div>
              <CardDescription>
                Conditions recorded against this guideline version. The
                deterministic rule engine evaluates them against project
                evidence; this page only displays them.
              </CardDescription>
            </CardHeader>
            <CardContent className="pt-6">
              {scheme.eligibility_criteria.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No eligibility criteria are recorded for this version. That is
                  not evidence that a project is eligible.
                </p>
              ) : (
                <ul className="space-y-3">
                  {scheme.eligibility_criteria.map((criterion) => (
                    <li
                      key={criterion.id}
                      className="rounded-lg border bg-background p-4"
                    >
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant="outline">{criterion.criterion_code}</Badge>
                        <Badge
                          variant={criterion.is_mandatory ? 'warning' : 'secondary'}
                        >
                          {criterion.is_mandatory ? 'Mandatory' : 'Advisory'}
                        </Badge>
                        <span className="text-xs text-muted-foreground">
                          Applies to {criterion.applies_to}
                        </span>
                      </div>
                      <p className="mt-2 text-sm font-semibold">{criterion.title}</p>
                      <p className="mt-1 text-sm leading-relaxed text-muted-foreground">
                        {criterion.description}
                      </p>
                      <div className="mt-3 flex flex-wrap items-center gap-3 border-t pt-2">
                        <ClauseRef clauseId={criterion.clause_id} />
                        {criterion.rule_id ? (
                          <span
                            className="font-mono text-[11px] text-muted-foreground"
                            title={`Rule record ${criterion.rule_id}`}
                          >
                            Rule {criterion.rule_id.slice(0, 8)}
                          </span>
                        ) : (
                          <span className="text-xs text-warning">
                            No deterministic rule linked
                          </span>
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex items-center gap-2">
                <ClipboardCheck className="size-4 text-primary" aria-hidden="true" />
                <CardTitle className="text-lg">Permitted activities</CardTitle>
              </div>
              <CardDescription>
                Activities the guideline explicitly permits. A project activity
                not listed here is not automatically prohibited — absence of
                evidence must be resolved by an officer.
              </CardDescription>
            </CardHeader>
            <CardContent className="pt-6">
              {scheme.permitted_activities.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No permitted activities have been recorded.
                </p>
              ) : (
                <ul className="space-y-2">
                  {scheme.permitted_activities.map((activity) => (
                    <li
                      key={activity.id}
                      className="flex flex-col gap-1 rounded-md border bg-background px-3 py-2 sm:flex-row sm:items-center sm:justify-between"
                    >
                      <div className="min-w-0">
                        <p className="text-sm">{activity.description}</p>
                        <div className="mt-1 flex flex-wrap items-center gap-2">
                          <span className="font-mono text-[11px] text-muted-foreground">
                            {activity.activity_code}
                          </span>
                          <ClauseRef clauseId={activity.clause_id} />
                        </div>
                      </div>
                      <Badge variant="outline" className="shrink-0">
                        Max share {formatPercent(activity.max_funding_share_pct)}
                      </Badge>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex items-center gap-2">
                <ShieldAlert className="size-4 text-warning" aria-hidden="true" />
                <CardTitle className="text-lg">Restrictions</CardTitle>
              </div>
              <CardDescription>
                Explicit exclusions and double-funding guards recorded in the
                guideline.
              </CardDescription>
            </CardHeader>
            <CardContent className="pt-6">
              {scheme.restrictions.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No restrictions have been recorded for this version. Do not
                  infer that no restriction exists in the official guideline.
                </p>
              ) : (
                <ul className="space-y-2">
                  {scheme.restrictions.map((restriction) => (
                    <li
                      key={restriction.id}
                      className="rounded-md border border-warning/20 bg-warning/5 px-3 py-2"
                    >
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant="warning">{restriction.severity}</Badge>
                        <span className="font-mono text-[11px] text-muted-foreground">
                          {restriction.restriction_code}
                        </span>
                        <ClauseRef clauseId={restriction.clause_id} />
                      </div>
                      <p className="mt-1.5 text-sm leading-relaxed">
                        {restriction.description}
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
                <Wallet className="size-4 text-primary" aria-hidden="true" />
                <CardTitle className="text-lg">Funding conditions</CardTitle>
              </div>
              <CardDescription>
                Recorded funding patterns. They are conditions to verify, not a
                confirmed sanction or an assurance of funds.
              </CardDescription>
            </CardHeader>
            <CardContent className="pt-6">
              {scheme.funding_conditions.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No funding conditions have been recorded.
                </p>
              ) : (
                <Table aria-label="Funding conditions">
                  <TableHeader>
                    <TableRow>
                      <TableHead>Component</TableHead>
                      <TableHead>Pattern</TableHead>
                      <TableHead className="hidden sm:table-cell">Central</TableHead>
                      <TableHead className="hidden sm:table-cell">State</TableHead>
                      <TableHead className="hidden md:table-cell">Beneficiary</TableHead>
                      <TableHead>Maximum</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {scheme.funding_conditions.map((condition) => (
                      <TableRow key={condition.id}>
                        <TableCell>
                          <p className="font-medium">{condition.component}</p>
                          <div className="mt-1 flex flex-wrap items-center gap-2">
                            <span className="text-xs text-muted-foreground">
                              {condition.unit_basis ?? 'No unit basis'}
                            </span>
                            <ClauseRef clauseId={condition.clause_id} />
                          </div>
                        </TableCell>
                        <TableCell>{condition.funding_pattern}</TableCell>
                        <TableCell className="hidden sm:table-cell">
                          {formatPercent(condition.central_share_pct)}
                        </TableCell>
                        <TableCell className="hidden sm:table-cell">
                          {formatPercent(condition.state_share_pct)}
                        </TableCell>
                        <TableCell className="hidden md:table-cell">
                          {formatPercent(condition.beneficiary_share_pct)}
                        </TableCell>
                        <TableCell className="whitespace-nowrap">
                          {condition.max_amount ?? '—'}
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
                <FileText className="size-4 text-primary" aria-hidden="true" />
                <CardTitle className="text-lg">Required documents</CardTitle>
              </div>
              <CardDescription>
                Documents the guideline requires, with the stage at which they
                apply. Uploading a document does not make a check pass.
              </CardDescription>
            </CardHeader>
            <CardContent className="pt-6">
              {scheme.required_documents.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No required documents have been recorded.
                </p>
              ) : (
                <Table aria-label="Required documents">
                  <TableHeader>
                    <TableRow>
                      <TableHead>Document</TableHead>
                      <TableHead>Stage</TableHead>
                      <TableHead className="hidden sm:table-cell">Formats</TableHead>
                      <TableHead>Requirement</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {scheme.required_documents.map((document) => (
                      <TableRow key={document.id}>
                        <TableCell>
                          <p className="font-medium">{document.name}</p>
                          <div className="mt-1 flex flex-wrap items-center gap-2">
                            <span className="font-mono text-[11px] text-muted-foreground">
                              {document.document_code}
                            </span>
                            <ClauseRef clauseId={document.clause_id} />
                          </div>
                        </TableCell>
                        <TableCell>{document.stage}</TableCell>
                        <TableCell className="hidden sm:table-cell">
                          {document.accepted_formats.length > 0
                            ? document.accepted_formats.join(', ')
                            : 'Not recorded'}
                        </TableCell>
                        <TableCell>
                          <Badge
                            variant={document.is_mandatory ? 'warning' : 'secondary'}
                          >
                            {document.is_mandatory ? 'Mandatory' : 'Optional'}
                          </Badge>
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
                <ScrollText className="size-4 text-primary" aria-hidden="true" />
                <CardTitle className="text-lg">Approval timeline</CardTitle>
              </div>
              <CardDescription>
                Recorded stages and authorities. Typical days are indicative and
                not a service guarantee.
              </CardDescription>
            </CardHeader>
            <CardContent className="pt-6">
              {scheme.timeline_stages.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No timeline stages have been recorded.
                </p>
              ) : (
                <ol className="space-y-3">
                  {[...scheme.timeline_stages]
                    .sort((left, right) => left.sequence - right.sequence)
                    .map((stage) => (
                      <li key={stage.id} className="flex gap-3">
                        <span className="flex size-7 shrink-0 items-center justify-center rounded-full border bg-background text-xs font-semibold">
                          {stage.sequence}
                        </span>
                        <div className="min-w-0 flex-1 rounded-lg border bg-background p-3">
                          <div className="flex flex-wrap items-center gap-2">
                            <p className="text-sm font-semibold">{stage.title}</p>
                            <Badge variant="outline">{stage.stage}</Badge>
                            {stage.typical_days !== null ? (
                              <span className="text-xs text-muted-foreground">
                                ~{stage.typical_days} days
                              </span>
                            ) : null}
                          </div>
                          <p className="mt-1 text-xs text-muted-foreground">
                            {stage.authority
                              ? `${stage.authority.name} · ${stage.authority.authority_role}`
                              : 'No authority recorded'}
                          </p>
                          <div className="mt-2">
                            <ClauseRef clauseId={stage.clause_id} />
                          </div>
                        </div>
                      </li>
                    ))}
                </ol>
              )}
            </CardContent>
          </Card>
        </div>

        <aside className="space-y-4">
          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex items-center gap-2">
                <Landmark className="size-4 text-primary" aria-hidden="true" />
                <CardTitle className="text-lg">Source record</CardTitle>
              </div>
              <CardDescription>
                Provenance for the displayed version.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 pt-5 text-sm">
              {scheme.version.source ? (
                <>
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                      Title
                    </p>
                    <p className="mt-1">{scheme.version.source.title}</p>
                  </div>
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                      Publisher
                    </p>
                    <p className="mt-1">{scheme.version.source.publisher}</p>
                  </div>
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                      Official reference
                    </p>
                    <p className="mt-1 font-mono text-xs">
                      {scheme.version.source.official_reference_no ?? 'Not recorded'}
                    </p>
                  </div>
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                      Retrieved
                    </p>
                    <p className="mt-1">
                      {formatDate(scheme.version.source.retrieved_at)}
                    </p>
                  </div>
                  {scheme.version.source.url ? (
                    <a
                      href={scheme.version.source.url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-xs font-semibold text-primary underline-offset-4 hover:underline"
                    >
                      Open official source
                      <ArrowRight className="size-3.5" aria-hidden="true" />
                    </a>
                  ) : (
                    <p className="text-xs text-warning">
                      No official URL is recorded for this source.
                    </p>
                  )}
                </>
              ) : (
                <p className="text-sm text-muted-foreground">
                  No source record is attached to this version.
                </p>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex items-center gap-2">
                <BookOpen className="size-4 text-primary" aria-hidden="true" />
                <CardTitle className="text-lg">Guideline documents</CardTitle>
              </div>
            </CardHeader>
            <CardContent className="space-y-3 pt-5">
              {scheme.guideline_documents.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No guideline document is linked.
                </p>
              ) : (
                scheme.guideline_documents.map((document) => (
                  <div
                    key={document.id}
                    className="rounded-lg border bg-background p-3"
                  >
                    <p className="text-sm font-semibold">{document.title}</p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {document.doc_type}
                      {document.version_label
                        ? ` · ${document.version_label}`
                        : ''}
                      {document.page_count
                        ? ` · ${document.page_count} pages`
                        : ''}
                    </p>
                    <div className="mt-2 flex flex-wrap items-center gap-2">
                      <VerificationBadge
                        status={document.verification_status}
                      />
                      <span className="text-[11px] text-muted-foreground">
                        {formatDate(document.effective_from)} –{' '}
                        {formatDate(document.effective_to)}
                      </span>
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          <Card className="border-dashed bg-muted/20">
            <CardContent className="space-y-3 p-5">
              <div className="flex items-center gap-2">
                <CircleSlash className="size-4 text-warning" aria-hidden="true" />
                <p className="text-sm font-semibold">Compliance is not run here</p>
              </div>
              <p className="text-xs leading-relaxed text-muted-foreground">
                Selecting a scheme does not make a project eligible. The
                compliance engine loads the applicable verified rule set,
                evaluates reviewed facts and uploaded DPR evidence, and records
                PASS, FAIL or PENDING with citations.
              </p>
              {projectId ? (
                <Button asChild variant="outline" className="w-full">
                  <Link to={`/compliance?project=${projectId}`}>
                    <FileText aria-hidden="true" />
                    Open DPR workspace
                  </Link>
                </Button>
              ) : null}
            </CardContent>
          </Card>
        </aside>
      </div>

      {scheme.eligibility_criteria.length === 0 &&
      scheme.required_documents.length === 0 ? (
        <EmptyState
          icon={ShieldAlert}
          title="This scheme version has incomplete guideline detail"
          description="No eligibility criteria or required documents are recorded. Do not treat the absence of recorded rules as an absence of official conditions. Ask an administrator to verify the guideline ingestion."
        />
      ) : null}
    </div>
  )
}
