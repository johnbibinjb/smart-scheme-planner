export type ScopeType = 'global' | 'district' | 'block' | 'panchayat'

export interface RoleGrant {
  role_code: string
  role_name: string
  scope_type: ScopeType
  scope_label: string
  district_id: string | null
  block_id: string | null
  panchayat_id: string | null
}

export interface OfficerProfile {
  id: string
  email: string
  full_name: string
  is_active: boolean
  roles: RoleGrant[]
  department_id: string | null
  department_name: string | null
  designation: string | null
  employee_code: string | null
  last_sign_in_at: string | null
}

export interface LoginResponse {
  access_token: string
  refresh_token: string | null
  token_type: string
  expires_in: number
  user: OfficerProfile
}

export interface LoginPayload {
  email: string
  password: string
}
