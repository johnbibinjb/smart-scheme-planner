import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { DocumentsPanel } from '@/features/documents/DocumentsPanel'
import {
  listProjectDocuments,
  uploadProjectDocument,
} from '@/services/api/documents'
import { projectDocument } from '@/test/fixtures'
import { renderRoute } from '@/test/render'

vi.mock('@/services/api/documents', () => ({
  listProjectDocuments: vi.fn(),
  uploadProjectDocument: vi.fn(),
  deleteProjectDocument: vi.fn(),
  downloadProjectDocument: vi.fn(),
  extractDocument: vi.fn(),
  listProjectFacts: vi.fn(),
  reviewFact: vi.fn(),
}))

const mockedListProjectDocuments = vi.mocked(listProjectDocuments)
const mockedUploadProjectDocument = vi.mocked(uploadProjectDocument)

beforeEach(() => {
  vi.clearAllMocks()
  mockedListProjectDocuments.mockResolvedValue([])
})

function renderPanel() {
  return renderRoute(
    [
      {
        path: '/documents',
        element: (
          <DocumentsPanel
            projectId="project-1"
            projectStatus="draft"
            canWrite
          />
        ),
      },
    ],
    '/documents',
  )
}

describe('document upload', () => {
  it('rejects a non-PDF DPR before sending it to the API', async () => {
    const user = userEvent.setup()
    renderPanel()

    await screen.findByText('No documents attached')
    const file = new File(['scan'], 'site-photo.png', { type: 'image/png' })
    await user.upload(screen.getByLabelText('File'), file)
    await user.click(screen.getByRole('button', { name: /^upload$/i }))

    expect(
      await screen.findByText('A DPR must be uploaded as a PDF document.'),
    ).toBeInTheDocument()
    expect(mockedUploadProjectDocument).not.toHaveBeenCalled()
  })

  it('uploads a valid PDF and reports success', async () => {
    const user = userEvent.setup()
    mockedUploadProjectDocument.mockResolvedValue(projectDocument)
    renderPanel()

    await screen.findByText('No documents attached')
    const file = new File(['%PDF-1.4 synthetic'], 'dpr.pdf', {
      type: 'application/pdf',
    })
    await user.upload(screen.getByLabelText('File'), file)
    await user.click(screen.getByRole('button', { name: /^upload$/i }))

    expect(await screen.findByText('Document uploaded')).toBeInTheDocument()
    expect(mockedUploadProjectDocument).toHaveBeenCalledWith(
      'project-1',
      'dpr',
      file,
      expect.objectContaining({ onProgress: expect.any(Function) }),
    )
    expect(mockedListProjectDocuments).toHaveBeenCalledTimes(2)
  })
})
