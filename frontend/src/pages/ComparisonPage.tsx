import {
  ArrowLeft,
  Compass,
  GitCompareArrows,
  Layers3,
  Loader2,
  Trash2,
} from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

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
import { ConfirmDialog } from '@/components/ui/confirm-dialog'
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
import { useAuth } from '@/contexts/AuthContext'
import { useToast } from '@/contexts/ToastContext'
import { useAsyncData } from '@/hooks/useAsyncData'
import { formatDate, formatPercent } from '@/lib/format'
import { toApiError } from '@/services/api/client'
import { compareSchemes } from '@/services/api/planning'
import { getScheme } from '@/services/api/schemes'
import type { ComparisonResponse } from '@/types/planning'
import type { SchemeDetail } from '@/types/schemes'

function EmptyCell() {
  return <span className="text-xs text-muted-foreground">Not recorded</span>
}

function ListCell({ items }: { items: ReactNode[] }) {
  if (items.length === 0) return <EmptyCell />
  return <ul className="space-y-1.5">{items.map((item, index) => (
    <li key={index} className="text-xs leading-relaxed">
      {item}
    </li>
  ))}</ul>
}

function FooterNote() {
  return (
    <p className="border-t pt-2 text-[11px] leading-relaxed text-muted-foreground">
      Catalogue facts only. A difference shown here is not an eligibility
      verdict, a ranking, or approval to combine schemes.
    </p>
  )
}

