import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { getMe } from '@/services/api/auth'
import { listProjectDocuments } from '@/services/api/documents'
import { createProject, getProject } from '@/services/api/projects'
import { getReferenceData } from '@/services/api/reference'
import { getAccessToken } from '@/services/api/session'
import { districtOfficer, project } from '@/test/fixtures'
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

vi.mock('@/services/api/reference', () => ({
  getReferenceData: vi.fn(),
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
}))

vi.mock('@/services/api/compliance', () => ({
  listAssessments: vi.fn(),
  getAssessment: vi.fn(),
  runAssessment: vi.fn(),
  generateAssessmentReport: vi.fn(),
}))

vi.mock('@/services/api/schemes', () => ({
  listSchemes: vi.fn(),
  getScheme: vi.fn(),
  listSchemeCategories: vi.fn(),
}))

const mockedGetAccessToken = vi.mocked(getAccessToken)
const mockedGetMe = vi.mocked(getMe)
const mockedGetReferenceData = vi.mocked(getReferenceData)
const mockedCreateProject = vi.mocked(createProject)
const mockedGetProject = vi.mocked(getProject)
const mockedListProjectDocuments = vi.mocked(listProjectDocuments)

beforeEach(() => {
  vi.clearAllMocks()
  window.sessionStorage.clear()
  mockedGetAccessToken.mockReturnValue('officer-token')
  mockedGetMe.mockResolvedValue(districtOfficer)
  mockedGetReferenceData.mockResolvedValue({
    districts: [
      {
        id: 'district-1',
        code: 'KKI',
        name: 'Kanniyakumari',
        state_code: 'TN',
        blocks: [
          {
            id: 'block-1',
            code: 'KKI-01',
            name: 'Agastheeswaram',
            panchayats: [
              {
                id: 'panchayat-1',
                code: 'KKI-01-001',
                name: 'Nagercoil',
                village_type: 'town',
              },
            ],
          },
        ],
      },
    ],
    departments: [
      {
        id: 'dept-1',
        code: 'DRDA',
        name: 'Rural Development and Panchayat Raj',
        govt_level: 'state',
      },
    ],
  })
  mockedCreateProject.mockResolvedValue(project)
  mockedGetProject.mockResolvedValue(project)
  mockedListProjectDocuments.mockResolvedValue([])
})

describe('project form', () => {
  it('blocks submission and shows field errors when required data is missing', async () => {
    const user = userEvent.setup()
    renderApp(['/projects/new'])

    await screen.findByRole('heading', {
      name: /create a development project/i,
    })
    await screen.findByLabelText(/project title/i)
    await user.click(screen.getByRole('button', { name: /create project/i }))

    expect(
      await screen.findByText(
        'Enter a project title of at least 3 characters.',
      ),
    ).toBeInTheDocument()
    expect(
      screen.getByText('Select the district where the project is located.'),
    ).toBeInTheDocument()
    expect(mockedCreateProject).not.toHaveBeenCalled()
  })

  it('submits the supported backend project contract', async () => {
    const user = userEvent.setup()
    renderApp(['/projects/new'])

    await screen.findByRole('heading', {
      name: /create a development project/i,
    })
    await screen.findByLabelText(/project title/i)

    await user.type(
      screen.getByLabelText(/project title/i),
      'Skill training centre renovation',
    )
    await user.selectOptions(screen.getByLabelText(/^district/i), 'district-1')
    await user.selectOptions(
      screen.getByLabelText('Block'),
      'block-1',
    )
    await user.type(screen.getByLabelText(/estimated cost/i), '2500000')

    await user.click(screen.getByRole('button', { name: /create project/i }))

    await waitFor(() => {
      expect(mockedCreateProject).toHaveBeenCalledTimes(1)
    })
    const payload = mockedCreateProject.mock.calls[0][0]
    expect(payload.title).toBe('Skill training centre renovation')
    expect(payload.district_id).toBe('district-1')
    expect(await screen.findByText('Project created')).toBeInTheDocument()
    await waitFor(() => {
      expect(mockedGetProject).toHaveBeenCalledWith(project.id, expect.anything())
    })
  })
})
