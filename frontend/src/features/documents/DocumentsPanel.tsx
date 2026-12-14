import {
  Download,
  FileText,
  Loader2,
  Lock,
  RefreshCw,
  ScanText,
  Trash2,
  UploadCloud,
} from 'lucide-react'
import { useRef, useState, type FormEvent } from 'react'

import { Alert } from '@/components/ui/alert'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
import { UploadStatusBadge } from '@/components/common/StatusBadges'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { ConfirmDialog } from '@/components/ui/confirm-dialog'
import { Field, Input, Select } from '@/components/ui/form'
import { Progress } from '@/components/ui/progress'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { useToast } from '@/contexts/ToastContext'
import { useAsyncData } from '@/hooks/useAsyncData'
import {
  DOCUMENT_TYPE_LABELS,
  formatDateTime,
  formatFileSize,
} from '@/lib/format'
import { validateUploadFile } from '@/lib/validation'
import { toApiError } from '@/services/api/client'
import {
  deleteProjectDocument,
  downloadProjectDocument,
  extractDocument,
  listProjectDocuments,
  uploadProjectDocument,
} from '@/services/api/documents'
import type {
  DocumentExtraction,
  DocumentType,
  ProjectDocument,
} from '@/types/documents'
import type { ProjectStatus } from '@/types/projects'

interface DocumentsPanelProps {
  projectId: string
  projectStatus: ProjectStatus
  canWrite: boolean
  onExtracted?: (extraction: DocumentExtraction) => void
}

