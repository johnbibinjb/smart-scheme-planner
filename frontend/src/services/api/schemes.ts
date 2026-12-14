import { apiClient } from '@/services/api/client'
import type { Page } from '@/types/api'
import type {
  SchemeCategory,
  SchemeDetail,
  SchemeListItem,
  SchemeListParams,
} from '@/types/schemes'

export async function listSchemes(
  params: SchemeListParams = {},
  signal?: AbortSignal,
): Promise<Page<SchemeListItem>> {
  const response = await apiClient.get<Page<SchemeListItem>>('/schemes', {
    params,
    signal,
  })
  return response.data
}

export async function getScheme(
  schemeId: string,
  signal?: AbortSignal,
  effectiveOn?: string,
): Promise<SchemeDetail> {
  const response = await apiClient.get<SchemeDetail>(`/schemes/${schemeId}`, {
    params: effectiveOn ? { effective_on: effectiveOn } : undefined,
    signal,
  })
  return response.data
}

export async function listSchemeCategories(
  signal?: AbortSignal,
): Promise<SchemeCategory[]> {
  const response = await apiClient.get<SchemeCategory[]>('/schemes/categories', {
    signal,
  })
  return response.data
}
