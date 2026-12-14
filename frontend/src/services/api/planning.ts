import { apiClient, ENGINE_REQUEST_TIMEOUT_MS } from '@/services/api/client'
import type {
  Analysis,
  AnalyzePayload,
  ComparePayload,
  ComparisonResponse,
  ConvergencePayload,
  ConvergenceResponse,
  RecommendPayload,
  RecommendResponse,
  RoadmapPayload,
  RoadmapResponse,
} from '@/types/planning'

export async function analyzeRequirements(
  payload: AnalyzePayload,
): Promise<Analysis> {
  const response = await apiClient.post<Analysis>('/planning/analyze', payload, {
    timeout: ENGINE_REQUEST_TIMEOUT_MS,
  })
  return response.data
}

export async function recommendSchemes(
  payload: RecommendPayload,
): Promise<RecommendResponse> {
  const response = await apiClient.post<RecommendResponse>(
    '/planning/recommend',
    payload,
    { timeout: ENGINE_REQUEST_TIMEOUT_MS },
  )
  return response.data
}

export async function compareSchemes(
  payload: ComparePayload,
): Promise<ComparisonResponse> {
  const response = await apiClient.post<ComparisonResponse>(
    '/planning/compare',
    payload,
    { timeout: ENGINE_REQUEST_TIMEOUT_MS },
  )
  return response.data
}

export async function assessConvergence(
  payload: ConvergencePayload,
): Promise<ConvergenceResponse> {
  const response = await apiClient.post<ConvergenceResponse>(
    '/planning/convergence',
    payload,
    { timeout: ENGINE_REQUEST_TIMEOUT_MS },
  )
  return response.data
}

export async function buildRoadmap(
  payload: RoadmapPayload,
): Promise<RoadmapResponse> {
  const response = await apiClient.post<RoadmapResponse>(
    '/planning/roadmap',
    payload,
    { timeout: ENGINE_REQUEST_TIMEOUT_MS },
  )
  return response.data
}
