import { Badge } from '@/components/ui/badge'
import {
  EVIDENCE_LABELS,
  PROJECT_STATUS_LABELS,
  RUN_STATUS_LABELS,
  SCHEME_LEVEL_LABELS,
  UPLOAD_STATUS_LABELS,
  VERIFICATION_LABELS,
} from '@/lib/format'
import type { CheckStatus, EvidenceSufficiency, RunStatus } from '@/types/compliance'
import type { UploadStatus } from '@/types/documents'
import type { ProjectStatus } from '@/types/projects'
import type { SchemeLevel, VerificationStatus } from '@/types/schemes'

const projectVariants: Record<
  ProjectStatus,
  'default' | 'secondary' | 'outline' | 'success' | 'warning' | 'destructive' | 'info'
> = {
  draft: 'secondary',
  planning: 'info',
  compliance_review: 'warning',
  roadmap_ready: 'success',
  archived: 'outline',
}

export function ProjectStatusBadge({ status }: { status: ProjectStatus }) {
  return (
    <Badge variant={projectVariants[status]}>
      {PROJECT_STATUS_LABELS[status]}
    </Badge>
  )
}

const runVariants: Record<
  RunStatus,
  'default' | 'secondary' | 'outline' | 'success' | 'warning' | 'destructive' | 'info'
> = {
  queued: 'secondary',
  running: 'info',
  completed: 'success',
  failed: 'destructive',
  needs_review: 'warning',
}

export function RunStatusBadge({ status }: { status: RunStatus }) {
  return <Badge variant={runVariants[status]}>{RUN_STATUS_LABELS[status]}</Badge>
}

export function CheckStatusBadge({ status }: { status: CheckStatus }) {
  if (status === 'PASS')
    return <Badge variant="success">PASS</Badge>
  if (status === 'FAIL')
    return <Badge variant="destructive">FAIL</Badge>
  return <Badge variant="warning">PENDING</Badge>
}

const uploadVariants: Record<
  UploadStatus,
  'default' | 'secondary' | 'outline' | 'success' | 'warning' | 'destructive' | 'info'
> = {
  uploaded: 'success',
  validating: 'info',
  extracting: 'info',
  extracted: 'success',
  failed: 'destructive',
  quarantined: 'destructive',
}

export function UploadStatusBadge({ status }: { status: UploadStatus }) {
  return (
    <Badge variant={uploadVariants[status]}>
      {UPLOAD_STATUS_LABELS[status]}
    </Badge>
  )
}

const verificationVariants: Record<
  VerificationStatus,
  'default' | 'secondary' | 'outline' | 'success' | 'warning' | 'destructive' | 'info'
> = {
  draft: 'secondary',
  pending_verification: 'warning',
  verified: 'success',
  superseded: 'outline',
  rejected: 'destructive',
}

export function VerificationBadge({
  status,
}: {
  status: VerificationStatus
}) {
  return (
    <Badge variant={verificationVariants[status]}>
      {VERIFICATION_LABELS[status]}
    </Badge>
  )
}

export function SchemeLevelBadge({ level }: { level: SchemeLevel }) {
  return <Badge variant="outline">{SCHEME_LEVEL_LABELS[level]}</Badge>
}

export function EvidenceBadge({
  sufficiency,
}: {
  sufficiency: EvidenceSufficiency | null
}) {
  if (!sufficiency) return <Badge variant="outline">Not recorded</Badge>
  const variant =
    sufficiency === 'sufficient'
      ? 'success'
      : sufficiency === 'partial'
        ? 'warning'
        : 'destructive'
  return <Badge variant={variant}>{EVIDENCE_LABELS[sufficiency]}</Badge>
}
