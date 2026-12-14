export type DocumentType =
  | 'dpr'
  | 'estimate'
  | 'administrative_approval'
  | 'land_record'
  | 'beneficiary_list'
  | 'other'

export type UploadStatus =
  | 'uploaded'
  | 'validating'
  | 'extracting'
  | 'extracted'
  | 'failed'
  | 'quarantined'

export interface ProjectDocument {
  id: string
  project_id: string
  document_type: DocumentType
  original_filename: string
  mime_type: string
  detected_mime_type: string | null
  size_bytes: number
  checksum_sha256: string
  upload_status: UploadStatus
  ocr_used: boolean
  page_count: number | null
  uploaded_by: string
  created_at: string
  download_url: string | null
  download_expires_in: number | null
}

export type ExtractionMethod = 'text_layer' | 'ocr'

export type FactStatus = 'extracted' | 'confirmed' | 'corrected' | 'rejected'

export interface DocumentPage {
  id: string
  page_no: number
  extraction_method: ExtractionMethod
  ocr_confidence: string | null
  width_px: number | null
  height_px: number | null
  character_count: number
}

export interface ExtractedFact {
  id: string
  project_id: string
  project_document_id: string | null
  document_page_id: string | null
  page_no: number | null
  field_key: string
  value_text: string | null
  value_num: string | null
  value_bool: boolean | null
  value_date: string | null
  value_json: Record<string, unknown> | null
  confidence: string
  extraction_model: string | null
  prompt_version: string | null
  status: FactStatus
  reviewed_by: string | null
  reviewed_at: string | null
  reviewer_note: string | null
  created_at: string
}

export interface DocumentExtraction {
  document: ProjectDocument
  page_count: number
  ocr_used: boolean
  pages: DocumentPage[]
  facts: ExtractedFact[]
  model_name: string
  prompt_version: string
  limitations: string[]
  injection_warnings: string[]
  warnings: string[]
}

export interface FactReviewPayload {
  status: 'confirmed' | 'corrected' | 'rejected'
  reviewer_note?: string
  value_text?: string
  value_num?: string
  value_bool?: boolean
  value_date?: string
  value_json?: Record<string, unknown>
}

export interface FactReviewResponse {
  fact: ExtractedFact
  replaced_fact_id: string | null
}

export const FACT_FIELD_LABELS: Record<string, string> = {
  'fact.project_name': 'Project name',
  'fact.cost': 'Estimated cost',
  'fact.district': 'District',
  'fact.block': 'Block',
  'fact.panchayat': 'Panchayat',
  'fact.fiscal_year': 'Fiscal year',
  'fact.department': 'Department',
  'fact.beneficiary_count': 'Beneficiary count',
  'fact.site_area': 'Site area',
  'fact.dpr_reference': 'DPR reference',
}

export const DOCUMENT_TYPE_LABELS: Record<DocumentType, string> = {
  dpr: 'Detailed Project Report (DPR)',
  estimate: 'Cost estimate',
  administrative_approval: 'Administrative approval',
  land_record: 'Land record',
  beneficiary_list: 'Beneficiary list',
  other: 'Other supporting document',
}
