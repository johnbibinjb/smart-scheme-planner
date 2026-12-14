export type Environment = 'development' | 'test' | 'production'

export interface HealthResponse {
  status: 'ok'
  service: string
  version: string
  environment: Environment
}

export type ApiHealthState =
  | { status: 'checking' }
  | { status: 'online'; data: HealthResponse }
  | { status: 'offline'; message: string }

export interface Page<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface ApiErrorBody {
  code: string
  message: string
  request_id?: string | null
  details?: unknown
}

export interface ApiErrorEnvelope {
  error: ApiErrorBody
}
