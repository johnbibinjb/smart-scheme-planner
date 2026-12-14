import { apiClient, ENGINE_REQUEST_TIMEOUT_MS } from '@/services/api/client'
import type { Page } from '@/types/api'
import type {
  Assessment,
  AssessmentListParams,
  AssessmentReport,
  AssessmentSummary,
  AssessPayload,
  OfficerReview,
  OfficerReviewPayload,
} from '@/types/compliance'

export async function listAssessments(
  params: AssessmentListParams = {},
  signal?: AbortSignal,
): Promise<Page<AssessmentSummary>> {
  const response = await apiClient.get<Page<AssessmentSummary>>(
    '/compliance/assessments',
    { params, signal },
  )
  return response.data
}

export async function getAssessment(
  assessmentId: string,
  signal?: AbortSignal,
): Promise<Assessment> {
  const response = await apiClient.get<Assessment>(
    `/compliance/assessments/${assessmentId}`,
    { signal },
  )
  return response.data
}

export async function runAssessment(
  payload: AssessPayload,
): Promise<Assessment> {
  const response = await apiClient.post<Assessment>(
    '/compliance/assess',
    payload,
    { timeout: ENGINE_REQUEST_TIMEOUT_MS },
  )
  return response.data
}

export async function reviewAssessment(
  assessmentId: string,
  payload: OfficerReviewPayload,
): Promise<OfficerReview> {
  const response = await apiClient.post<OfficerReview>(
    `/compliance/assessments/${assessmentId}/reviews`,
    payload,
  )
  return response.data
}

export async function generateAssessmentReport(
  assessmentId: string,
): Promise<AssessmentReport> {
  const response = await apiClient.get<AssessmentReport>(
    `/compliance/assessments/${assessmentId}/report`,
    { timeout: ENGINE_REQUEST_TIMEOUT_MS },
  )
  return response.data
}
