export type RunStatus =
  | 'queued'
  | 'running'
  | 'completed'
  | 'failed'
  | 'needs_review'

export type EvidenceSufficiency =
  | 'sufficient'
  | 'partial'
  | 'insufficient'

export type CheckStatus = 'PASS' | 'FAIL' | 'PENDING'

export type RuleCategory =
  | 'eligibility'
  | 'financial'
  | 'activity_permitted'
  | 'activity_prohibited'
  | 'documentation'
  | 'approval'
  | 'timeline'
  | 'beneficiary'

export type MissingItemType =
  | 'document'
  | 'approval'
  | 'financial'
  | 'evidence'
  | 'data'
  | 'other'

export interface CheckResult {
  id: string
  rule_id: string
  rule_code: string
  category: RuleCategory
  severity: string
  title: string
  status: CheckStatus
  reason: string
  inputs_used: Record<string, unknown>
  clause_id: string | null
  clause_no: string | null
  evidence_document_id: string | null
  evidence_page_no: number | null
  explanation: string | null
}

export interface MissingItem {
  id: string
  item_type: MissingItemType
  description: string
  rule_id: string | null
  required_document_code: string | null
  corrective_action: string | null
  priority: number
}

export interface OfficerReview {
  id: string
  reviewer_id: string
  reviewer_name: string | null
  note: string
  disagrees_with_result: boolean
  created_at: string
}

export interface Assessment {
  id: string
  project_id: string
  project_title: string
  scheme_version_id: string
  scheme_code: string
  scheme_name: string
  scheme_version_no: number
  rule_set_id: string
  guideline_document_id: string
  status: RunStatus
  evidence_sufficiency: EvidenceSufficiency | null
  model_provider: string | null
  model_name: string | null
  prompt_version: string | null
  initiated_by: string
  started_at: string | null
  completed_at: string | null
  created_at: string
  results: CheckResult[]
  missing_items: MissingItem[]
  reviews: OfficerReview[]
}

export interface AssessmentSummary {
  id: string
  project_id: string
  project_title: string
  scheme_version_id: string
  scheme_code: string
  scheme_name: string
  scheme_version_no: number
  status: RunStatus
  evidence_sufficiency: EvidenceSufficiency | null
  created_at: string
  completed_at: string | null
}

export interface AssessmentListParams {
  page?: number
  page_size?: number
  project_id?: string
  status?: RunStatus
}

export interface AssessPayload {
  project_id: string
  scheme_version_id: string
  guideline_document_id?: string
  rule_set_id?: string
  assessment_date?: string
}

export interface OfficerReviewPayload {
  note: string
  disagrees_with_result: boolean
}

export interface AssessmentReport {
  id: string
  project_id: string
  assessment_run_id: string | null
  report_type: string
  status: string
  generated_by: string
  generated_at: string
  checksum_sha256: string | null
  content_snapshot: Record<string, unknown>
}
