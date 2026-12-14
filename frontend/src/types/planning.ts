import type { VerificationStatus } from '@/types/schemes'

export type ConvergenceOutcome =
  | 'permitted'
  | 'restricted'
  | 'prohibited'
  | 'insufficient_evidence'

export interface Citation {
  guideline_document_id: string
  document_title: string
  scheme_id: string | null
  scheme_name: string | null
  scheme_version_id: string | null
  guideline_version: string | null
  source_url: string | null
  clause_id: string | null
  clause_no: string | null
  page_from: number
  page_to: number
  section_title: string | null
  effective_from: string | null
  effective_to: string | null
  verification_status: string
  is_synthetic: boolean
  excerpt: string
}

export interface ScoreComponent {
  criterion: string
  points: number
  max_points: number
  fraction: number
  evidence: string
}

export interface ProjectProfile {
  project_id: string
  title: string
  objective_text: string | null
  district: string
  block: string | null
  panchayat: string | null
  department: string | null
  estimated_cost: number | null
  activities: string[]
  objectives: string[]
  fiscal_year: string | null
  assessment_date: string
}

export interface Analysis {
  run_id: string
  project_id: string
  objective_summary: string
  keywords: string[]
  constraints: string[]
  profile: ProjectProfile
  missing_inputs: string[]
  limitations: string[]
  model_provider: string | null
  model_name: string | null
  prompt_version: string | null
}

export interface Recommendation {
  id: string
  run_id: string
  scheme_id: string
  scheme_version_id: string
  scheme_code: string
  scheme_name: string
  scheme_version_no: number
  rank: number
  relevance_score: number
  score_breakdown: ScoreComponent[]
  excluded: boolean
  exclusion_reason: string | null
  explanation: string | null
  effective_from: string
  effective_to: string | null
  verification_status: VerificationStatus
  is_synthetic: boolean
  citations: Citation[]
}

export interface RecommendResponse {
  run_id: string
  status: string
  analysis: Analysis
  recommendations: Recommendation[]
  limitations: string[]
  retrieval_warnings: string[]
  model_provider: string | null
  model_name: string | null
  prompt_version: string | null
}

export interface ComparisonItem {
  scheme_id: string
  scheme_version_id: string
  scheme_code: string
  scheme_name: string
  scheme_version_no: number
  verification_status: VerificationStatus
  effective_from: string
  effective_to: string | null
  is_synthetic: boolean
  criteria: Record<string, unknown>
  missing_data: string[]
}

export interface ComparisonResponse {
  comparison_id: string
  project_id: string
  name: string
  created_at: string
  items: ComparisonItem[]
  limitations: string[]
}

export interface ConvergenceResponse {
  assessment_id: string
  project_id: string
  scheme_version_a_id: string
  scheme_version_b_id: string
  scheme_code_a: string
  scheme_name_a: string
  scheme_code_b: string
  scheme_name_b: string
  outcome: ConvergenceOutcome
  rationale: string
  conditions_text: string | null
  max_combined_pct: number | null
  convergence_rule_id: string | null
  citation: Citation | null
  limitations: string[]
  review_required: boolean
}

export interface RoadmapStage {
  id: string
  sequence: number
  stage: string
  title: string
  description: string | null
  authority_name: string | null
  clause_id: string | null
  target_days: number | null
  status: string
  depends_on_stage_id: string | null
}

export interface RoadmapResponse {
  roadmap_id: string
  project_id: string
  version: number
  status: string
  blocked: boolean
  created_at: string
  stages: RoadmapStage[]
  limitations: string[]
}

export interface AnalyzePayload {
  project_id: string
  description?: string
  assessment_date?: string
}

export interface RecommendPayload {
  project_id: string
  limit?: number
  assessment_date?: string
}

export interface ComparePayload {
  project_id: string
  scheme_version_ids: string[]
}

export interface ConvergencePayload {
  project_id: string
  scheme_version_ids: [string, string]
  combined_funding_pct?: number
  conditions_confirmed?: boolean
}

export interface RoadmapPayload {
  project_id: string
  scheme_version_ids: string[]
}
