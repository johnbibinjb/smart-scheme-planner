import {
  ArrowRight,
  BookOpenCheck,
  Compass,
  FileText,
  Info,
  Lightbulb,
  Loader2,
  Sparkles,
} from 'lucide-react'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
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
import { Field, Select, Textarea } from '@/components/ui/form'
import { useAuth } from '@/contexts/AuthContext'
import { useAsyncData } from '@/hooks/useAsyncData'
import { formatDate, formatNumber, humanise } from '@/lib/format'
import { toApiError } from '@/services/api/client'
import { recommendSchemes } from '@/services/api/planning'
import { getProject } from '@/services/api/projects'
import type { RecommendResponse, Recommendation } from '@/types/planning'

function ScoreBar({ value }: { value: number }) {
  const width = Math.max(0, Math.min(100, value))
  return (
    <div
      role="progressbar"
      aria-label="Relevance score"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(value)}
      className="h-2 w-full overflow-hidden rounded-full bg-muted"
    >
      <div className="h-full rounded-full bg-primary" style={{ width: `${width}%` }} />
    </div>
  )
}

function RecommendationCard({ item }: { item: Recommendation }) {
  return (
    <li className="rounded-xl border bg-card p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="secondary">Rank {item.rank}</Badge>
            <span className="font-mono text-[11px] text-muted-foreground">
              {item.scheme_code} · v{item.scheme_version_no}
            </span>
            <Badge variant={item.is_synthetic ? 'warning' : 'outline'}>
              {item.is_synthetic ? 'Synthetic test data' : humanise(item.verification_status)}
            </Badge>
          </div>
          <p className="mt-2 text-base font-semibold">{item.scheme_name}</p>
          <p className="mt-1 text-xs text-muted-foreground">
            Effective {formatDate(item.effective_from)} – {formatDate(item.effective_to)}
          </p>
        </div>
        <div className="w-32 shrink-0 text-right">
          <p className="font-display text-2xl font-semibold">
            {formatNumber(item.relevance_score)}
          </p>
          <p className="text-[11px] text-muted-foreground">of 100 · planning aid</p>
        </div>
      </div>

      <div className="mt-3">
        <ScoreBar value={item.relevance_score} />
      </div>

      {item.explanation ? (
        <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
          {item.explanation}
        </p>
      ) : null}

      {item.score_breakdown.length > 0 ? (
        <div className="mt-4">
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
            Score components
          </p>
          <ul className="mt-2 space-y-1.5">
            {item.score_breakdown.map((component) => (
              <li
                key={component.criterion}
                className="rounded-md border bg-background px-3 py-2 text-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold">{humanise(component.criterion)}</span>
                  <span className="text-muted-foreground">
                    {formatNumber(component.points)} / {formatNumber(component.max_points)}
                  </span>
                </div>
                <p className="mt-0.5 text-muted-foreground">{component.evidence}</p>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {item.citations.length > 0 ? (
        <div className="mt-4">
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
            Guideline evidence
          </p>
          <ul className="mt-2 space-y-2">
            {item.citations.map((citation, index) => (
              <li
                key={`${citation.guideline_document_id}-${citation.page_from}-${index}`}
                className="rounded-md border border-info/20 bg-info/5 px-3 py-2 text-xs"
              >
                <p className="font-semibold">
                  {citation.document_title}
                  {citation.clause_no ? ` · clause ${citation.clause_no}` : ''}
                </p>
                <p className="mt-0.5 text-muted-foreground">
                  Page {citation.page_from}
                  {citation.page_to !== citation.page_from
                    ? `–${citation.page_to}`
                    : ''}
                  {citation.guideline_version
                    ? ` · ${citation.guideline_version}`
                    : ''}
                  {citation.is_synthetic ? ' · synthetic document' : ''}
                </p>
                <p className="mt-1 italic leading-relaxed text-muted-foreground">
                  “{citation.excerpt}”
                </p>
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <p className="mt-4 rounded-md border border-dashed bg-muted/20 px-3 py-2 text-xs text-muted-foreground">
          No indexed guideline passage was retrieved for this candidate. The
          recommendation is therefore unverified and must not be treated as
          eligibility evidence.
        </p>
      )}

      <div className="mt-4 flex flex-wrap gap-2">
        <Button asChild variant="outline" size="sm">
          <Link to={`/schemes/${item.scheme_id}`}>
            <FileText aria-hidden="true" />
            Open scheme record
          </Link>
        </Button>
      </div>
    </li>
  )
}

export function RecommendationsPage() {
  const [searchParams] = useSearchParams()
  const projectId = searchParams.get('project')
  const { hasCapability } = useAuth()

  const { data: project, status: projectStatus, error: projectError, reload } =
    useAsyncData(
      (signal) =>
        projectId ? getProject(projectId, signal) : Promise.resolve(null),
      [projectId],
    )

  const [description, setDescription] = useState('')
  const [limit, setLimit] = useState(10)
  const [running, setRunning] = useState(false)
  const [runError, setRunError] = useState<string | null>(null)
  const [result, setResult] = useState<RecommendResponse | null>(null)

  const canRun = hasCapability('planning:run')

  const handleRun = async () => {
    if (!projectId) return
    setRunning(true)
    setRunError(null)
    try {
      const response = await recommendSchemes({
        project_id: projectId,
        limit,
        ...(description.trim() ? { description: description.trim() } : {}),
      })
      setResult(response)
    } catch (error) {
      setRunError(toApiError(error).message)
    } finally {
      setRunning(false)
    }
  }

  const ranked = result?.recommendations.filter((item) => !item.excluded) ?? []
  const excluded = result?.recommendations.filter((item) => item.excluded) ?? []

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <PageHeader
        eyebrow="Scheme planning · Step 3"
        title="Scheme recommendations"
        description="Rank current verified scheme versions using recorded project requirements. Every score is a planning aid with its component evidence; it is never an eligibility approval."
        actions={
          <Button asChild variant="outline">
            <Link to={`/schemes${projectId ? `?project=${projectId}` : ''}`}>
              <Compass aria-hidden="true" />
              Open verified catalogue
            </Link>
          </Button>
        }
      />

      <PlanningSteps current={3} />

      {!projectId ? (
        <EmptyState
          icon={Lightbulb}
          title="Select a project before running recommendations"
          description="The planning engine reads location, objectives, activities and estimated cost from an authorized project record. It does not accept an anonymous brief."
          action={
            <Button asChild>
              <Link to="/planning">Choose a project</Link>
            </Button>
          }
        />
      ) : null}

      {projectId && projectStatus === 'loading' && !project ? (
        <LoadingState label="Loading project context" rows={2} />
      ) : null}

      {projectId && projectStatus === 'error' ? (
        <ErrorState
          message={
            projectError?.message ?? 'The project context could not be loaded.'
          }
          onRetry={reload}
        />
      ) : null}

      {project ? (
        <Card>
          <CardContent className="flex flex-col gap-3 p-5 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                Project context
              </p>
              <p className="mt-1 font-semibold">{project.title}</p>
              <p className="mt-0.5 text-xs text-muted-foreground">
                {project.code} · {project.district.name} ·{' '}
                {project.activities.length} recorded activities
              </p>
            </div>
            <Badge variant="outline">Requirements loaded</Badge>
          </CardContent>
        </Card>
      ) : null}

      {project ? (
        <Card>
          <CardHeader className="border-b bg-muted/30">
            <div className="flex items-center gap-2">
              <Sparkles className="size-4 text-primary" aria-hidden="true" />
              <CardTitle className="text-lg">Run the planning engine</CardTitle>
            </div>
            <CardDescription>
              The optional brief is treated as untrusted project text. Structured
              project fields remain the primary inputs.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 pt-5">
            {!canRun ? (
              <Alert variant="warning" title="Your role cannot run scheme planning">
                Read-only roles can inspect stored results but cannot start a new
                planning run. Backend authorization remains authoritative.
              </Alert>
            ) : null}

            <Field
              id="planning-brief"
              label="Optional planning brief"
              hint="Do not paste personal data. This text is summarized for planning only."
            >
              <Textarea
                id="planning-brief"
                value={description}
                maxLength={5000}
                onChange={(event) => setDescription(event.target.value)}
                placeholder="Describe any additional objectives, constraints or works not already captured in the project record."
                disabled={running || !canRun}
              />
            </Field>

            <div className="grid gap-3 sm:grid-cols-[180px_auto] sm:items-end">
              <Field id="planning-limit" label="Maximum candidates">
                <Select
                  id="planning-limit"
                  value={limit}
                  onChange={(event) => setLimit(Number(event.target.value))}
                  disabled={running || !canRun}
                >
                  {[5, 10, 20, 50].map((value) => (
                    <option key={value} value={value}>
                      {value}
                    </option>
                  ))}
                </Select>
              </Field>
              <Button
                type="button"
                onClick={handleRun}
                disabled={running || !canRun}
              >
                {running ? (
                  <>
                    <Loader2 className="animate-spin" aria-hidden="true" />
                    Ranking candidates…
                  </>
                ) : (
                  <>
                    <Sparkles aria-hidden="true" />
                    Run recommendations
                  </>
                )}
              </Button>
            </div>

            {runError ? (
              <Alert variant="error" title="Recommendations could not be produced">
                {runError}
              </Alert>
            ) : null}
          </CardContent>
        </Card>
      ) : null}

      {result ? (
        <div className="space-y-5">
          <Card>
            <CardHeader className="border-b bg-muted/30">
              <CardTitle className="text-lg">Requirement analysis</CardTitle>
              <CardDescription>
                {result.analysis.objective_summary}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4 pt-5">
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                    Keywords
                  </p>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {result.analysis.keywords.length > 0 ? (
                      result.analysis.keywords.map((keyword) => (
                        <Badge key={keyword} variant="outline">
                          {keyword}
                        </Badge>
                      ))
                    ) : (
                      <span className="text-xs text-muted-foreground">
                        No keywords were derived.
                      </span>
                    )}
                  </div>
                </div>
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                    Constraints
                  </p>
                  <ul className="mt-2 space-y-1 text-xs text-muted-foreground">
                    {result.analysis.constraints.length > 0 ? (
                      result.analysis.constraints.map((constraint) => (
                        <li key={constraint}>{constraint}</li>
                      ))
                    ) : (
                      <li>No additional constraints were identified.</li>
                    )}
                  </ul>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
                <Badge variant="outline">
                  Model: {result.model_name ?? 'deterministic fallback'}
                </Badge>
                <Badge variant="outline">Prompt: {result.prompt_version ?? 'none'}</Badge>
                <span>Run {result.run_id.slice(0, 8)}</span>
              </div>

              {result.analysis.missing_inputs.length > 0 ? (
                <Alert variant="warning" title="Some planning inputs are missing">
                  <ul className="space-y-1">
                    {result.analysis.missing_inputs.map((input) => (
                      <li key={input}>{input}</li>
                    ))}
                  </ul>
                </Alert>
              ) : null}

              {result.limitations.length > 0 ? (
                <Alert variant="info" title="Limitations">
                  <ul className="space-y-1">
                    {result.limitations.map((limitation) => (
                      <li key={limitation}>{limitation}</li>
                    ))}
                  </ul>
                </Alert>
              ) : null}

              {result.retrieval_warnings.length > 0 ? (
                <Alert variant="warning" title="Retrieval warnings">
                  <ul className="space-y-1">
                    {result.retrieval_warnings.map((warning) => (
                      <li key={warning}>{warning}</li>
                    ))}
                  </ul>
                </Alert>
              ) : null}
            </CardContent>
          </Card>

          <div className="flex items-center gap-2">
            <BookOpenCheck className="size-4 text-primary" aria-hidden="true" />
            <h2 className="text-lg font-semibold">
              Ranked candidates ({ranked.length})
            </h2>
          </div>

          {ranked.length === 0 ? (
            <EmptyState
              icon={Compass}
              title="No candidate scheme could be ranked"
              description="The catalogue may contain no current verified scheme matching the mandatory filters, or the engine may have excluded every candidate. This is not evidence that no scheme exists."
            />
          ) : (
            <ul className="space-y-4">
              {ranked.map((item) => (
                <RecommendationCard key={item.id} item={item} />
              ))}
            </ul>
          )}

          {excluded.length > 0 ? (
            <Card>
              <CardHeader className="border-b bg-muted/30">
                <CardTitle className="text-lg">Excluded candidates</CardTitle>
                <CardDescription>
                  A verified mandatory rule evaluated to FAIL. Exclusion is a rule
                  outcome, not a judgement about the project.
                </CardDescription>
              </CardHeader>
              <CardContent className="pt-5">
                <ul className="space-y-2">
                  {excluded.map((item) => (
                    <li key={item.id} className="rounded-lg border p-3">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-[11px] text-muted-foreground">
                          {item.scheme_code}
                        </span>
                        <p className="text-sm font-semibold">{item.scheme_name}</p>
                      </div>
                      <p className="mt-1 text-xs text-muted-foreground">
                        {item.exclusion_reason ?? 'Excluded by a mandatory rule.'}
                      </p>
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          ) : null}

          <Alert variant="info" title="Relevance is not eligibility">
            <div className="flex items-start gap-2">
              <Info className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
              <p>
                A high score means the recorded catalogue attributes align with
                the project brief. It is not a finding of eligibility, funding
                availability or approval. Confirm requirements against the cited
                guideline and run a compliance assessment before relying on a
                scheme.
              </p>
            </div>
          </Alert>

          <div className="flex flex-wrap gap-2">
            <Button asChild>
              <Link to={`/convergence?project=${projectId}`}>
                Assess convergence
                <ArrowRight aria-hidden="true" />
              </Link>
            </Button>
            <Button asChild variant="outline">
              <Link to={`/comparison?project=${projectId}`}>
                Compare selected schemes
              </Link>
            </Button>
          </div>
        </div>
      ) : null}
    </div>
  )
}