export function DocumentsPanel({
  projectId,
  projectStatus,
  canWrite,
  onExtracted,
}: DocumentsPanelProps) {
  const { notify } = useToast()
  const fileInputRef = useRef<HTMLInputElement>(null)
  const { status, data, error, reload } = useAsyncData(
    (signal) => listProjectDocuments(projectId, signal),
    [projectId],
  )

  const [documentType, setDocumentType] = useState<DocumentType>('dpr')
  const [file, setFile] = useState<File | null>(null)
  const [fileError, setFileError] = useState<string | null>(null)
  const [apiError, setApiError] = useState<string | null>(null)
  const [progress, setProgress] = useState(0)
  const [uploading, setUploading] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<ProjectDocument | null>(null)
  const [deleting, setDeleting] = useState(false)
  const [downloadingId, setDownloadingId] = useState<string | null>(null)
  const [extractingId, setExtractingId] = useState<string | null>(null)
  const [lastExtraction, setLastExtraction] =
    useState<DocumentExtraction | null>(null)

  const archived = projectStatus === 'archived'
  const canUpload = canWrite && !archived
  const canDelete = canWrite && projectStatus === 'draft'

  const handleFileChange = (selected: File | null) => {
    setFile(selected)
    setApiError(null)
    setProgress(0)
    if (!selected) {
      setFileError(null)
      return
    }
    const validation = validateUploadFile(selected, documentType)
    setFileError(validation.ok ? null : validation.message)
  }

  const handleUpload = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setApiError(null)
    if (!file) {
      setFileError('Choose a document to upload.')
      return
    }
    const validation = validateUploadFile(file, documentType)
    if (!validation.ok) {
      setFileError(validation.message)
      return
    }
    setFileError(null)
    setUploading(true)
    try {
      const uploaded = await uploadProjectDocument(
        projectId,
        documentType,
        file,
        { onProgress: setProgress },
      )
      notify({
        title: 'Document uploaded',
        description: `${uploaded.original_filename} was stored privately and linked to this project.`,
        variant: 'success',
      })
      setFile(null)
      setProgress(0)
      if (fileInputRef.current) fileInputRef.current.value = ''
      reload()
    } catch (uploadError) {
      setApiError(toApiError(uploadError).message)
    } finally {
      setUploading(false)
    }
  }

  const handleDelete = async () => {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await deleteProjectDocument(deleteTarget.id)
      notify({
        title: 'Document deleted',
        description: `${deleteTarget.original_filename} was removed from private storage.`,
        variant: 'success',
      })
      setDeleteTarget(null)
      reload()
    } catch (deleteError) {
      notify({
        title: 'Document could not be deleted',
        description: toApiError(deleteError).message,
        variant: 'error',
      })
    } finally {
      setDeleting(false)
    }
  }

  const handleDownload = async (document: ProjectDocument) => {
    setDownloadingId(document.id)
    try {
      await downloadProjectDocument(document)
    } catch (downloadError) {
      notify({
        title: 'Document could not be downloaded',
        description: toApiError(downloadError).message,
        variant: 'error',
      })
    } finally {
      setDownloadingId(null)
    }
  }

  const handleExtract = async (document: ProjectDocument) => {
    setExtractingId(document.id)
    try {
      const extraction = await extractDocument(document.id)
      setLastExtraction(extraction)
      notify({
        title: 'Document extracted',
        description: `${extraction.page_count} page(s) processed and ${extraction.facts.length} candidate fact(s) stored for officer review.`,
        variant: 'success',
      })
      reload()
      onExtracted?.(extraction)
    } catch (extractionError) {
      notify({
        title: 'Document could not be extracted',
        description: toApiError(extractionError).message,
        variant: 'error',
      })
    } finally {
      setExtractingId(null)
    }
  }

  return (
    <div className="space-y-5">
      {canUpload ? (
        <form
          onSubmit={handleUpload}
          className="rounded-lg border bg-muted/20 p-4"
          aria-label="Upload project document"
        >
          <div className="mb-4 flex items-start gap-3">
            <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
              <UploadCloud className="size-4" aria-hidden="true" />
            </span>
            <div>
              <p className="text-sm font-semibold">Upload DPR or supporting document</p>
              <p className="mt-0.5 text-xs leading-relaxed text-muted-foreground">
                PDF, PNG or JPEG up to 25 MB. A DPR must be a PDF. The same file
                cannot be attached twice to one project.
              </p>
            </div>
          </div>

          {fileError ? (
            <p role="alert" className="mb-3 text-xs font-medium text-destructive">
              {fileError}
            </p>
          ) : null}
          {apiError ? (
            <div className="mb-3">
              <Alert variant="error" title="Upload rejected">
                {apiError}
              </Alert>
            </div>
          ) : null}

          <div className="grid gap-3 sm:grid-cols-[210px_minmax(0,1fr)_auto] sm:items-end">
            <Field id="document-type" label="Document type">
              <Select
                id="document-type"
                value={documentType}
                onChange={(event) => {
                  const nextType = event.target.value as DocumentType
                  setDocumentType(nextType)
                  if (file) {
                    const validation = validateUploadFile(file, nextType)
                    setFileError(validation.ok ? null : validation.message)
                  }
                }}
                disabled={uploading}
              >
                {(Object.keys(DOCUMENT_TYPE_LABELS) as DocumentType[]).map(
                  (value) => (
                    <option key={value} value={value}>
                      {DOCUMENT_TYPE_LABELS[value]}
                    </option>
                  ),
                )}
              </Select>
            </Field>

            <Field id="document-file" label="File">
              <Input
                ref={fileInputRef}
                id="document-file"
                type="file"
                accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
                onChange={(event) =>
                  handleFileChange(event.target.files?.[0] ?? null)
                }
                disabled={uploading}
                aria-invalid={Boolean(fileError)}
              />
            </Field>

            <Button type="submit" disabled={uploading || !file}>
              {uploading ? (
                <>
                  <Loader2 className="animate-spin" aria-hidden="true" />
                  Uploading…
                </>
              ) : (
                <>
                  <UploadCloud aria-hidden="true" />
                  Upload
                </>
              )}
            </Button>
          </div>

          {uploading || progress > 0 ? (
            <div className="mt-3">
              <Progress value={progress} label="Document upload progress" />
              <p className="mt-1 text-[11px] text-muted-foreground">
                {progress}% transferred
              </p>
            </div>
          ) : null}
        </form>
      ) : (
        <div className="flex items-start gap-2 rounded-lg border bg-muted/20 p-3 text-xs leading-relaxed text-muted-foreground">
          <Lock className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          {archived
            ? 'Archived projects are read-only. Documents cannot be added or removed.'
            : 'Your role can read project documents but cannot upload or delete them.'}
        </div>
      )}

      {status === 'loading' && !data ? (
        <LoadingState label="Loading project documents" rows={2} />
      ) : null}

      {status === 'error' ? (
        <ErrorState
          message={error?.message ?? 'The document list could not be loaded.'}
          onRetry={reload}
        />
      ) : null}

      {data && data.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No documents attached"
          description="Upload the DPR, cost estimate or supporting approvals when they are available. A missing document is never treated as evidence of compliance."
        />
      ) : null}

      {data && data.length > 0 ? (
        <>
          <div className="flex items-center justify-between gap-2">
            <p className="text-sm font-semibold">
              {data.length} {data.length === 1 ? 'document' : 'documents'}
            </p>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={reload}
              disabled={status === 'loading'}
            >
              <RefreshCw aria-hidden="true" />
              Refresh
            </Button>
          </div>
          <Table aria-label="Project documents">
            <TableHeader>
              <TableRow>
                <TableHead>Document</TableHead>
                <TableHead className="hidden sm:table-cell">Type</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="hidden lg:table-cell">Size</TableHead>
                <TableHead className="hidden md:table-cell">Uploaded</TableHead>
                <TableHead className="text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.map((document) => (
                <TableRow key={document.id}>
                  <TableCell>
                    <p className="max-w-[280px] truncate font-medium">
                      {document.original_filename}
                    </p>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
                      <span>{document.mime_type}</span>
                      {document.page_count ? (
                        <span>· {document.page_count} pages</span>
                      ) : null}
                      {document.ocr_used ? (
                        <Badge variant="outline">OCR used</Badge>
                      ) : null}
                    </div>
                  </TableCell>
                  <TableCell className="hidden sm:table-cell">
                    {DOCUMENT_TYPE_LABELS[document.document_type]}
                  </TableCell>
                  <TableCell>
                    <UploadStatusBadge status={document.upload_status} />
                  </TableCell>
                  <TableCell className="hidden whitespace-nowrap lg:table-cell">
                    {formatFileSize(document.size_bytes)}
                  </TableCell>
                  <TableCell className="hidden whitespace-nowrap text-xs text-muted-foreground md:table-cell">
                    {formatDateTime(document.created_at)}
                  </TableCell>
                  <TableCell className="text-right">
                    <div className="flex justify-end gap-1">
                      {canWrite &&
                      (document.upload_status === 'uploaded' ||
                        document.upload_status === 'failed') ? (
                        <Button
                          type="button"
                          variant="ghost"
                          size="icon"
                          onClick={() => handleExtract(document)}
                          disabled={extractingId === document.id}
                          aria-label={`Extract text and facts from ${document.original_filename}`}
                        >
                          {extractingId === document.id ? (
                            <Loader2 className="animate-spin" aria-hidden="true" />
                          ) : (
                            <ScanText aria-hidden="true" />
                          )}
                        </Button>
                      ) : null}
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        onClick={() => handleDownload(document)}
                        disabled={downloadingId === document.id}
                        aria-label={`Download ${document.original_filename}`}
                      >
                        {downloadingId === document.id ? (
                          <Loader2 className="animate-spin" aria-hidden="true" />
                        ) : (
                          <Download aria-hidden="true" />
                        )}
                      </Button>
                      {canDelete ? (
                        <Button
                          type="button"
                          variant="ghost"
                          size="icon"
                          className="text-muted-foreground hover:text-destructive"
                          onClick={() => setDeleteTarget(document)}
                          aria-label={`Delete ${document.original_filename}`}
                        >
                          <Trash2 aria-hidden="true" />
                        </Button>
                      ) : null}
                    </div>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>

          {lastExtraction ? (
            <div className="space-y-3 rounded-lg border border-info/20 bg-info/5 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-sm font-semibold">
                  Extraction summary · {lastExtraction.document.original_filename}
                </p>
                <div className="flex flex-wrap gap-1.5">
                  <Badge variant="outline">
                    {lastExtraction.page_count} page
                    {lastExtraction.page_count === 1 ? '' : 's'}
                  </Badge>
                  <Badge variant="outline">
                    {lastExtraction.facts.length} candidate fact
                    {lastExtraction.facts.length === 1 ? '' : 's'}
                  </Badge>
                  {lastExtraction.ocr_used ? (
                    <Badge variant="warning">OCR used</Badge>
                  ) : null}
                </div>
              </div>
              <p className="text-xs text-muted-foreground">
                Model {lastExtraction.model_name} · prompt{' '}
                {lastExtraction.prompt_version}. Facts remain unconfirmed until
                reviewed below.
              </p>
              {lastExtraction.injection_warnings.length > 0 ? (
                <Alert
                  variant="warning"
                  title="Instruction-like text detected in the document"
                >
                  <ul className="space-y-1">
                    {lastExtraction.injection_warnings.map((warning) => (
                      <li key={warning}>{warning}</li>
                    ))}
                  </ul>
                </Alert>
              ) : null}
              {lastExtraction.warnings.length > 0 ? (
                <ul className="space-y-1 text-xs text-muted-foreground">
                  {lastExtraction.warnings.map((warning) => (
                    <li key={warning}>{warning}</li>
                  ))}
                </ul>
              ) : null}
              {lastExtraction.limitations.length > 0 ? (
                <ul className="space-y-1 text-xs text-muted-foreground">
                  {lastExtraction.limitations.map((limitation) => (
                    <li key={limitation}>{limitation}</li>
                  ))}
                </ul>
              ) : null}
            </div>
          ) : null}
        </>
      ) : null}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete this document?"
        description={
          <>
            <strong className="font-semibold text-foreground">
              {deleteTarget?.original_filename}
            </strong>{' '}
            will be removed from private storage. This is only permitted while
            the project is a draft and cannot be undone.
          </>
        }
        confirmLabel="Delete document"
        destructive
        busy={deleting}
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  )
}
