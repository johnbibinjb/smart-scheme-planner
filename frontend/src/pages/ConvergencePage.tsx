import {
  ArrowRight,
  Compass,
  GitMerge,
  Loader2,
  Route,
  ShieldAlert,
  TriangleAlert,
} from 'lucide-react'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { EmptyState } from '@/components/common/EmptyState'
import { PageHeader } from '@/components/common/PageHeader'
import { PlanningSteps } from '@/components/common/PlanningSteps'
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
import { Field, Input } from '@/components/ui/form'
import { useAuth } from '@/contexts/AuthContext'
import { useComparison } from '@/contexts/ComparisonContext'
import { formatDate, formatPercent, humanise } from '@/lib/format'
import { toApiError } from '@/services/api/client'
import { assessConvergence, buildRoadmap } from '@/services/api/planning'
import type {
  ConvergenceOutcome,
  ConvergenceResponse,
  RoadmapResponse,
} from '@/types/planning'

const OUTCOME_META: Record<
  ConvergenceOutcome,
  { label: string; variant: 'success' | 'warning' | 'destructive' | 'outline' }
> = {
  permitted: { label: 'Permitted by a verified rule', variant: 'success' },
  restricted: { label: 'Restricted — conditions apply', variant: 'warning' },
  prohibited: { label: 'Prohibited by a verified rule', variant: 'destructive' },
  insufficient_evidence: {
    label: 'Insufficient evidence — human review required',
    variant: 'outline',
  },
}

