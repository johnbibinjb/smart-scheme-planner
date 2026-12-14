import type { ProjectStatus } from '@/types/projects'
import type {
  EvidenceSufficiency,
  MissingItemType,
  RuleCategory,
  RunStatus,
} from '@/types/compliance'
import type { DocumentType, UploadStatus } from '@/types/documents'
import type { SchemeLevel, VerificationStatus } from '@/types/schemes'

const dateFormatter = new Intl.DateTimeFormat('en-IN', {
  day: '2-digit',
  month: 'short',
  year: 'numeric',
})

const dateTimeFormatter = new Intl.DateTimeFormat('en-IN', {
  day: '2-digit',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
})

const numberFormatter = new Intl.NumberFormat('en-IN')

const currencyFormatter = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  maximumFractionDigits: 0,
})

export function formatDate(value: string | null | undefined): string {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : dateFormatter.format(date)
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : dateTimeFormatter.format(date)
}

export function formatNumber(value: number | string | null | undefined): string {
  if (value === null || value === undefined || value === '') return '—'
  const parsed = typeof value === 'number' ? value : Number(value)
  return Number.isFinite(parsed) ? numberFormatter.format(parsed) : '—'
}

export function formatCurrency(
  value: string | number | null | undefined,
): string {
  if (value === null || value === undefined || value === '') return '—'
  const parsed = typeof value === 'number' ? value : Number(value)
  return Number.isFinite(parsed) ? currencyFormatter.format(parsed) : '—'
}

export function formatPercent(
  value: string | number | null | undefined,
): string {
  if (value === null || value === undefined || value === '') return '—'
  const parsed = typeof value === 'number' ? value : Number(value)
  return Number.isFinite(parsed) ? `${parsed}%` : '—'
}

export function formatFileSize(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return '—'
  if (bytes < 1024) return `${bytes} B`
  const units = ['KB', 'MB', 'GB']
  let value = bytes / 1024
  let unit = units[0]
  for (let index = 1; index < units.length && value >= 1024; index += 1) {
    value /= 1024
    unit = units[index]
  }
  return `${value.toFixed(value >= 10 ? 0 : 1)} ${unit}`
}

export function humanise(value: string | null | undefined): string {
  if (!value) return '—'
  return value
    .replace(/[_-]+/g, ' ')
    .replace(/\b\w/g, (character) => character.toUpperCase())
}

export function getInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean)
  if (parts.length === 0) return '?'
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase()
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase()
}

export function pluralise(
  count: number,
  singular: string,
  plural = `${singular}s`,
): string {
  return `${formatNumber(count)} ${count === 1 ? singular : plural}`
}

export const PROJECT_STATUS_LABELS: Record<ProjectStatus, string> = {
  draft: 'Draft',
  planning: 'Planning',
  compliance_review: 'Compliance review',
  roadmap_ready: 'Roadmap ready',
  archived: 'Archived',
}

export const RUN_STATUS_LABELS: Record<RunStatus, string> = {
  queued: 'Queued',
  running: 'Running',
  completed: 'Completed',
  failed: 'Failed',
  needs_review: 'Needs review',
}

export const EVIDENCE_LABELS: Record<EvidenceSufficiency, string> = {
  sufficient: 'Sufficient',
  partial: 'Partial',
  insufficient: 'Insufficient',
}

export const RULE_CATEGORY_LABELS: Record<RuleCategory, string> = {
  eligibility: 'Eligibility',
  financial: 'Financial',
  activity_permitted: 'Permitted activity',
  activity_prohibited: 'Prohibited activity',
  documentation: 'Documentation',
  approval: 'Approval',
  timeline: 'Timeline',
  beneficiary: 'Beneficiary',
}

export const MISSING_ITEM_LABELS: Record<MissingItemType, string> = {
  document: 'Document',
  approval: 'Approval',
  financial: 'Financial information',
  evidence: 'Evidence',
  data: 'Project data',
  other: 'Other',
}

export const DOCUMENT_TYPE_LABELS: Record<DocumentType, string> = {
  dpr: 'Detailed Project Report (DPR)',
  estimate: 'Cost estimate',
  administrative_approval: 'Administrative approval',
  land_record: 'Land record',
  beneficiary_list: 'Beneficiary list',
  other: 'Other supporting document',
}

export const UPLOAD_STATUS_LABELS: Record<UploadStatus, string> = {
  uploaded: 'Uploaded',
  validating: 'Validating',
  extracting: 'Extracting text',
  extracted: 'Text extracted',
  failed: 'Failed',
  quarantined: 'Quarantined',
}

export const SCHEME_LEVEL_LABELS: Record<SchemeLevel, string> = {
  central: 'Central government',
  state: 'State government',
  district_fund: 'District fund',
  special_purpose_fund: 'Special purpose fund',
}

export const VERIFICATION_LABELS: Record<VerificationStatus, string> = {
  draft: 'Draft',
  pending_verification: 'Pending verification',
  verified: 'Verified',
  superseded: 'Superseded',
  rejected: 'Rejected',
}

export const ROLE_LABELS: Record<string, string> = {
  admin: 'Administrator',
  district_officer: 'District officer',
  block_officer: 'Block officer',
  panchayat_officer: 'Panchayat officer',
  auditor: 'Auditor',
}
