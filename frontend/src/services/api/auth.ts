import { apiClient } from '@/services/api/client'
import { setAccessToken } from '@/services/api/session'
import type { LoginPayload, LoginResponse, OfficerProfile } from '@/types/auth'

export async function login(payload: LoginPayload): Promise<LoginResponse> {
  const response = await apiClient.post<LoginResponse>('/auth/login', payload)
  setAccessToken(response.data.access_token)
  return response.data
}

export async function getMe(): Promise<OfficerProfile> {
  const response = await apiClient.get<OfficerProfile>('/auth/me')
  return response.data
}

export async function logout(): Promise<void> {
  try {
    await apiClient.post('/auth/logout')
  } finally {
    setAccessToken(null)
  }
}
