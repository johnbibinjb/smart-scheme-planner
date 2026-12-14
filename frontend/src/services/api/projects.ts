import { apiClient } from '@/services/api/client'
import type { Page } from '@/types/api'
import type {
  Project,
  ProjectInput,
  ProjectListParams,
  ProjectUpdateInput,
} from '@/types/projects'

export async function listProjects(
  params: ProjectListParams = {},
  signal?: AbortSignal,
): Promise<Page<Project>> {
  const response = await apiClient.get<Page<Project>>('/projects', {
    params,
    signal,
  })
  return response.data
}

export async function getProject(
  projectId: string,
  signal?: AbortSignal,
): Promise<Project> {
  const response = await apiClient.get<Project>(`/projects/${projectId}`, { signal })
  return response.data
}

export async function createProject(payload: ProjectInput): Promise<Project> {
  const response = await apiClient.post<Project>('/projects', payload)
  return response.data
}

export async function updateProject(
  projectId: string,
  payload: ProjectUpdateInput,
): Promise<Project> {
  const response = await apiClient.patch<Project>(`/projects/${projectId}`, payload)
  return response.data
}

export async function deleteProject(projectId: string): Promise<void> {
  await apiClient.delete(`/projects/${projectId}`)
}
