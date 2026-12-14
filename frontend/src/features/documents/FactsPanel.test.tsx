import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { FactsPanel } from '@/features/documents/FactsPanel'
import { listProjectFacts, reviewFact } from '@/services/api/documents'
import { renderRoute } from '@/test/render'
import type { ExtractedFact } from '@/types/documents'

vi.mock('@/services/api/documents', () => ({
  listProjectDocuments: vi.fn(),
  uploadProjectDocument: vi.fn(),
  deleteProjectDocument: vi.fn(),
  downloadProjectDocument: vi.fn(),
  extractDocument: vi.fn(),
  listProjectFacts: vi.fn(),
  reviewFact: vi.fn(),
}))

const mockedListFacts = vi.mocked(listProjectFacts)
const mockedReviewFact = vi.mocked(reviewFact)

const fact: ExtractedFact = {
  id: 'fact-1',
  project_id: 'project-1',
  project_document_id: 'doc-1',
  document_page_id: 'page-2',
  page_no: 2,
  field_key: 'fact.cost',
  value_text: null,
  value_num: '750000.0000',
  value_bool: null,
  value_date: null,
  value_json: null,
  confidence: '0.9000',
  extraction_model: 'synthetic_rule_extractor',
  prompt_version: 'facts-v1',
  status: 'extracted',
  reviewed_by: null,
  reviewed_at: null,
  reviewer_note: null,
  created_at: '2026-12-12T09:00:00Z',
}

beforeEach(() => {
  vi.clearAllMocks()
  mockedListFacts.mockResolvedValue([fact])
  mockedReviewFact.mockResolvedValue({
    fact: { ...fact, status: 'confirmed' },
    replaced_fact_id: null,
  })
})

function renderFacts() {
  return renderRoute(
    [
      {
        path: '/facts',
        element: (
          <FactsPanel projectId="project-1" canReview />
        ),
      },
    ],
    '/facts',
  )
}

describe('extracted fact review', () => {
  it('confirms a candidate fact without changing its value', async () => {
    const user = userEvent.setup()
    renderFacts()

    expect(await screen.findByText('Estimated cost')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /^confirm$/i }))

    await waitFor(() => {
      expect(mockedReviewFact).toHaveBeenCalledWith('fact-1', {
        status: 'confirmed',
      })
    })
    expect(mockedListFacts).toHaveBeenCalledTimes(2)
  })

  it('requires a note and stores a correction as a typed value', async () => {
    const user = userEvent.setup()
    renderFacts()

    await screen.findByText('Estimated cost')
    await user.click(
      screen.getByRole('button', { name: /correct estimated cost/i }),
    )

    await user.clear(screen.getByLabelText(/corrected value/i))
    await user.type(screen.getByLabelText(/corrected value/i), '800000')
    await user.click(screen.getByRole('button', { name: /save correction/i }))

    expect(
      await screen.findByText(/explain why the extracted value is being corrected/i),
    ).toBeInTheDocument()
    expect(mockedReviewFact).not.toHaveBeenCalled()

    await user.type(
      screen.getByLabelText(/reviewer note/i),
      'Matches the revised administrative approval.',
    )
    await user.click(screen.getByRole('button', { name: /save correction/i }))

    await waitFor(() => {
      expect(mockedReviewFact).toHaveBeenCalledWith('fact-1', {
        status: 'corrected',
        reviewer_note: 'Matches the revised administrative approval.',
        value_num: '800000',
      })
    })
  })
})
