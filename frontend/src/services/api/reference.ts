import { apiClient } from '@/services/api/client'
import type { ReferenceData } from '@/types/reference'

export async function getReferenceData(): Promise<ReferenceData> {
  const response = await apiClient.get<ReferenceData>('/reference')
  return response.data
}
