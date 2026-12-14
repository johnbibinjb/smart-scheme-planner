export type SchemeLevel =
  | 'central'
  | 'state'
  | 'district_fund'
  | 'special_purpose_fund'

export type VerificationStatus =
  | 'draft'
  | 'pending_verification'
  | 'verified'
  | 'superseded'
  | 'rejected'

export interface SchemeCategory {
  id: string
  code: string
  name: string
}

export interface SourceSummary {
  id: string
  title: string
  publisher: string
  source_type: string
  official_reference_no: string | null
  url: string | null
  retrieved_at: string
  checksum_sha256: string | null
  is_synthetic: boolean
}

export interface SchemeVersionSummary {
  id: string
  version_no: number
  effective_from: string
  effective_to: string | null
  verification_status: VerificationStatus
  is_synthetic: boolean
  source: SourceSummary | null
}

export interface SchemeListItem {
  id: string
  code: string
  name: string
  scheme_level: SchemeLevel
  theme: string | null
  is_active: boolean
  version: SchemeVersionSummary
  categories: SchemeCategory[]
}

export interface GuidelineDocument {
  id: string
  title: string
  doc_type: string
  version_label: string | null
  effective_from: string | null
  effective_to: string | null
  verification_status: VerificationStatus
  language: string
  page_count: number | null
  source_record_id: string
}

export interface EligibilityCriterion {
  id: string
  criterion_code: string
  title: string
  description: string
  applies_to: string
  is_mandatory: boolean
  rule_id: string | null
  clause_id: string | null
}

export interface PermittedActivity {
  id: string
  activity_code: string
  description: string
  max_funding_share_pct: string | null
  clause_id: string | null
}

export interface SchemeRestriction {
  id: string
  restriction_code: string
  description: string
  severity: string
  clause_id: string | null
}

export interface FundingCondition {
  id: string
  component: string
  funding_pattern: string
  central_share_pct: string | null
  state_share_pct: string | null
  beneficiary_share_pct: string | null
  max_amount: string | null
  unit_basis: string | null
  clause_id: string | null
}

export interface RequiredDocument {
  id: string
  document_code: string
  name: string
  accepted_formats: string[]
  is_mandatory: boolean
  stage: string
  clause_id: string | null
}

export interface SchemeAuthority {
  id: string
  code: string
  name: string
  govt_level: string
  authority_role: string
}

export interface TimelineStage {
  id: string
  stage: string
  sequence: number
  title: string
  typical_days: number | null
  authority: SchemeAuthority | null
  clause_id: string | null
}

export interface SchemeDetail extends SchemeListItem {
  sponsoring_department_id: string | null
  guideline_documents: GuidelineDocument[]
  eligibility_criteria: EligibilityCriterion[]
  permitted_activities: PermittedActivity[]
  restrictions: SchemeRestriction[]
  funding_conditions: FundingCondition[]
  required_documents: RequiredDocument[]
  authorities: SchemeAuthority[]
  timeline_stages: TimelineStage[]
}

export interface SchemeListParams {
  page?: number
  page_size?: number
  search?: string
  level?: SchemeLevel
  category?: string
  theme?: string
  department_id?: string
  effective_on?: string
}
