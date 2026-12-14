import axios, { AxiosError, type AxiosRequestConfig } from 'axios'

import type { ApiErrorEnvelope } from '@/types/api'
import { getAccessToken, setAccessToken } from '@/services/api/session'

const DEFAULT_API_BASE_URL = 'http://localhost:8000/api/v1'

/** Long-running AI/rule endpoints need more than the default browser timeout. */
export const ENGINE_REQUEST_TIMEOUT_MS = 90_000
export const EXTRACTION_REQUEST_TIMEOUT_MS = 180_000
export const UPLOAD_REQUEST_TIMEOUT_MS = 120_000
export const DOWNLOAD_REQUEST_TIMEOUT_MS = 120_000

function normaliseBaseUrl(value: string | undefined): string {
  const configured = value?.trim()
  if (import.meta.env.PROD && !configured) {
    throw new Error(
      'VITE_API_BASE_URL is required for production builds. Set it in the Vercel environment before deploying.',
    )
  }
  const baseUrl = (configured || DEFAULT_API_BASE_URL).replace(/\/+$/, '')
  return baseUrl || DEFAULT_API_BASE_URL
}

export const apiBaseUrl = normaliseBaseUrl(import.meta.env.VITE_API_BASE_URL)

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly requestId: string | null
  readonly details: unknown

  constructor(
    message: string,
    options: {
      status?: number
      code?: string
      requestId?: string | null
      details?: unknown
    } = {},
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = options.status ?? 0
    this.code = options.code ?? 'request_failed'
    this.requestId = options.requestId ?? null
    this.details = options.details ?? null
  }
}

function isEnvelope(value: unknown): value is ApiErrorEnvelope {
  if (!value || typeof value !== 'object') return false
  const candidate = value as Record<string, unknown>
  const error = candidate.error
  return (
    !!error &&
    typeof error === 'object' &&
    typeof (error as Record<string, unknown>).message === 'string' &&
    typeof (error as Record<string, unknown>).code === 'string'
  )
}

export function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error
  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError
    if (axiosError.code === 'ECONNABORTED') {
      return new ApiError('The API did not respond in time. Try again.', {
        code: 'timeout',
      })
    }
    if (!axiosError.response) {
      return new ApiError(
        'The API is not reachable. Check that the backend is running.',
        { code: 'network_error' },
      )
    }
    const body = axiosError.response.data
    if (isEnvelope(body)) {
      return new ApiError(body.error.message, {
        status: axiosError.response.status,
        code: body.error.code,
        requestId: body.error.request_id ?? null,
        details: body.error.details,
      })
    }
    return new ApiError(`The API rejected the request (${axiosError.response.status}).`, {
      status: axiosError.response.status,
      code: 'http_error',
    })
  }
  if (error instanceof Error) {
    return new ApiError(error.message, { code: 'client_error' })
  }
  return new ApiError('An unexpected error occurred.', { code: 'unknown_error' })
}

export function getApiErrorMessage(error: unknown): string {
  return toApiError(error).message
}

export const apiClient = axios.create({
  baseURL: apiBaseUrl,
  timeout: 15_000,
  headers: {
    Accept: 'application/json',
  },
})

apiClient.interceptors.request.use((config) => {
  const token = getAccessToken()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

apiClient.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    const apiError = toApiError(error)
    const config = axios.isAxiosError(error) ? error.config : undefined
    const isLogin = config?.url?.includes('/auth/login')
    if (apiError.status === 401 && !isLogin) {
      setAccessToken(null)
      window.dispatchEvent(new CustomEvent('schemewise:unauthorized'))
    }
    return Promise.reject(apiError)
  },
)

export function getApiOrigin(): string {
  try {
    return new URL(apiBaseUrl).origin
  } catch {
    return 'http://localhost:8000'
  }
}

export function getApiDocsUrl(): string {
  return `${getApiOrigin()}/docs`
}

export async function downloadFile(
  path: string,
  filename: string,
  config?: AxiosRequestConfig,
): Promise<void> {
  const response = await apiClient.get<Blob>(path, {
    ...config,
    responseType: 'blob',
  })
  const url = URL.createObjectURL(response.data)
  try {
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    document.body.appendChild(link)
    link.click()
    link.remove()
  } finally {
    URL.revokeObjectURL(url)
  }
}
