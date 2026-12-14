import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { CompliancePage } from '@/pages/CompliancePage'
import { getMe } from '@/services/api/auth'
import { listAssessments, runAssessment } from '@/services/api/compliance'
import {
  listProjectDocuments,
  listProjectFacts,
} from '@/services/api/documents'
import { getProject } from '@/services/api/projects'
import { listSchemes } from '@/services/api/schemes'
import {
  assessment,
  districtOfficer,
  project,
  projectDocument,
} from '@/test/fixtures'
import { renderRoute } from '@/test/render'
import type { SchemeListItem } from '@/types/schemes'

vi.mock('@/services/api/session', () => ({
  getAccessToken: vi.fn(() => 'test-token'),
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

vi.mock('@/services/api/documents', () => ({
  listProjectDocuments: vi.fn(),
  uploadProjectDocument: vi.fn(),
  deleteProjectDocument: vi.fn(),
  downloadProjectDocument: vi.fn(),
  extractDocument: vi.fn(),
  listProjectFacts: vi.fn(),
  reviewFact: vi.fn(),
}))

vi.mock('@/services/api/schemes', () => ({
  listSchemes: vi.fn(),
  getScheme: vi.fn(),
  listCategories: vi.fn(),
}))

const mockedGetMe = vi.mocked(getMe)
const mockedGetProject = vi.mocked(getProject)
const mockedListAssessments = vi.mocked(listAssessments)
const mockedRunAssessment = vi.mocked(runAssessment)
const mockedListDocuments = vi.mocked(listProjectDocuments)
const mockedListFacts = vi.mocked(listProjectFacts)
const mockedListSchemes = vi.mocked(listSchemes)

const scheme: SchemeListItem = {
  id: 'scheme-1',
  code: 'SYN-SKILL-01',
  name: 'Synthetic Rural Skills Support Scheme',
  scheme_level: 'state',
  theme: 'Skill development',
  is_active: true,
  version: {
    id: 'version-2',
    version_no: 2,
    effective_from: '2026-04-01',
    effective_to: null,
    verification_status: 'verified',
    is_synthetic: true,
    source: null,
  },
  categories: [],
}

beforeEach(() => {
  vi.clearAllMocks()
  mockedGetMe.mockResolvedValue(districtOfficer)
  mockedGetProject.mockResolvedValue(project)
  mockedListAssessments.mockResolvedValue({
    items: [],
    total: 0,
    page: 1,
    page_size: 10,
    pages: 0,
  })
  mockedListDocuments.mockResolvedValue([projectDocument])
  mockedListFacts.mockResolvedValue([])
  mockedListSchemes.mockResolvedValue({
    items: [scheme],
    total: 1,
    page: 1,
    page_size: 100,
    pages: 1,
  })
  mockedRunAssessment.mockResolvedValue(assessment)
})

function renderCompliance() {
  return renderRoute(
    [
      {
        path: '/compliance',
        element: <CompliancePage />,
      },
      {
        path: '/compliance/:assessmentId',
        element: <h1>Assessment detail placeholder</h1>,
      },
    ],
    '/compliance?project=project-1',
  )
}

describe('compliance assessment launcher', () => {
  it('runs an assessment against the selected verified scheme version', async () => {
    const user = userEvent.setup()
    renderCompliance()

    const select = await screen.findByLabelText('Scheme')
    await user.selectOptions(select, 'scheme-1')
    expect(
      screen.getByText(/synthetic development data/i),
    ).toBeInTheDocument()

    await user.click(
      screen.getByRole('button', { name: /run assessment/i }),
    )

    await waitFor(() => {
      expect(mockedRunAssessment).toHaveBeenCalledWith({
        project_id: 'project-1',
        scheme_version_id: 'version-2',
      })
    })
    expect(
      await screen.findByRole('heading', {
        name: /assessment detail placeholder/i,
      }),
    ).toBeInTheDocument()
  })
})
