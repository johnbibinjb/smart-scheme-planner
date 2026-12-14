import {
  Filter,
  FolderKanban,
  Plus,
  Search,
  SlidersHorizontal,
  X,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
import { PageHeader } from '@/components/common/PageHeader'
import { Pagination } from '@/components/common/Pagination'
import { ProjectStatusBadge } from '@/components/common/StatusBadges'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Field, Input, Select } from '@/components/ui/form'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { useAuth } from '@/contexts/AuthContext'
import { useAsyncData, useDebouncedValue } from '@/hooks/useAsyncData'
import {
  formatCurrency,
  formatDate,
  formatNumber,
  PROJECT_STATUS_LABELS,
} from '@/lib/format'
import { listProjects } from '@/services/api/projects'
import type { Project, ProjectStatus } from '@/types/projects'

const SORT_OPTIONS = [
  { value: 'updated_at_desc', label: 'Recently updated' },
  { value: 'created_at_desc', label: 'Recently created' },
  { value: 'title_asc', label: 'Title A–Z' },
  { value: 'status_asc', label: 'Status' },
] as const

function parseSort(value: string): {
  sort: 'updated_at' | 'created_at' | 'title' | 'status'
  order: 'asc' | 'desc'
} {
  if (value === 'created_at_desc') return { sort: 'created_at', order: 'desc' }
  if (value === 'title_asc') return { sort: 'title', order: 'asc' }
  if (value === 'status_asc') return { sort: 'status', order: 'asc' }
  return { sort: 'updated_at', order: 'desc' }
}

function projectLocation(project: Project): string {
  return [project.panchayat?.name, project.block?.name, project.district.name]
    .filter(Boolean)
    .join(', ')
}

