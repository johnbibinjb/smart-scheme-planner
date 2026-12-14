import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { SchemeDiscoveryPage } from '@/pages/SchemeDiscoveryPage'
import { listSchemeCategories, listSchemes } from '@/services/api/schemes'
import { page, scheme } from '@/test/fixtures'
import { renderRoute } from '@/test/render'

vi.mock('@/services/api/schemes', () => ({
  listSchemes: vi.fn(),
  getScheme: vi.fn(),
  listSchemeCategories: vi.fn(),
}))

vi.mock('@/services/api/projects', () => ({
  getProject: vi.fn(),
  listProjects: vi.fn(),
  createProject: vi.fn(),
  updateProject: vi.fn(),
  deleteProject: vi.fn(),
}))

const mockedListSchemes = vi.mocked(listSchemes)
const mockedListSchemeCategories = vi.mocked(listSchemeCategories)

beforeEach(() => {
  vi.clearAllMocks()
  window.sessionStorage.clear()
  mockedListSchemes.mockResolvedValue(page([scheme], 1))
  mockedListSchemeCategories.mockResolvedValue(scheme.categories)
})

function renderDiscovery() {
  return renderRoute(
    [{ path: '/schemes', element: <SchemeDiscoveryPage /> }],
    '/schemes',
  )
}

describe('scheme discovery', () => {
  it('loads verified schemes and supports comparison selection', async () => {
    const user = userEvent.setup()
    renderDiscovery()

    expect(
      await screen.findByRole('heading', { name: /scheme discovery/i }),
    ).toBeInTheDocument()
    expect(await screen.findByText(scheme.name)).toBeInTheDocument()
    expect(
      screen.getByText(new RegExp(scheme.version.source!.title)),
    ).toBeInTheDocument()
    expect(screen.getByText('Synthetic data')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /^compare$/i }))

    expect(
      await screen.findByText(`${scheme.code} added to comparison`),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: /selected/i }),
    ).toBeInTheDocument()
    expect(screen.getByText(/1\/5 selected for comparison/i)).toBeInTheDocument()
  })

  it('applies the catalogue category filter through the API', async () => {
    const user = userEvent.setup()
    renderDiscovery()

    await screen.findByText(scheme.name)
    await user.selectOptions(screen.getByLabelText('Category'), 'skill')

    await waitFor(() => {
      expect(mockedListSchemes).toHaveBeenCalledWith(
        expect.objectContaining({ category: 'skill' }),
        expect.anything(),
      )
    })
  })
})
