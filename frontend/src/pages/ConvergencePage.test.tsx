import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ConvergencePage } from '@/pages/ConvergencePage'
import { getMe } from '@/services/api/auth'
import { assessConvergence, buildRoadmap } from '@/services/api/planning'
import { districtOfficer } from '@/test/fixtures'
import { renderRoute } from '@/test/render'
import type { ConvergenceResponse, RoadmapResponse } from '@/types/planning'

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

vi.mock('@/services/api/planning', () => ({
  recommendSchemes: vi.fn(),
  analyzeRequirements: vi.fn(),
  compareSchemes: vi.fn(),
  assessConvergence: vi.fn(),
  buildRoadmap: vi.fn(),
}))

const mockedGetMe = vi.mocked(getMe)
const mockedAssessConvergence = vi.mocked(assessConvergence)
const mockedBuildRoadmap = vi.mocked(buildRoadmap)

const convergenceResponse: ConvergenceResponse = {
  assessment_id: 'convergence-1',
  project_id: 'project-1',
  scheme_version_a_id: 'version-1',
  scheme_version_b_id: 'version-2',
  scheme_code_a: 'SYN-SKILL-01',
  scheme_name_a: 'Synthetic Rural Skills Support Scheme',
  scheme_code_b: 'SYN-SKILL-02',
  scheme_name_b: 'Synthetic District Infrastructure Scheme',
  outcome: 'restricted',
  rationale:
    'A verified convergence rule permits the combination subject to a combined ceiling.',
  conditions_text: 'Combined assistance must not exceed 90% of the project cost.',
  max_combined_pct: 90,
  convergence_rule_id: 'convergence-rule-1',
  citation: {
    guideline_document_id: 'guideline-1',
    document_title: 'Synthetic convergence guideline',
    scheme_id: 'scheme-1',
    scheme_name: 'Synthetic Rural Skills Support Scheme',
    scheme_version_id: 'version-1',
    guideline_version: '2026',
    source_url: null,
    clause_id: 'clause-9',
    clause_no: '9.2',
    page_from: 12,
    page_to: 12,
    section_title: null,
    effective_from: '2026-04-01',
    effective_to: null,
    verification_status: 'verified',
    is_synthetic: true,
    excerpt: 'Convergence is permitted up to a combined ceiling of 90 percent.',
  },
  limitations: ['Human review remains required for the funding split.'],
  review_required: true,
}

const roadmapResponse: RoadmapResponse = {
  roadmap_id: 'roadmap-1',
  project_id: 'project-1',
  version: 1,
  status: 'draft',
  blocked: false,
  created_at: '2026-12-12T09:00:00Z',
  stages: [
    {
      id: 'stage-1',
      sequence: 1,
      stage: 'administrative_approval',
      title: 'Obtain administrative approval',
      description: 'Submit the DPR to the competent authority.',
      authority_name: 'Synthetic District Authority',
      clause_id: 'clause-9',
      target_days: 30,
      status: 'pending',
      depends_on_stage_id: null,
    },
  ],
  limitations: ['Durations are indicative targets, not statutory timelines.'],
}

beforeEach(() => {
  vi.clearAllMocks()
  mockedGetMe.mockResolvedValue(districtOfficer)
  mockedAssessConvergence.mockResolvedValue(convergenceResponse)
  mockedBuildRoadmap.mockResolvedValue(roadmapResponse)
  window.sessionStorage.setItem(
    'schemewise.comparison',
    JSON.stringify([
      {
        id: 'scheme-1',
        versionId: 'version-1',
        code: 'SYN-SKILL-01',
        name: 'Synthetic Rural Skills Support Scheme',
        schemeLevel: 'state',
      },
      {
        id: 'scheme-2',
        versionId: 'version-2',
        code: 'SYN-SKILL-02',
        name: 'Synthetic District Infrastructure Scheme',
        schemeLevel: 'state',
      },
    ]),
  )
})

function renderConvergence() {
  return renderRoute(
    [
      {
        path: '/planning/convergence',
        element: <ConvergencePage />,
      },
    ],
    '/planning/convergence?project=project-1',
  )
}

describe('convergence and roadmap workflow', () => {
  it('assesses a scheme pair and renders the cited outcome', async () => {
    const user = userEvent.setup()
    renderConvergence()

    await user.click(
      await screen.findByRole('button', { name: /assess convergence/i }),
    )

    await waitFor(() => {
      expect(mockedAssessConvergence).toHaveBeenCalledWith({
        project_id: 'project-1',
        scheme_version_ids: ['version-1', 'version-2'],
        conditions_confirmed: false,
      })
    })

    expect(
      await screen.findByText(/restricted — conditions apply/i),
    ).toBeInTheDocument()
    expect(screen.getByText(/human review required/i)).toBeInTheDocument()
    expect(
      screen.getByText(/combined assistance must not exceed 90%/i),
    ).toBeInTheDocument()
    expect(
      screen.getByText(/convergence is permitted up to a combined ceiling/i),
    ).toBeInTheDocument()
    expect(screen.getByText(/synthetic document/i)).toBeInTheDocument()
  })

  it('builds a draft roadmap from recorded stages', async () => {
    const user = userEvent.setup()
    renderConvergence()

    await user.click(
      await screen.findByRole('button', { name: /build draft roadmap/i }),
    )

    await waitFor(() => {
      expect(mockedBuildRoadmap).toHaveBeenCalledWith({
        project_id: 'project-1',
        scheme_version_ids: ['version-1', 'version-2'],
      })
    })

    expect(
      await screen.findByText('Obtain administrative approval'),
    ).toBeInTheDocument()
    expect(
      screen.getByText(/durations are indicative targets/i),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('link', { name: /start compliance review/i }),
    ).toHaveAttribute('href', '/compliance?project=project-1')
  })
})