export function ComparisonPage() {
  const { schemes: selected, remove, clear } = useComparison()
  const { notify } = useToast()
  const { hasCapability } = useAuth()
  const [searchParams] = useSearchParams()
  const projectId = searchParams.get('project')
  const [clearOpen, setClearOpen] = useState(false)
  const [comparison, setComparison] = useState<ComparisonResponse | null>(null)
  const [comparing, setComparing] = useState(false)
  const [comparisonError, setComparisonError] = useState<string | null>(null)

  const canRun = hasCapability('planning:run')
  const canRecord = Boolean(projectId) && selected.length >= 2 && canRun

  const handleRecordComparison = async () => {
    if (!projectId || selected.length < 2) return
    setComparing(true)
    setComparisonError(null)
    try {
      const response = await compareSchemes({
        project_id: projectId,
        scheme_version_ids: selected.map((scheme) => scheme.versionId),
      })
      setComparison(response)
      notify({
        title: 'Comparison recorded',
        description:
          'The engine stored a project-scoped comparison of the selected current versions.',
        variant: 'success',
      })
    } catch (requestError) {
      setComparisonError(toApiError(requestError).message)
    } finally {
      setComparing(false)
    }
  }

  const selectedIdsKey = selected.map((scheme) => scheme.id).join('|')

  const { status, data, error, reload } = useAsyncData<SchemeDetail[]>(
    async (signal) => {
      if (selected.length === 0) return []
      return Promise.all(
        selected.map((scheme) => getScheme(scheme.id, signal)),
      )
    },
    [selectedIdsKey],
  )

  const projectQuery = projectId
    ? `?project=${encodeURIComponent(projectId)}`
    : ''
  const withProject = (path: string) => `${path}${projectQuery}`

  const handleRemove = (schemeId: string, name: string) => {
    remove(schemeId)
    notify({ title: `${name} removed from comparison`, variant: 'info' })
  }

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <PageHeader
        eyebrow="Scheme planning · Step 4"
        title="Scheme comparison"
        description="Compare recorded conditions side-by-side across current verified versions. This view does not score schemes, verify eligibility, or approve convergence."
        actions={
          <>
            <Button asChild variant="outline">
              <Link to={withProject('/schemes')}>
                <Compass aria-hidden="true" />
                Discovery
              </Link>
            </Button>
            {selected.length > 0 ? (
              <Button
                type="button"
                variant="outline"
                onClick={() => setClearOpen(true)}
              >
                <Trash2 aria-hidden="true" />
                Clear selection
              </Button>
            ) : null}
          </>
        }
      />

      {selected.length === 0 ? (
        <EmptyState
          icon={GitCompareArrows}
          title="No schemes selected for comparison"
          description="Open the verified catalogue and add up to five schemes. The comparison uses the current effective version returned by the catalogue API, not a remembered copy."
          action={
            <Button asChild>
              <Link to={withProject('/schemes')}>
                <Compass aria-hidden="true" />
                Browse verified schemes
              </Link>
            </Button>
          }
        />
      ) : null}

      {selected.length > 0 ? (
        <Alert variant="info" title="What this comparison can and cannot say">
          Eligibility criteria, permitted activities, restrictions, funding
          patterns and document requirements come from the verified scheme
          catalogue. A side-by-side difference is not a finding that the project
          is eligible, that funding is available, or that schemes may be
          combined. Those conclusions require the deterministic engines and cited
          evidence on the recommendations and convergence steps.
        </Alert>
      ) : null}

      {selected.length > 0 && status === 'loading' && !data ? (
        <LoadingState label="Loading selected schemes" rows={4} />
      ) : null}

      {selected.length > 0 && status === 'error' ? (
        <ErrorState
          message={
            error?.message ?? 'The selected schemes could not be loaded.'
          }
          onRetry={reload}
        />
      ) : null}

      {data && data.length > 0 ? (
        <>
          {data.some(
            (scheme, index) =>
              selected[index] && scheme.version.id !== selected[index].versionId,
          ) ? (
            <Alert variant="warning" title="A selected version has changed">
              At least one scheme now resolves to a different effective version
              than the one selected. The table shows the current catalogue
              version. Re-select an updated scheme before relying on the
              comparison for a later assessment.
            </Alert>
          ) : null}

          <div className="flex items-center gap-2">
            <Layers3 className="size-4 text-muted-foreground" aria-hidden="true" />
            <p className="text-sm font-semibold">
              {data.length} {data.length === 1 ? 'scheme' : 'schemes'} compared
            </p>
          </div>

          <Table aria-label="Scheme comparison">
            <TableHeader>
              <TableRow>
                <TableHead className="min-w-[180px]">Condition</TableHead>
                {data.map((scheme) => (
                  <TableHead key={scheme.id} className="min-w-[260px] align-top">
                    <div className="space-y-1 py-2">
                      <p className="whitespace-normal text-sm font-semibold text-foreground">
                        {scheme.name}
                      </p>
                      <p className="font-mono text-[11px] font-normal text-muted-foreground">
                        {scheme.code}
                      </p>
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        <SchemeLevelBadge level={scheme.scheme_level} />
                        <VerificationBadge
                          status={scheme.version.verification_status}
                        />
                      </div>
                      <div className="flex flex-wrap gap-2 pt-2">
                        <Link
                          to={withProject(`/schemes/${scheme.id}`)}
                          className="text-[11px] font-semibold text-primary underline-offset-4 hover:underline"
                        >
                          Open details
                        </Link>
                        <button
                          type="button"
                          onClick={() => handleRemove(scheme.id, scheme.name)}
                          className="text-[11px] font-semibold text-muted-foreground underline-offset-4 hover:text-destructive hover:underline"
                        >
                          Remove
                        </button>
                      </div>
                    </div>
                  </TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              <TableRow>
                <TableCell className="font-semibold">Version</TableCell>
                {data.map((scheme) => (
                  <TableCell key={scheme.id}>
                    <p className="text-xs">v{scheme.version.version_no}</p>
                    <p className="mt-1 text-[11px] text-muted-foreground">
                      {formatDate(scheme.version.effective_from)} –{' '}
                      {formatDate(scheme.version.effective_to)}
                    </p>
                  </TableCell>
                ))}
              </TableRow>

              <TableRow>
                <TableCell className="font-semibold">Theme</TableCell>
                {data.map((scheme) => (
                  <TableCell key={scheme.id}>
                    {scheme.theme ? (
                      <span className="text-xs">{scheme.theme}</span>
                    ) : (
                      <EmptyCell />
                    )}
                  </TableCell>
                ))}
              </TableRow>

              <TableRow>
                <TableCell className="font-semibold">Categories</TableCell>
                {data.map((scheme) => (
                  <TableCell key={scheme.id}>
                    {scheme.categories.length > 0 ? (
                      <div className="flex flex-wrap gap-1">
                        {scheme.categories.map((category) => (
                          <Badge key={category.id} variant="outline">
                            {category.name}
                          </Badge>
                        ))}
                      </div>
                    ) : (
                      <EmptyCell />
                    )}
                  </TableCell>
                ))}
              </TableRow>

              <TableRow>
                <TableCell className="align-top font-semibold">
                  Eligibility criteria
                </TableCell>
                {data.map((scheme) => (
                  <TableCell key={scheme.id} className="align-top">
                    <ListCell
                      items={scheme.eligibility_criteria.map((criterion) => (
                        <span key={criterion.id}>
                          <span className="font-medium">{criterion.title}</span>
                          {criterion.is_mandatory ? (
                            <Badge variant="warning" className="ml-1">
                              Mandatory
                            </Badge>
                          ) : null}
                          <span className="block text-muted-foreground">
                            {criterion.description}
                          </span>
                        </span>
                      ))}
                    />
                  </TableCell>
                ))}
              </TableRow>

              <TableRow>
                <TableCell className="align-top font-semibold">
                  Permitted activities
                </TableCell>
                {data.map((scheme) => (
                  <TableCell key={scheme.id} className="align-top">
                    <ListCell
                      items={scheme.permitted_activities.map((activity) => (
                        <span key={activity.id}>
                          {activity.description}
                          {activity.max_funding_share_pct ? (
                            <span className="block text-muted-foreground">
                              Max funding share{' '}
                              {formatPercent(activity.max_funding_share_pct)}
                            </span>
                          ) : null}
                        </span>
                      ))}
                    />
                  </TableCell>
                ))}
              </TableRow>

              <TableRow>
                <TableCell className="align-top font-semibold">
                  Restrictions
                </TableCell>
                {data.map((scheme) => (
                  <TableCell key={scheme.id} className="align-top">
                    <ListCell
                      items={scheme.restrictions.map((restriction) => (
                        <span key={restriction.id} className="text-warning">
                          {restriction.description}
                        </span>
                      ))}
                    />
                  </TableCell>
                ))}
              </TableRow>

              <TableRow>
                <TableCell className="align-top font-semibold">
                  Funding conditions
                </TableCell>
                {data.map((scheme) => (
                  <TableCell key={scheme.id} className="align-top">
                    <ListCell
                      items={scheme.funding_conditions.map((condition) => (
                        <span key={condition.id}>
                          <span className="font-medium">{condition.component}</span>
                          <span className="block text-muted-foreground">
                            {condition.funding_pattern} · central{' '}
                            {formatPercent(condition.central_share_pct)}, state{' '}
                            {formatPercent(condition.state_share_pct)}
                          </span>
                        </span>
                      ))}
                    />
                  </TableCell>
                ))}
              </TableRow>

              <TableRow>
                <TableCell className="align-top font-semibold">
                  Required documents
                </TableCell>
                {data.map((scheme) => (
                  <TableCell key={scheme.id} className="align-top">
                    <ListCell
                      items={scheme.required_documents.map((document) => (
                        <span key={document.id}>
                          {document.name}
                          {document.is_mandatory ? (
                            <Badge variant="warning" className="ml-1">
                              Mandatory
                            </Badge>
                          ) : null}
                          <span className="block text-muted-foreground">
                            {document.stage}
                          </span>
                        </span>
                      ))}
                    />
                  </TableCell>
                ))}
              </TableRow>

              <TableRow>
                <TableCell className="align-top font-semibold">
                  Authorities and timeline
                </TableCell>
                {data.map((scheme) => (
                  <TableCell key={scheme.id} className="align-top">
                    <ListCell
                      items={[...scheme.timeline_stages]
                        .sort((left, right) => left.sequence - right.sequence)
                        .map((stage) => (
                          <span key={stage.id}>
                            {stage.sequence}. {stage.title}
                            <span className="block text-muted-foreground">
                              {stage.authority?.name ?? 'No authority recorded'}
                              {stage.typical_days !== null
                                ? ` · ~${stage.typical_days} days`
                                : ''}
                            </span>
                          </span>
                        ))}
                    />
                  </TableCell>
                ))}
              </TableRow>

              <TableRow>
                <TableCell className="align-top font-semibold">
                  Source record
                </TableCell>
                {data.map((scheme) => (
                  <TableCell key={scheme.id} className="align-top">
                    {scheme.version.source ? (
                      <span className="text-xs leading-relaxed">
                        {scheme.version.source.title}
                        <span className="block text-muted-foreground">
                          {scheme.version.source.publisher}
                        </span>
                      </span>
                    ) : (
                      <span className="text-xs text-warning">
                        No source record attached
                      </span>
                    )}
                  </TableCell>
                ))}
              </TableRow>

              <TableRow>
                <TableCell colSpan={data.length + 1} className="bg-muted/20">
                  <FooterNote />
                </TableCell>
              </TableRow>
            </TableBody>
          </Table>

          {data.some((scheme) => scheme.version.is_synthetic) ? (
            <Alert variant="warning" title="Synthetic catalogue records included">
              At least one compared version is synthetic development data. Do
              not use it for an administrative decision.
            </Alert>
          ) : null}

          {projectId ? (
            <Card>
              <CardHeader className="border-b bg-muted/30">
                <CardTitle className="text-lg">Record this comparison</CardTitle>
                <CardDescription>
                  The planning engine re-resolves the selected current versions and
                  stores a project-scoped comparison with missing-data warnings.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 pt-5">
                <Button
                  type="button"
                  variant="outline"
                  onClick={handleRecordComparison}
                  disabled={!canRecord || comparing}
                >
                  {comparing ? (
                    <>
                      <Loader2 className="animate-spin" aria-hidden="true" />
                      Recording…
                    </>
                  ) : (
                    <>
                      <GitCompareArrows aria-hidden="true" />
                      Record comparison
                    </>
                  )}
                </Button>
                {!canRun ? (
                  <p className="text-xs text-muted-foreground">
                    Your role can read the comparison but cannot record a planning
                    run.
                  </p>
                ) : null}
                {selected.length < 2 ? (
                  <p className="text-xs text-muted-foreground">
                    Select at least two schemes to record a comparison.
                  </p>
                ) : null}

                {comparisonError ? (
                  <Alert variant="error" title="Comparison could not be recorded">
                    {comparisonError}
                  </Alert>
                ) : null}

                {comparison ? (
                  <div className="space-y-2 rounded-md border bg-muted/20 p-3 text-xs">
                    <p className="font-semibold">{comparison.name}</p>
                    <p className="text-muted-foreground">
                      Recorded {formatDate(comparison.created_at)} ·{' '}
                      {comparison.items.length} scheme
                      {comparison.items.length === 1 ? '' : 's'}
                    </p>
                    {comparison.items.some(
                      (item) => item.missing_data.length > 0,
                    ) ? (
                      <div className="space-y-1 text-warning">
                        {comparison.items
                          .filter((item) => item.missing_data.length > 0)
                          .map((item) => (
                            <p key={item.scheme_version_id}>
                              {item.scheme_code}: missing{' '}
                              {item.missing_data.join(', ')}
                            </p>
                          ))}
                      </div>
                    ) : (
                      <p className="text-muted-foreground">
                        No catalogue group was reported empty for the selected
                        versions.
                      </p>
                    )}
                    {comparison.limitations.map((limitation) => (
                      <p key={limitation} className="text-muted-foreground">
                        {limitation}
                      </p>
                    ))}
                  </div>
                ) : null}
              </CardContent>
            </Card>
          ) : (
            <Alert variant="info" title="Open the comparison from a project">
              Select a project first to record a planning comparison. The
              side-by-side catalogue view above does not persist a run.
            </Alert>
          )}
        </>
      ) : null}

      <div className="flex flex-wrap items-center gap-3">
        <Button asChild variant="outline">
          <Link to={withProject('/convergence')}>Continue to convergence</Link>
        </Button>
        <Button asChild variant="ghost">
          <Link to="/projects">
            <ArrowLeft aria-hidden="true" />
            Projects
          </Link>
        </Button>
      </div>

      <ConfirmDialog
        open={clearOpen}
        title="Clear the comparison selection?"
        description="The selected schemes will be removed from this session. The catalogue records themselves are not changed."
        confirmLabel="Clear selection"
        destructive
        onConfirm={() => {
          clear()
          setClearOpen(false)
          notify({ title: 'Comparison selection cleared', variant: 'info' })
        }}
        onCancel={() => setClearOpen(false)}
      />
    </div>
  )
}
