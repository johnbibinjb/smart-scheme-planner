import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { AssessmentDetailPage } from '@/pages/AssessmentDetailPage'
import { getMe } from '@/services/api/auth'
import {
  generateAssessmentReport,
  getAssessment,
  reviewAssessment,
} from '@/services/api/compliance'
import { listProjectDocuments } from '@/services/api/documents'
import { getProject } from '@/services/api/projects'
import {
  assessment,
  districtOfficer,
  project,
  projectDocument,
} from '@/test/fixtures'
import { renderRoute } from '@/test/render'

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

vi.mock('@/services/api/compliance', () => ({
  listAssessments: vi.fn(),
  getAssessment: vi.fn(),
  runAssessment: vi.fn(),
  reviewAssessment: vi.fn(),
  generateAssessmentReport: vi.fn(),
}))

vi.mock('@/services/api/projects', () => ({
  listProjects: vi.fn(),
  getProject: vi.fn(),
  createProject: vi.fn(),
  updateProject: vi.fn(),
  deleteProject: vi.fn(),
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

const mockedGetAssessment = vi.mocked(getAssessment)
const mockedGetMe = vi.mocked(getMe)
const mockedGetProject = vi.mocked(getProject)
const mockedListProjectDocuments = vi.mocked(listProjectDocuments)
const mockedReviewAssessment = vi.mocked(reviewAssessment)
const mockedGenerateReport = vi.mocked(generateAssessmentReport)

beforeEach(() => {
  vi.clearAllMocks()
  mockedGetMe.mockResolvedValue(districtOfficer)
  mockedGetAssessment.mockResolvedValue(assessment)
  mockedGetProject.mockResolvedValue(project)
  mockedListProjectDocuments.mockResolvedValue([projectDocument])
  mockedReviewAssessment.mockResolvedValue({
    id: 'review-1',
    reviewer_id: districtOfficer.id,
    reviewer_name: districtOfficer.full_name,
    note: 'Land record is being obtained from the tahsildar office.',
    disagrees_with_result: false,
    created_at: '2026-12-12T10:00:00Z',
  })
  mockedGenerateReport.mockResolvedValue({
    id: 'report-1',
    project_id: project.id,
    assessment_run_id: assessment.id,
    report_type: 'compliance_assessment_draft',
    status: 'draft',
    generated_by: districtOfficer.id,
    generated_at: '2026-12-12T10:05:00Z',
    checksum_sha256: 'a'.repeat(64),
    content_snapshot: { assessment_id: assessment.id, results: [] },
  })
})

function renderAssessment() {
  return renderRoute(
    [
      {
        path: '/compliance/:assessmentId',
        element: <AssessmentDetailPage />,
      },
    ],
    '/compliance/assessment-1',
  )
}

describe('compliance result display', () => {
  it('shows PASS, FAIL and PENDING results with citations and missing items', async () => {
    renderAssessment()

    expect(
      await screen.findByRole('heading', {
        name: /assessment · prj-kki-0001/i,
      }),
    ).toBeInTheDocument()

    expect(screen.getByText('Project is located in an eligible district')).toBeInTheDocument()
    expect(
      screen.getByText('State share does not exceed the permitted ceiling'),
    ).toBeInTheDocument()
    expect(screen.getByText('Land record is available')).toBeInTheDocument()

    expect(screen.getByText('dpr-skill-centre.pdf · page 7')).toBeInTheDocument()
    expect(
      screen.getByText(/land record or lease agreement for the training centre site/i),
    ).toBeInTheDocument()
    expect(
      screen.getByText(/upload the land record before resubmitting/i),
    ).toBeInTheDocument()
    expect(
      screen.getByText(/stored explanation · does not change the result/i),
    ).toBeInTheDocument()
    expect(
      await screen.findByRole('button', { name: /generate draft report/i }),
    ).toBeInTheDocument()
  })

  it('filters the stored check list by result status', async () => {
    const user = userEvent.setup()
    renderAssessment()

    await screen.findByText('Project is located in an eligible district')
    await user.click(screen.getByRole('button', { name: /fail/i }))

    expect(
      screen.getByText('State share does not exceed the permitted ceiling'),
    ).toBeInTheDocument()
    expect(
      screen.queryByText('Project is located in an eligible district'),
    ).not.toBeInTheDocument()
    expect(
      screen.queryByText('Land record is available'),
    ).not.toBeInTheDocument()
  })

  it('records an officer review without altering the stored result', async () => {
    const user = userEvent.setup()
    renderAssessment()

    await screen.findByText('Project is located in an eligible district')
    await user.type(
      screen.getByLabelText(/review note/i),
      'Land record is being obtained from the tahsildar office.',
    )
    await user.click(screen.getByRole('button', { name: /record review/i }))

    await waitFor(() => {
      expect(mockedReviewAssessment).toHaveBeenCalledWith('assessment-1', {
        note: 'Land record is being obtained from the tahsildar office.',
        disagrees_with_result: false,
      })
    })
    expect(mockedGetAssessment).toHaveBeenCalledTimes(2)
  })

  it('generates an immutable draft report with a checksum', async () => {
    const user = userEvent.setup()
    renderAssessment()

    await user.click(
      await screen.findByRole('button', { name: /generate draft report/i }),
    )

    await waitFor(() => {
      expect(mockedGenerateReport).toHaveBeenCalledWith('assessment-1')
    })
    expect(
      await screen.findByText(/a{64}/i),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: /download json snapshot/i }),
    ).toBeInTheDocument()
  })
})
