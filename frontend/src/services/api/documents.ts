import {
  apiClient,
  DOWNLOAD_REQUEST_TIMEOUT_MS,
  EXTRACTION_REQUEST_TIMEOUT_MS,
  UPLOAD_REQUEST_TIMEOUT_MS,
  downloadFile,
} from '@/services/api/client'
import type {
  DocumentExtraction,
  DocumentPage,
  DocumentType,
  ExtractedFact,
  FactReviewPayload,
  FactReviewResponse,
  ProjectDocument,
} from '@/types/documents'

export interface UploadOptions {
  onProgress?: (percentage: number) => void
  signal?: AbortSignal
}

export async function listProjectDocuments(
  projectId: string,
  signal?: AbortSignal,
): Promise<ProjectDocument[]> {
  const response = await apiClient.get<ProjectDocument[]>(
    `/projects/${projectId}/documents`,
    { signal },
  )
  return response.data
}

export async function uploadProjectDocument(
  projectId: string,
  documentType: DocumentType,
  file: File,
  options: UploadOptions = {},
): Promise<ProjectDocument> {
  const body = new FormData()
  body.append('document_type', documentType)
  body.append('file', file)

  const response = await apiClient.post<ProjectDocument>(
    `/projects/${projectId}/documents`,
    body,
    {
      signal: options.signal,
      timeout: UPLOAD_REQUEST_TIMEOUT_MS,
      onUploadProgress: (event) => {
        if (!options.onProgress || !event.total) return
        options.onProgress(Math.round((event.loaded / event.total) * 100))
      },
    },
  )
  return response.data
}

export async function deleteProjectDocument(documentId: string): Promise<void> {
  await apiClient.delete(`/documents/${documentId}`)
}

export async function downloadProjectDocument(
  document: ProjectDocument,
): Promise<void> {
  await downloadFile(`/documents/${document.id}/content`, document.original_filename, {
    timeout: DOWNLOAD_REQUEST_TIMEOUT_MS,
  })
}

export async function extractDocument(
  documentId: string,
): Promise<DocumentExtraction> {
  const response = await apiClient.post<DocumentExtraction>(
    `/documents/${documentId}/extract`,
    undefined,
    { timeout: EXTRACTION_REQUEST_TIMEOUT_MS },
  )
  return response.data
}

export async function listDocumentPages(
  documentId: string,
  signal?: AbortSignal,
): Promise<DocumentPage[]> {
  const response = await apiClient.get<DocumentPage[]>(
    `/documents/${documentId}/pages`,
    { signal },
  )
  return response.data
}

export async function listProjectFacts(
  projectId: string,
  signal?: AbortSignal,
): Promise<ExtractedFact[]> {
  const response = await apiClient.get<ExtractedFact[]>(
    `/projects/${projectId}/facts`,
    { signal },
  )
  return response.data
}

export async function reviewFact(
  factId: string,
  payload: FactReviewPayload,
): Promise<FactReviewResponse> {
  const response = await apiClient.post<FactReviewResponse>(
    `/facts/${factId}/review`,
    payload,
  )
  return response.data
}
