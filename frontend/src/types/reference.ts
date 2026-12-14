export interface DistrictReference {
  id: string
  code: string
  name: string
  state_code: string
  blocks: BlockReference[]
}

export interface BlockReference {
  id: string
  code: string
  name: string
  panchayats: PanchayatReference[]
}

export interface PanchayatReference {
  id: string
  code: string
  name: string
  village_type: string | null
}

export interface DepartmentReference {
  id: string
  code: string
  name: string
  govt_level: string
}

export interface ReferenceData {
  districts: DistrictReference[]
  departments: DepartmentReference[]
}
