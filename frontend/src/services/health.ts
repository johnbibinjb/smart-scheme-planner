import axios from 'axios'

import { apiClient } from '@/services/api/client'
import type { HealthResponse } from '@/types/api'

function isHealthResponse(value: unknown): value is HealthResponse {
  if (!value || typeof value !== 'object') return false
  const candidate = value as Record<string, unknown>
  return (
    candidate.status === 'ok' &&
    typeof candidate.service === 'string' &&
    typeof candidate.version === 'string' &&
    ['development', 'test', 'production'].includes(
      String(candidate.environment),
    )
  )
}

export async function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const response = await apiClient.get<HealthResponse>('/health', { signal })
  if (!isHealthResponse(response.data)) {
    throw new Error('The API returned an unexpected health response.')
  }
  return response.data
}

export function describeApiError(error: unknown): string {
  if (axios.isAxiosError(error)) {
    if (error.code === 'ECONNABORTED') {
      return 'The API did not respond in time. Check that the backend is running.'
    }
    if (!error.response) {
      return 'The API is not reachable at the configured address.'
    }
    if (error.response.status === 401 || error.response.status === 403) {
      return 'The API rejected the request. Authentication is not connected yet.'
    }
    if (error.response.status >= 500) {
      return 'The API is running but reported an internal error.'
    }
    return 'The API returned an unexpected response.'
  }
  return 'Could not verify API connectivity.'
}
