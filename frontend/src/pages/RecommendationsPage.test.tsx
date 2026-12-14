import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { RecommendationsPage } from '@/pages/RecommendationsPage'
import { getMe } from '@/services/api/auth'
import { recommendSchemes } from '@/services/api/planning'
import { getProject } from '@/services/api/projects'
import { districtOfficer, project } from '@/test/fixtures'
import { renderRoute } from '@/test/render'
import type { RecommendResponse } from '@/types/planning'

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

vi.mock('@/services/api/planning', () => ({
  recommendSchemes: vi.fn(),
  analyzeRequirements: vi.fn(),
  compareSchemes: vi.fn(),
  assessConvergence: vi.fn(),
  buildRoadmap: vi.fn(),
}))

const mockedGetMe = vi.mocked(getMe)
const mockedGetProject = vi.mocked(getProject)
const mockedRecommend = vi.mocked(recommendSchemes)

const recommendationResponse: RecommendResponse = {
  run_id: 'run-1',
  status: 'completed',
  analysis: {
    run_id: 'run-1',
    project_id: project.id,
    objective_summary: 'Renovate a rural skills training centre.',
    keywords: ['skills', 'training'],
    constraints: ['District must be covered'],
    profile: {
      project_id: project.id,
      title: project.title,
      objective_text: project.objective_text,
      district: project.district.name,
      block: project.block?.name ?? null,
      panchayat: project.panchayat?.name ?? null,
      department: project.department?.name ?? null,
      estimated_cost: 2500000,
      activities: ['Renovate training hall'],
      objectives: ['Train 120 rural youth'],
      fiscal_year: project.fiscal_year,
      assessment_date: '2026-12-12',
    },
    missing_inputs: [],
    limitations: [],
    model_provider: null,
    model_name: null,
    prompt_version: null,
  },
  recommendations: [
    {
      id: 'recommendation-1',
      run_id: 'run-1',
      scheme_id: 'scheme-1',
      scheme_version_id: 'version-1',
      scheme_code: 'SYN-SKILL-01',
      scheme_name: 'Synthetic Rural Skills Support Scheme',
      scheme_version_no: 2,
      rank: 1,
      relevance_score: 82,
      score_breakdown: [
        {
          criterion: 'activity_match',
          points: 40,
          max_points: 50,
          fraction: 0.8,
          evidence: 'Renovation of training facilities is a permitted activity.',
        },
      ],
      excluded: false,
      exclusion_reason: null,
      explanation: 'Planning aid based on recorded catalogue attributes.',
      effective_from: '2026-04-01',
      effective_to: null,
      verification_status: 'verified',
      is_synthetic: true,
      citations: [
        {
          guideline_document_id: 'guideline-1',
          document_title: 'Synthetic guideline document',
          scheme_id: 'scheme-1',
          scheme_name: 'Synthetic Rural Skills Support Scheme',
          scheme_version_id: 'version-1',
          guideline_version: '2026',
          source_url: null,
          clause_id: 'clause-1',
          clause_no: '4.1',
          page_from: 7,
          page_to: 7,
          section_title: null,
          effective_from: '2026-04-01',
          effective_to: null,
          verification_status: 'verified',
          is_synthetic: true,
          excerpt: 'Training centre renovation is permitted under this scheme.',
        },
      ],
    },
  ],
  limitations: ['Relevance is not eligibility.'],
  retrieval_warnings: [],
  model_provider: null,
  model_name: null,
  prompt_version: null,
}

beforeEach(() => {
  vi.clearAllMocks()
  mockedGetMe.mockResolvedValue(districtOfficer)
  mockedGetProject.mockResolvedValue(project)
  mockedRecommend.mockResolvedValue(recommendationResponse)
})

describe('scheme recommendation workflow', () => {
  it('runs the planning engine and shows cited candidates', async () => {
    const user = userEvent.setup()
    renderRoute(
      [
        {
          path: '/planning/recommendations',
          element: <RecommendationsPage />,
        },
      ],
      '/planning/recommendations?project=project-1',
    )

    await user.click(
      await screen.findByRole('button', { name: /run recommendations/i }),
    )

    await waitFor(() => {
      expect(mockedRecommend).toHaveBeenCalledWith({
        project_id: 'project-1',
        limit: 10,
      })
    })

    expect(
      await screen.findByText('Synthetic Rural Skills Support Scheme'),
    ).toBeInTheDocument()
    expect(screen.getByText('Synthetic test data')).toBeInTheDocument()
    expect(
      screen.getByText(/training centre renovation is permitted/i),
    ).toBeInTheDocument()
    expect(
      screen.getAllByText(/relevance is not eligibility/i).length,
    ).toBeGreaterThan(0)
  })
})
