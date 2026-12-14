import {
  ArrowRight,
  Check,
  Compass,
  Filter,
  GitCompareArrows,
  Layers3,
  Plus,
  Search,
  X,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
import { PageHeader } from '@/components/common/PageHeader'
import { Pagination } from '@/components/common/Pagination'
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
  CardFooter,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Field, Input, Select } from '@/components/ui/form'
import { useComparison } from '@/contexts/ComparisonContext'
import { useToast } from '@/contexts/ToastContext'
import { useAsyncData, useDebouncedValue } from '@/hooks/useAsyncData'
import {
  formatDate,
  SCHEME_LEVEL_LABELS,
} from '@/lib/format'
import { getProject } from '@/services/api/projects'
import { listSchemeCategories, listSchemes } from '@/services/api/schemes'
import type { Project } from '@/types/projects'
import type {
  SchemeCategory,
  SchemeLevel,
  SchemeListItem,
} from '@/types/schemes'

interface DiscoveryData {
  schemes: Awaited<ReturnType<typeof listSchemes>>
  categories: SchemeCategory[]
  project: Project | null
}

export function SchemeDiscoveryPage() {
  const { schemes: selected, toggle, isSelected, maxSchemes } = useComparison()
  const { notify } = useToast()
  const [params, setParams] = useSearchParams()
  const projectId = params.get('project')

  const page = Math.max(1, Number(params.get('page') ?? '1') || 1)
  const level = (params.get('level') ?? '') as SchemeLevel | ''
  const category = params.get('category') ?? ''
  const search = params.get('search') ?? ''

  const [searchInput, setSearchInput] = useState(search)
  const debouncedSearch = useDebouncedValue(searchInput, 350)

  useEffect(() => {
    const next = debouncedSearch.trim()
    if (next === search) return
    const updated = new URLSearchParams(params)
    if (next) updated.set('search', next)
    else updated.delete('search')
    updated.delete('page')
    setParams(updated, { replace: true })
    // Only the debounced search term should write the URL.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedSearch])

  useEffect(() => {
    setSearchInput(search)
  }, [search])

  const { status, data, error, reload } = useAsyncData<DiscoveryData>(
    async (signal) => {
      const [schemes, categories, project] = await Promise.all([
        listSchemes(
          {
            page,
            page_size: 12,
            search: search || undefined,
            level: level || undefined,
            category: category || undefined,
          },
          signal,
        ),
        listSchemeCategories(signal),
        projectId ? getProject(projectId, signal) : Promise.resolve(null),
      ])
      return { schemes, categories, project }
    },
    [page, search, level, category, projectId],
  )

  const hasFilters = Boolean(search || level || category)

  const updateParam = (key: string, value: string) => {
    const updated = new URLSearchParams(params)
    if (value) updated.set(key, value)
    else updated.delete(key)
    if (key !== 'page') updated.delete('page')
    setParams(updated, { replace: true })
  }

  const clearFilters = () => {
    setSearchInput('')
    const updated = new URLSearchParams(params)
    updated.delete('search')
    updated.delete('level')
    updated.delete('category')
    updated.delete('page')
    setParams(updated, { replace: true })
  }

  const handleToggle = (scheme: SchemeListItem) => {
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
      notify({ title: `${scheme.code} removed from comparison`, variant: 'info' })
    } else {
      notify({ title: `${scheme.code} added to comparison`, variant: 'success' })
    }
  }

  const projectQuery = projectId ? `?project=${projectId}` : ''
  const withProject = (path: string) => `${path}${projectQuery}`

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <PageHeader
        eyebrow="Scheme planning · Step 2"
        title="Scheme discovery"
        description="Browse current verified Central and Tamil Nadu scheme versions. These are catalogue facts, not recommendations. Displayed versions have passed the backend's verification and effective-date policy."
        actions={
          <>
            {selected.length > 0 ? (
              <Button asChild variant="outline">
                <Link to={withProject('/comparison')}>
                  <GitCompareArrows aria-hidden="true" />
                  Compare ({selected.length})
                </Link>
              </Button>
            ) : null}
            <Button asChild variant="outline">
              <Link to={withProject('/planning')}>Planning requirements</Link>
            </Button>
          </>
        }
      />

      {data?.project ? (
        <div className="flex flex-col gap-2 rounded-lg border border-primary/20 bg-primary/5 px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-sm">
            <span className="font-semibold">Planning context:</span>{' '}
            {data.project.title}{' '}
            <span className="text-muted-foreground">
              ({data.project.code})
            </span>
          </p>
          <Link
            to={`/planning?project=${data.project.id}`}
            className="text-xs font-semibold text-primary underline-offset-4 hover:underline"
          >
            Review requirements
          </Link>
        </div>
      ) : null}

      <Card>
        <CardContent className="p-4">
          <div className="grid gap-3 lg:grid-cols-[minmax(0,1fr)_220px_240px_auto] lg:items-end">
            <Field id="scheme-search" label="Search catalogue">
              <div className="relative">
                <Search
                  className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
                  aria-hidden="true"
                />
                <Input
                  id="scheme-search"
                  type="search"
                  placeholder="Scheme name, code or theme"
                  value={searchInput}
                  onChange={(event) => setSearchInput(event.target.value)}
                  className="pl-9"
                />
              </div>
            </Field>

            <Field id="scheme-level" label="Government level">
              <Select
                id="scheme-level"
                value={level}
                onChange={(event) => updateParam('level', event.target.value)}
              >
                <option value="">All levels</option>
                {(Object.keys(SCHEME_LEVEL_LABELS) as SchemeLevel[]).map(
                  (value) => (
                    <option key={value} value={value}>
                      {SCHEME_LEVEL_LABELS[value]}
                    </option>
                  ),
                )}
              </Select>
            </Field>

            <Field id="scheme-category" label="Category">
              <Select
                id="scheme-category"
                value={category}
                onChange={(event) => updateParam('category', event.target.value)}
                disabled={!data}
              >
                <option value="">All categories</option>
                {data?.categories.map((item) => (
                  <option key={item.id} value={item.code}>
                    {item.name}
                  </option>
                ))}
              </Select>
            </Field>

            <Button
              type="button"
              variant="outline"
              onClick={clearFilters}
              disabled={!hasFilters}
            >
              <X aria-hidden="true" />
              Clear
            </Button>
          </div>

          {hasFilters ? (
            <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
              <Filter className="size-3.5" aria-hidden="true" />
              {search ? <Badge variant="secondary">Search: {search}</Badge> : null}
              {level ? (
                <Badge variant="secondary">{SCHEME_LEVEL_LABELS[level]}</Badge>
              ) : null}
              {category ? (
                <Badge variant="secondary">
                  {data?.categories.find((item) => item.code === category)?.name ??
                    category}
                </Badge>
              ) : null}
            </div>
          ) : null}
        </CardContent>
      </Card>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Compass className="size-4 text-muted-foreground" aria-hidden="true" />
          <p className="text-sm font-semibold">
            {data ? `${data.schemes.total} verified schemes` : 'Verified schemes'}
          </p>
        </div>
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <GitCompareArrows className="size-3.5" aria-hidden="true" />
          {selected.length}/{maxSchemes} selected for comparison
        </div>
      </div>

      {status === 'loading' && !data ? (
        <LoadingState label="Loading verified scheme catalogue" rows={4} />
      ) : null}

      {status === 'error' ? (
        <ErrorState
          message={error?.message ?? 'The scheme catalogue could not be loaded.'}
          onRetry={reload}
        />
      ) : null}

      {data && data.schemes.items.length === 0 ? (
        <EmptyState
          icon={Layers3}
          title="No verified schemes match these filters"
          description="The catalogue only returns current effective versions. Clear the filters or check that the catalogue has been seeded with verified records."
          action={
            <Button type="button" variant="outline" onClick={clearFilters}>
              <X aria-hidden="true" />
              Clear filters
            </Button>
          }
        />
      ) : null}

      {data && data.schemes.items.length > 0 ? (
        <>
          <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3" aria-label="Verified schemes">
            {data.schemes.items.map((scheme) => {
              const inComparison = isSelected(scheme.id)
              return (
                <li key={scheme.id}>
                  <Card className="flex h-full flex-col">
                    <CardHeader className="pb-4">
                      <div className="flex flex-wrap items-center gap-2">
                        <SchemeLevelBadge level={scheme.scheme_level} />
                        <VerificationBadge
                          status={scheme.version.verification_status}
                        />
                        {scheme.version.is_synthetic ? (
                          <Badge variant="warning">Synthetic data</Badge>
                        ) : null}
                      </div>
                      <p className="pt-3 font-mono text-[11px] text-muted-foreground">
                        {scheme.code}
                      </p>
                      <CardTitle className="text-xl leading-snug">
                        <Link
                          to={withProject(`/schemes/${scheme.id}`)}
                          className="underline-offset-4 hover:text-primary hover:underline"
                        >
                          {scheme.name}
                        </Link>
                      </CardTitle>
                      <CardDescription>
                        {scheme.theme
                          ? scheme.theme
                          : 'No theme recorded for this verified version.'}
                      </CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-3 pt-0">
                      {scheme.categories.length > 0 ? (
                        <div className="flex flex-wrap gap-1.5">
                          {scheme.categories.map((item) => (
                            <Badge key={item.id} variant="outline">
                              {item.name}
                            </Badge>
                          ))}
                        </div>
                      ) : (
                        <p className="text-xs text-muted-foreground">
                          No categories recorded.
                        </p>
                      )}
                      <dl className="grid grid-cols-2 gap-2 text-xs">
                        <div className="rounded-md border bg-background p-2">
                          <dt className="text-muted-foreground">Version</dt>
                          <dd className="mt-0.5 font-semibold">
                            v{scheme.version.version_no}
                          </dd>
                        </div>
                        <div className="rounded-md border bg-background p-2">
                          <dt className="text-muted-foreground">Effective from</dt>
                          <dd className="mt-0.5 font-semibold">
                            {formatDate(scheme.version.effective_from)}
                          </dd>
                        </div>
                      </dl>
                      {scheme.version.source ? (
                        <p className="line-clamp-2 text-xs leading-relaxed text-muted-foreground">
                          Source: {scheme.version.source.title}
                        </p>
                      ) : (
                        <p className="text-xs font-medium text-warning">
                          No source record attached to this version.
                        </p>
                      )}
                    </CardContent>
                    <CardFooter className="mt-auto flex flex-wrap gap-2 border-t pt-4">
                      <Button asChild variant="outline" size="sm">
                        <Link to={withProject(`/schemes/${scheme.id}`)}>
                          View details
                          <ArrowRight aria-hidden="true" />
                        </Link>
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant={inComparison ? 'secondary' : 'default'}
                        onClick={() => handleToggle(scheme)}
                      >
                        {inComparison ? (
                          <>
                            <Check aria-hidden="true" />
                            Selected
                          </>
                        ) : (
                          <>
                            <Plus aria-hidden="true" />
                            Compare
                          </>
                        )}
                      </Button>
                    </CardFooter>
                  </Card>
                </li>
              )
            })}
          </ul>

          <Pagination
            page={data.schemes.page}
            pages={data.schemes.pages}
            total={data.schemes.total}
            onPageChange={(nextPage) => updateParam('page', String(nextPage))}
            disabled={status === 'loading'}
          />
        </>
      ) : null}

      {data?.schemes.items.some((scheme) => scheme.version.is_synthetic) ? (
        <Alert variant="warning" title="Synthetic development records are visible">
          At least one displayed scheme version is labelled synthetic by its
          source record. It is not official government guidance and must not be
          used for a real administrative decision.
        </Alert>
      ) : null}
    </div>
  )
}