export function ConvergencePage() {
  const { schemes: selected } = useComparison()
  const { hasCapability } = useAuth()
  const [searchParams] = useSearchParams()
  const projectId = searchParams.get('project')

  const [combinedFunding, setCombinedFunding] = useState('')
  const [conditionsConfirmed, setConditionsConfirmed] = useState(false)
  const [convergence, setConvergence] = useState<ConvergenceResponse | null>(null)
  const [roadmap, setRoadmap] = useState<RoadmapResponse | null>(null)
  const [busy, setBusy] = useState<'convergence' | 'roadmap' | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [roadmapError, setRoadmapError] = useState<string | null>(null)

  const canRun = hasCapability('planning:run')
  const convergenceReady = Boolean(projectId) && selected.length === 2 && canRun
  const roadmapReady = Boolean(projectId) && selected.length >= 1 && canRun

  const projectQuery = projectId
    ? `?project=${encodeURIComponent(projectId)}`
    : ''
  const withProject = (path: string) => `${path}${projectQuery}`

  const handleConvergence = async () => {
    if (!projectId || selected.length !== 2) return
    setBusy('convergence')
    setError(null)
    setConvergence(null)
    try {
      const percentage = combinedFunding.trim()
        ? Number(combinedFunding)
        : undefined
      if (
        percentage !== undefined &&
        (!Number.isFinite(percentage) || percentage < 0 || percentage > 100)
      ) {
        throw new Error('Combined funding must be a percentage between 0 and 100.')
      }
      const response = await assessConvergence({
        project_id: projectId,
        scheme_version_ids: [selected[0].versionId, selected[1].versionId],
        ...(percentage !== undefined
          ? { combined_funding_pct: percentage }
          : {}),
        conditions_confirmed: conditionsConfirmed,
      })
      setConvergence(response)
    } catch (convergenceError) {
      setError(toApiError(convergenceError).message)
    } finally {
      setBusy(null)
    }
  }

  const handleRoadmap = async () => {
    if (!projectId || selected.length === 0) return
    setBusy('roadmap')
    setRoadmapError(null)
    setRoadmap(null)
    try {
      const response = await buildRoadmap({
        project_id: projectId,
        scheme_version_ids: selected.map((scheme) => scheme.versionId),
      })
      setRoadmap(response)
    } catch (roadmapBuildError) {
      setRoadmapError(toApiError(roadmapBuildError).message)
    } finally {
      setBusy(null)
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <PageHeader
        eyebrow="Scheme planning · Step 5"
        title="Convergence & implementation roadmap"
        description="Check whether the exact scheme-version pair may be combined using verified convergence rules, then assemble a draft roadmap from recorded stages. Neither result is an approval."
        actions={
          <Button asChild variant="outline">
            <Link to={withProject('/schemes')}>
              <Compass aria-hidden="true" />
              Add schemes
            </Link>
          </Button>
        }
      />

      <PlanningSteps current={5} />

      {!projectId ? (
        <EmptyState
          icon={ShieldAlert}
          title="Select a project first"
          description="Convergence is assessed for a specific project and an exact pair of current verified scheme versions."
          action={
            <Button asChild>
              <Link to="/planning">Choose a project</Link>
            </Button>
          }
        />
      ) : null}

      {selected.length === 0 ? (
        <EmptyState
          icon={GitMerge}
          title="No schemes selected"
          description="Open the verified catalogue and add schemes to the comparison selection. Convergence requires exactly two; the roadmap can use up to five."
          action={
            <Button asChild>
              <Link to={withProject('/schemes')}>
                <Compass aria-hidden="true" />
                Browse verified schemes
              </Link>
            </Button>
          }
        />
      ) : (
        <>
          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex items-center gap-2">
                <GitMerge className="size-4 text-primary" aria-hidden="true" />
                <CardTitle className="text-lg">Selected schemes</CardTitle>
              </div>
              <CardDescription>
                The engine re-resolves these versions and uses only verified rules
                effective on the assessment date.
              </CardDescription>
            </CardHeader>
            <CardContent className="pt-5">
              <ul className="grid gap-3 md:grid-cols-2">
                {selected.map((scheme) => (
                  <li key={scheme.id} className="rounded-lg border bg-background p-3">
                    <p className="font-mono text-[11px] text-muted-foreground">
                      {scheme.code}
                    </p>
                    <p className="mt-1 text-sm font-semibold">{scheme.name}</p>
                    <p className="mt-1 break-all text-[11px] text-muted-foreground">
                      Version {scheme.versionId.slice(0, 8)}
                    </p>
                  </li>
                ))}
              </ul>
              {selected.length !== 2 ? (
                <Alert
                  className="mt-4"
                  variant="info"
                  title="Convergence needs exactly two schemes"
                >
                  You have {selected.length} selected. Remove or add schemes in the
                  catalogue to assess a pair. The roadmap below can still use the
                  current selection.
                </Alert>
              ) : null}
            </CardContent>
          </Card>

          {!canRun ? (
            <Alert variant="warning" title="Your role cannot run planning engines">
              Read-only roles can inspect stored assessments but cannot start a new
              convergence or roadmap run.
            </Alert>
          ) : null}

          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex items-center gap-2">
                <TriangleAlert className="size-4 text-warning" aria-hidden="true" />
                <CardTitle className="text-lg">Convergence assessment</CardTitle>
              </div>
              <CardDescription>
                A missing verified rule produces insufficient evidence, never an
                assumed permission.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4 pt-5">
              <div className="grid gap-3 sm:grid-cols-[220px_minmax(0,1fr)] sm:items-end">
                <Field
                  id="combined-funding"
                  label="Combined funding share (%)"
                  hint="Optional. Include all schemes if supplied."
                >
                  <Input
                    id="combined-funding"
                    type="number"
                    min={0}
                    max={100}
                    step="0.01"
                    value={combinedFunding}
                    onChange={(event) => setCombinedFunding(event.target.value)}
                    disabled={!convergenceReady || busy !== null}
                    placeholder="e.g. 90"
                  />
                </Field>
                <label className="flex items-start gap-2 rounded-lg border bg-muted/20 p-3 text-xs leading-relaxed">
                  <input
                    type="checkbox"
                    className="mt-0.5 size-4"
                    checked={conditionsConfirmed}
                    onChange={(event) =>
                      setConditionsConfirmed(event.target.checked)
                    }
                    disabled={!convergenceReady || busy !== null}
                  />
                  <span>
                    I have read the recorded conditions for both schemes and
                    confirm that the proposed funding arrangement does not fund the
                    same cost component twice. This checkbox records a statement;
                    it does not override a rule.
                  </span>
                </label>
              </div>

              <Button
                type="button"
                onClick={handleConvergence}
                disabled={!convergenceReady || busy !== null}
              >
                {busy === 'convergence' ? (
                  <>
                    <Loader2 className="animate-spin" aria-hidden="true" />
                    Assessing convergence…
                  </>
                ) : (
                  <>
                    <GitMerge aria-hidden="true" />
                    Assess convergence
                  </>
                )}
              </Button>

              {error ? (
                <Alert variant="error" title="Convergence could not be assessed">
                  {error}
                </Alert>
              ) : null}

              {convergence ? (
                <div className="space-y-4 rounded-lg border p-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant={OUTCOME_META[convergence.outcome].variant}>
                      {OUTCOME_META[convergence.outcome].label}
                    </Badge>
                    {convergence.review_required ? (
                      <Badge variant="warning">Human review required</Badge>
                    ) : null}
                  </div>

                  <p className="text-sm leading-relaxed">{convergence.rationale}</p>

                  <dl className="grid gap-3 text-xs sm:grid-cols-2">
                    <div>
                      <dt className="font-semibold uppercase tracking-[0.1em] text-muted-foreground">
                        Scheme pair
                      </dt>
                      <dd className="mt-1">
                        {convergence.scheme_code_a} + {convergence.scheme_code_b}
                      </dd>
                    </div>
                    <div>
                      <dt className="font-semibold uppercase tracking-[0.1em] text-muted-foreground">
                        Maximum combined share
                      </dt>
                      <dd className="mt-1">
                        {convergence.max_combined_pct === null
                          ? 'Not recorded'
                          : formatPercent(convergence.max_combined_pct)}
                      </dd>
                    </div>
                  </dl>

                  {convergence.conditions_text ? (
                    <div className="rounded-md border bg-muted/20 p-3 text-xs leading-relaxed">
                      <p className="font-semibold">Recorded conditions</p>
                      <p className="mt-1 text-muted-foreground">
                        {convergence.conditions_text}
                      </p>
                    </div>
                  ) : null}

                  {convergence.citation ? (
                    <div className="rounded-md border border-info/20 bg-info/5 p-3 text-xs">
                      <p className="font-semibold">
                        {convergence.citation.document_title}
                        {convergence.citation.clause_no
                          ? ` · clause ${convergence.citation.clause_no}`
                          : ''}
                      </p>
                      <p className="mt-0.5 text-muted-foreground">
                        Page {convergence.citation.page_from}
                        {convergence.citation.page_to !==
                        convergence.citation.page_from
                          ? `–${convergence.citation.page_to}`
                          : ''}
                        {convergence.citation.is_synthetic
                          ? ' · synthetic document'
                          : ''}
                      </p>
                      <p className="mt-1 italic leading-relaxed text-muted-foreground">
                        “{convergence.citation.excerpt}”
                      </p>
                    </div>
                  ) : (
                    <p className="rounded-md border border-dashed bg-muted/20 p-3 text-xs text-muted-foreground">
                      No guideline citation was retrieved. The outcome relies on a
                      structured rule record only and must be reviewed.
                    </p>
                  )}

                  {convergence.limitations.length > 0 ? (
                    <ul className="space-y-1 text-xs text-muted-foreground">
                      {convergence.limitations.map((limitation) => (
                        <li key={limitation}>{limitation}</li>
                      ))}
                    </ul>
                  ) : null}
                </div>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex items-center gap-2">
                <Route className="size-4 text-primary" aria-hidden="true" />
                <CardTitle className="text-lg">Draft implementation roadmap</CardTitle>
              </div>
              <CardDescription>
                Assembled from recorded timeline stages and required documents. A
                prohibited convergence blocks the draft.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4 pt-5">
              <Button
                type="button"
                variant="outline"
                onClick={handleRoadmap}
                disabled={!roadmapReady || busy !== null}
              >
                {busy === 'roadmap' ? (
                  <>
                    <Loader2 className="animate-spin" aria-hidden="true" />
                    Building roadmap…
                  </>
                ) : (
                  <>
                    <Route aria-hidden="true" />
                    Build draft roadmap
                  </>
                )}
              </Button>

              {roadmapError ? (
                <Alert variant="error" title="Roadmap could not be built">
                  {roadmapError}
                </Alert>
              ) : null}

              {roadmap ? (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant={roadmap.blocked ? 'destructive' : 'success'}>
                      {roadmap.blocked ? 'Blocked' : 'Draft only'}
                    </Badge>
                    <span className="text-xs text-muted-foreground">
                      Version {roadmap.version} · {formatDate(roadmap.created_at)}
                    </span>
                  </div>

                  {roadmap.stages.length === 0 ? (
                    <p className="rounded-lg border border-dashed bg-muted/20 p-4 text-sm text-muted-foreground">
                      No timeline stages are recorded for the selected schemes. The
                      engine does not invent authorities or durations.
                    </p>
                  ) : (
                    <ol className="space-y-3">
                      {roadmap.stages.map((stage) => (
                        <li
                          key={stage.id}
                          className="rounded-lg border bg-background p-3"
                        >
                          <div className="flex flex-wrap items-center gap-2">
                            <Badge variant="outline">Step {stage.sequence}</Badge>
                            <Badge variant="secondary">{humanise(stage.stage)}</Badge>
                            <span className="text-xs text-muted-foreground">
                              {stage.status}
                            </span>
                          </div>
                          <p className="mt-2 text-sm font-semibold">{stage.title}</p>
                          {stage.description ? (
                            <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
                              {stage.description}
                            </p>
                          ) : null}
                          <p className="mt-1 text-[11px] text-muted-foreground">
                            {stage.authority_name ?? 'No authority recorded'}
                            {stage.target_days !== null
                              ? ` · target ${stage.target_days} days`
                              : ' · no target duration recorded'}
                            {stage.clause_id ? ' · clause linked' : ''}
                          </p>
                        </li>
                      ))}
                    </ol>
                  )}

                  {roadmap.limitations.length > 0 ? (
                    <Alert variant="info" title="Roadmap limitations">
                      <ul className="space-y-1">
                        {roadmap.limitations.map((limitation) => (
                          <li key={limitation}>{limitation}</li>
                        ))}
                      </ul>
                    </Alert>
                  ) : null}

                  <Button asChild>
                    <Link to={`/compliance?project=${projectId}`}>
                      Start compliance review
                      <ArrowRight aria-hidden="true" />
                    </Link>
                  </Button>
                </div>
              ) : null}
            </CardContent>
          </Card>

          <Alert variant="warning" title="Officer decision authority">
            Convergence and roadmap outputs are decision support. They do not
            sanction funding, approve a DPR or authorise an implementing agency.
            Record ambiguous or conflicting guideline evidence for human review.
          </Alert>
        </>
      )}
    </div>
  )
}
