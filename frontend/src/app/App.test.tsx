import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { getMe, login } from '@/services/api/auth'
import { listAssessments } from '@/services/api/compliance'
import { listProjects } from '@/services/api/projects'
import { listSchemeCategories, listSchemes } from '@/services/api/schemes'
import { getAccessToken } from '@/services/api/session'
import { getHealth } from '@/services/health'
import {
  assessmentSummary,
  auditor,
  districtOfficer,
  page,
  project,
  scheme,
} from '@/test/fixtures'
import { renderApp } from '@/test/render'

vi.mock('@/services/api/session', () => ({
  getAccessToken: vi.fn(),
  setAccessToken: vi.fn(),
  clearSessionToken: vi.fn(),
  onTokenChange: vi.fn(() => () => undefined),
}))

vi.mock('@/services/api/auth', () => ({
  login: vi.fn(),
  getMe: vi.fn(),
  logout: vi.fn(),
}))

vi.mock('@/services/api/projects', () => ({
  listProjects: vi.fn(),
  getProject: vi.fn(),
  createProject: vi.fn(),
  updateProject: vi.fn(),
  deleteProject: vi.fn(),
}))

vi.mock('@/services/api/compliance', () => ({
  listAssessments: vi.fn(),
  getAssessment: vi.fn(),
  runAssessment: vi.fn(),
  reviewAssessment: vi.fn(),
  generateAssessmentReport: vi.fn(),
}))

vi.mock('@/services/api/schemes', () => ({
  listSchemes: vi.fn(),
  getScheme: vi.fn(),
  listSchemeCategories: vi.fn(),
}))

vi.mock('@/services/api/documents', () => ({
  listProjectDocuments: vi.fn().mockResolvedValue([]),
  uploadProjectDocument: vi.fn(),
  deleteProjectDocument: vi.fn(),
  downloadProjectDocument: vi.fn(),
  extractDocument: vi.fn(),
  listProjectFacts: vi.fn().mockResolvedValue([]),
  reviewFact: vi.fn(),
}))

vi.mock('@/services/health', () => ({
  getHealth: vi.fn(),
  describeApiError: vi.fn(() => 'API unavailable for test'),
}))

const mockedGetAccessToken = vi.mocked(getAccessToken)
const mockedGetMe = vi.mocked(getMe)
const mockedLogin = vi.mocked(login)
const mockedListProjects = vi.mocked(listProjects)
const mockedListAssessments = vi.mocked(listAssessments)
const mockedListSchemes = vi.mocked(listSchemes)
const mockedListSchemeCategories = vi.mocked(listSchemeCategories)
const mockedGetHealth = vi.mocked(getHealth)

beforeEach(() => {
  vi.clearAllMocks()
  window.sessionStorage.clear()
  mockedGetAccessToken.mockReturnValue(null)
  mockedGetHealth.mockResolvedValue({
    status: 'ok',
    service: 'schemewise-api',
    version: '0.1.0',
    environment: 'test',
  })
  mockedListProjects.mockImplementation((params = {}) => {
    const counts: Record<string, number> = {
      draft: 5,
      planning: 9,
      compliance_review: 4,
      roadmap_ready: 2,
      archived: 7,
    }
    if (params.status) {
      return Promise.resolve(page([], counts[params.status] ?? 0))
    }
    return Promise.resolve(page([project], 27))
  })
  mockedListAssessments.mockImplementation((params = {}) => {
    if (params.status === 'queued') return Promise.resolve(page([], 2))
    if (params.status === 'running') return Promise.resolve(page([], 1))
    if (params.status === 'needs_review') return Promise.resolve(page([], 3))
    return Promise.resolve(page([assessmentSummary], 1))
  })
  mockedListSchemes.mockResolvedValue(page([], 12))
  mockedListSchemeCategories.mockResolvedValue(scheme.categories)
})

describe('authentication and protected routing', () => {
  it('redirects an unauthenticated visitor to the login page', async () => {
    renderApp(['/'])

    expect(
      await screen.findByRole('heading', {
        name: /sign in to schemewise ai/i,
      }),
    ).toBeInTheDocument()
    expect(
      screen.queryByRole('heading', { level: 1, name: /dashboard/i }),
    ).not.toBeInTheDocument()
  })

  it('validates empty login credentials before calling the API', async () => {
    const user = userEvent.setup()
    renderApp(['/login'])

    await user.click(screen.getByRole('button', { name: /^sign in$/i }))

    expect(
      await screen.findByText('Enter your official email address.'),
    ).toBeInTheDocument()
    expect(screen.getByText('Enter your password.')).toBeInTheDocument()
    expect(mockedLogin).not.toHaveBeenCalled()
  })

  it('signs in and loads the dashboard from the real API layer', async () => {
    const user = userEvent.setup()
    mockedLogin.mockResolvedValue({
      access_token: 'token-1',
      refresh_token: null,
      token_type: 'bearer',
      expires_in: 3600,
      user: districtOfficer,
    })
    renderApp(['/login'])

    await user.type(
      screen.getByLabelText(/official email/i),
      districtOfficer.email,
    )
    await user.type(
      screen.getByLabelText(/^password/i),
      'correct-horse-battery',
    )
    await user.click(screen.getByRole('button', { name: /^sign in$/i }))

    expect(
      await screen.findByRole('heading', { level: 1, name: /^dashboard$/i }),
    ).toBeInTheDocument()
    expect(mockedListProjects).toHaveBeenCalled()
    expect(mockedListAssessments).toHaveBeenCalled()
    expect(mockedListSchemes).toHaveBeenCalled()
    expect(
      (await screen.findAllByText('Skill training centre renovation')).length,
    ).toBeGreaterThan(0)
    expect(screen.getByText(/pending assessments/i)).toBeInTheDocument()
  })

  it('denies a route the signed-in role cannot use', async () => {
    mockedGetAccessToken.mockReturnValue('auditor-token')
    mockedGetMe.mockResolvedValue(auditor)

    renderApp(['/projects/new'])

    expect(
      await screen.findByRole('heading', {
        name: /your role cannot open this workspace/i,
      }),
    ).toBeInTheDocument()
    expect(screen.getByText(/read-only role/i)).toBeInTheDocument()
  })

  it('renders a dashboard for an authenticated officer at an unknown route', async () => {
    mockedGetAccessToken.mockReturnValue('officer-token')
    mockedGetMe.mockResolvedValue(districtOfficer)

    renderApp(['/does-not-exist'])

    expect(
      await screen.findByRole('heading', {
        name: /this workspace route does not exist/i,
      }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('link', { name: /return to dashboard/i }),
    ).toBeInTheDocument()
  })

  it('opens and closes the mobile navigation', async () => {
    const user = userEvent.setup()
    mockedGetAccessToken.mockReturnValue('officer-token')
    mockedGetMe.mockResolvedValue(districtOfficer)

    renderApp(['/'])

    await screen.findByRole('heading', { level: 1, name: /^dashboard$/i })
    await user.click(screen.getByRole('button', { name: /open navigation/i }))

    expect(screen.getByText('Workspace navigation')).toBeInTheDocument()
    expect(screen.getAllByText('Scheme Discovery').length).toBeGreaterThan(0)

    await user.click(screen.getByRole('button', { name: /close navigation/i }))
    await waitFor(() => {
      expect(screen.queryByText('Workspace navigation')).not.toBeInTheDocument()
    })
  })
})
