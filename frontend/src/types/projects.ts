export type ProjectStatus =
  | 'draft'
  | 'planning'
  | 'compliance_review'
  | 'roadmap_ready'
  | 'archived'

export interface LocationRef {
  id: string
  code: string
  name: string
}

export interface DepartmentRef {
  id: string
  code: string
  name: string
}

export interface ProjectObjective {
  id: string
  statement: string
  sequence: number
}

export interface ProjectActivity {
  id: string
  activity_code: string | null
  description: string
  quantity: string | null
  unit: string | null
  estimated_cost: string | null
}

export interface ProjectBudget {
  id: string
  component: string
  amount: string
  funding_source_hint: string | null
  fiscal_year: string | null
}

export interface ProjectLocation {
  id: string
  latitude: string | null
  longitude: string | null
  location_type: string | null
  address: string | null
}

export interface ProjectStatusHistory {
  id: number
  from_status: ProjectStatus | null
  to_status: ProjectStatus
  changed_at: string
  note: string | null
}

export interface Project {
  id: string
  code: string
  title: string
  objective_text: string | null
  status: ProjectStatus
  estimated_cost: string | null
  fiscal_year: string | null
  district: LocationRef
  block: LocationRef | null
  panchayat: LocationRef | null
  department: DepartmentRef | null
  created_by: string
  created_by_name: string
  created_at: string
  updated_at: string
  objectives: ProjectObjective[]
  activities: ProjectActivity[]
  budgets: ProjectBudget[]
  location: ProjectLocation | null
  status_history: ProjectStatusHistory[]
  documents_count: number
}

export interface ProjectObjectiveInput {
  statement: string
  sequence: number
}

export interface ProjectActivityInput {
  activity_code?: string | null
  description: string
  quantity?: string | null
  unit?: string | null
  estimated_cost?: string | null
}

export interface ProjectBudgetInput {
  component: string
  amount: string
  funding_source_hint?: string | null
  fiscal_year?: string | null
}

export interface ProjectLocationInput {
  latitude?: string | null
  longitude?: string | null
  location_type?: string | null
  address?: string | null
}

export interface ProjectInput {
  code?: string | null
  title: string
  objective_text?: string | null
  department_id?: string | null
  district_id: string
  block_id?: string | null
  panchayat_id?: string | null
  estimated_cost?: string | null
  fiscal_year?: string | null
  objectives: ProjectObjectiveInput[]
  activities: ProjectActivityInput[]
  budgets: ProjectBudgetInput[]
  location?: ProjectLocationInput | null
}

export interface ProjectUpdateInput extends Partial<ProjectInput> {
  status?: ProjectStatus
}

export interface ProjectListParams {
  page?: number
  page_size?: number
  status?: ProjectStatus
  district_id?: string
  search?: string
  sort?: 'created_at' | 'updated_at' | 'title' | 'code' | 'status'
  order?: 'asc' | 'desc'
}