export function ProjectsPage() {
  const { hasCapability, user } = useAuth()
  const [params, setParams] = useSearchParams()

  const page = Math.max(1, Number(params.get('page') ?? '1') || 1)
  const status = (params.get('status') ?? '') as ProjectStatus | ''
  const search = params.get('search') ?? ''
  const sortValue = params.get('sort') ?? 'updated_at_desc'
  const { sort, order } = parseSort(sortValue)

  const [searchInput, setSearchInput] = useState(search)
  const debouncedSearch = useDebouncedValue(searchInput, 350)

  useEffect(() => {
    const nextSearch = debouncedSearch.trim()
    if (nextSearch === search) return
    const next = new URLSearchParams(params)
    if (nextSearch) next.set('search', nextSearch)
    else next.delete('search')
    next.delete('page')
    setParams(next, { replace: true })
    // Only the debounced value should trigger a URL write.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedSearch])

  useEffect(() => {
    setSearchInput(search)
  }, [search])

  const { status: loadStatus, data, error, reload } = useAsyncData(
    (signal) =>
      listProjects(
        {
          page,
          page_size: 20,
          search: search || undefined,
          status: status || undefined,
          sort,
          order,
        },
        signal,
      ),
    [page, status, search, sort, order],
  )

  const hasFilters = Boolean(search || status)
  const canWrite = hasCapability('projects:write')
  const readOnly = user ? !canWrite : false

  const updateParam = (key: string, value: string) => {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    if (key !== 'page') next.delete('page')
    setParams(next, { replace: true })
  }

  const clearFilters = () => {
    setSearchInput('')
    const next = new URLSearchParams(params)
    next.delete('search')
    next.delete('status')
    next.delete('page')
    setParams(next, { replace: true })
  }

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <PageHeader
        eyebrow="Projects"
        title="Development projects"
        description="Create and maintain the project record that scheme discovery and compliance checks will reference. Listing is always filtered by your authorized geographic scope."
        actions={
          canWrite ? (
            <Button asChild>
              <Link to="/projects/new">
                <Plus aria-hidden="true" />
                New project
              </Link>
            </Button>
          ) : (
            <Badge variant="outline">Read-only role</Badge>
          )
        }
      />

      {readOnly ? (
        <p className="rounded-lg border border-info/20 bg-info/5 px-4 py-3 text-xs leading-relaxed text-muted-foreground">
          Your role can read project records and supporting evidence but cannot
          create or change them. The backend enforces the same rule.
        </p>
      ) : null}

      <Card>
        <CardContent className="p-4">
          <div className="grid gap-3 lg:grid-cols-[minmax(0,1fr)_200px_210px_auto] lg:items-end">
            <Field id="project-search" label="Search">
              <div className="relative">
                <Search
                  className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
                  aria-hidden="true"
                />
                <Input
                  id="project-search"
                  type="search"
                  placeholder="Title or project code"
                  value={searchInput}
                  onChange={(event) => setSearchInput(event.target.value)}
                  className="pl-9"
                />
              </div>
            </Field>

            <Field id="project-status-filter" label="Status">
              <Select
                id="project-status-filter"
                value={status}
                onChange={(event) => updateParam('status', event.target.value)}
              >
                <option value="">All statuses</option>
                {(Object.keys(PROJECT_STATUS_LABELS) as ProjectStatus[]).map(
                  (value) => (
                    <option key={value} value={value}>
                      {PROJECT_STATUS_LABELS[value]}
                    </option>
                  ),
                )}
              </Select>
            </Field>

            <Field id="project-sort" label="Sort order">
              <Select
                id="project-sort"
                value={sortValue}
                onChange={(event) => updateParam('sort', event.target.value)}
              >
                {SORT_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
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
              <span>Active filters:</span>
              {search ? <Badge variant="secondary">Search: {search}</Badge> : null}
              {status ? (
                <Badge variant="secondary">
                  {PROJECT_STATUS_LABELS[status]}
                </Badge>
              ) : null}
            </div>
          ) : null}
        </CardContent>
      </Card>

      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <FolderKanban className="size-4 text-muted-foreground" aria-hidden="true" />
          <p className="text-sm font-semibold">
            {data ? `${formatNumber(data.total)} projects` : 'Projects'}
          </p>
        </div>
        <p className="hidden items-center gap-1.5 text-xs text-muted-foreground sm:flex">
          <SlidersHorizontal className="size-3.5" aria-hidden="true" />
          Page size 20
        </p>
      </div>

      {loadStatus === 'loading' && !data ? (
        <LoadingState label="Loading projects" rows={5} />
      ) : null}

      {loadStatus === 'error' ? (
        <ErrorState
          message={error?.message ?? 'The project list could not be loaded.'}
          onRetry={reload}
        />
      ) : null}

      {data && data.items.length === 0 ? (
        <EmptyState
          icon={FolderKanban}
          title={hasFilters ? 'No projects match these filters' : 'No projects yet'}
          description={
            hasFilters
              ? 'Clear the search and status filters to see all projects in your scope.'
              : 'Create the first development project to begin scheme planning and compliance review.'
          }
          action={
            hasFilters ? (
              <Button type="button" variant="outline" onClick={clearFilters}>
                <X aria-hidden="true" />
                Clear filters
              </Button>
            ) : canWrite ? (
              <Button asChild>
                <Link to="/projects/new">
                  <Plus aria-hidden="true" />
                  Create project
                </Link>
              </Button>
            ) : null
          }
        />
      ) : null}

      {data && data.items.length > 0 ? (
        <>
          <Table aria-label="Projects">
            <TableHeader>
              <TableRow>
                <TableHead>Project</TableHead>
                <TableHead className="hidden lg:table-cell">Location</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="hidden md:table-cell">Estimated cost</TableHead>
                <TableHead className="hidden xl:table-cell">Documents</TableHead>
                <TableHead className="hidden sm:table-cell">Updated</TableHead>
                <TableHead className="text-right">Open</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.items.map((project) => (
                <TableRow key={project.id}>
                  <TableCell>
                    <Link
                      to={`/projects/${project.id}`}
                      className="font-semibold text-foreground underline-offset-4 hover:text-primary hover:underline"
                    >
                      {project.title}
                    </Link>
                    <p className="mt-0.5 font-mono text-[11px] text-muted-foreground">
                      {project.code}
                    </p>
                  </TableCell>
                  <TableCell className="hidden max-w-[260px] truncate lg:table-cell">
                    {projectLocation(project)}
                  </TableCell>
                  <TableCell>
                    <ProjectStatusBadge status={project.status} />
                  </TableCell>
                  <TableCell className="hidden whitespace-nowrap md:table-cell">
                    {formatCurrency(project.estimated_cost)}
                  </TableCell>
                  <TableCell className="hidden xl:table-cell">
                    {formatNumber(project.documents_count)}
                  </TableCell>
                  <TableCell className="hidden whitespace-nowrap text-xs text-muted-foreground sm:table-cell">
                    {formatDate(project.updated_at)}
                  </TableCell>
                  <TableCell className="text-right">
                    <Button asChild variant="ghost" size="sm">
                      <Link to={`/projects/${project.id}`}>View</Link>
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>

          <Pagination
            page={data.page}
            pages={data.pages}
            total={data.total}
            onPageChange={(nextPage) => updateParam('page', String(nextPage))}
            disabled={loadStatus === 'loading'}
          />
        </>
      ) : null}
    </div>
  )
}
