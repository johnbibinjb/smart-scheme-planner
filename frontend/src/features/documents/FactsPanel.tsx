import { Check, Loader2, Pencil, RefreshCw, ShieldQuestion, X } from 'lucide-react'
import { useState, type FormEvent } from 'react'

import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
import { Alert } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Field, Input, Textarea } from '@/components/ui/form'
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
import { formatDateTime, humanise } from '@/lib/format'
import { toApiError } from '@/services/api/client'
import { listProjectFacts, reviewFact } from '@/services/api/documents'
import {
  FACT_FIELD_LABELS,
  type FactStatus,
  type ExtractedFact,
} from '@/types/documents'

const STATUS_VARIANTS: Record<
  FactStatus,
  'outline' | 'success' | 'info' | 'destructive'
> = {
  extracted: 'outline',
  confirmed: 'success',
  corrected: 'info',
  rejected: 'destructive',
}

function factValue(fact: ExtractedFact): string {
  if (fact.value_num !== null) return fact.value_num
  if (fact.value_bool !== null) return fact.value_bool ? 'Yes' : 'No'
  if (fact.value_date !== null) return fact.value_date
  if (fact.value_text !== null) return fact.value_text
  if (fact.value_json !== null) return JSON.stringify(fact.value_json)
  return 'No value'
}

function confidenceLabel(fact: ExtractedFact): string {
  const value = Number(fact.confidence)
  return Number.isFinite(value) ? `${Math.round(value * 100)}%` : '—'
}

function CorrectionForm({
  fact,
  onDone,
  onCancel,
}: {
  fact: ExtractedFact
  onDone: () => void
  onCancel: () => void
}) {
  const { notify } = useToast()
  const kind = fact.value_num !== null
    ? 'number'
    : fact.value_bool !== null
      ? 'boolean'
      : fact.value_date !== null
        ? 'date'
        : 'text'
  const [value, setValue] = useState(
    kind === 'boolean' ? String(fact.value_bool) : factValue(fact),
  )
  const [note, setNote] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setError(null)
    if (!note.trim()) {
      setError('Explain why the extracted value is being corrected.')
      return
    }
    if (!value.trim()) {
      setError('Enter the corrected value.')
      return
    }
    setSaving(true)
    try {
      await reviewFact(fact.id, {
        status: 'corrected',
        reviewer_note: note.trim(),
        ...(kind === 'number' ? { value_num: value } : {}),
        ...(kind === 'boolean' ? { value_bool: value === 'true' } : {}),
        ...(kind === 'date' ? { value_date: value } : {}),
        ...(kind === 'text' ? { value_text: value } : {}),
      })
      notify({
        title: 'Fact corrected',
        description:
          'The machine-extracted value is retained in the audit trail and this correction is stored as a new fact.',
        variant: 'success',
      })
      onDone()
    } catch (reviewError) {
      setError(toApiError(reviewError).message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="mt-3 space-y-3 rounded-md border bg-muted/20 p-3">
      <Field id={`fact-${fact.id}-value`} label="Corrected value" required>
        {kind === 'boolean' ? (
          <select
            id={`fact-${fact.id}-value`}
            className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm"
            value={value}
            onChange={(event) => setValue(event.target.value)}
            disabled={saving}
          >
            <option value="true">Yes</option>
            <option value="false">No</option>
          </select>
        ) : (
          <Input
            id={`fact-${fact.id}-value`}
            type={kind === 'number' ? 'number' : kind === 'date' ? 'date' : 'text'}
            step={kind === 'number' ? '0.01' : undefined}
            value={value}
            onChange={(event) => setValue(event.target.value)}
            disabled={saving}
          />
        )}
      </Field>
      <Field
        id={`fact-${fact.id}-note`}
        label="Reviewer note"
        required
        hint="Recorded against the correction and never overwritten."
      >
        <Textarea
          id={`fact-${fact.id}-note`}
          value={note}
          onChange={(event) => setNote(event.target.value)}
          disabled={saving}
          maxLength={2000}
        />
      </Field>
      {error ? (
        <p role="alert" className="text-xs font-medium text-destructive">
          {error}
        </p>
      ) : null}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" size="sm" disabled={saving}>
          {saving ? (
            <Loader2 className="animate-spin" aria-hidden="true" />
          ) : (
            <Check aria-hidden="true" />
          )}
          Save correction
        </Button>
        <Button
          type="button"
          size="sm"
          variant="ghost"
          onClick={onCancel}
          disabled={saving}
        >
          Cancel
        </Button>
      </div>
    </form>
  )
}

export function FactsPanel({
  projectId,
  canReview,
  refreshKey = 0,
}: {
  projectId: string
  canReview: boolean
  refreshKey?: number
}) {
  const { notify } = useToast()
  const [editingId, setEditingId] = useState<string | null>(null)
  const [busyId, setBusyId] = useState<string | null>(null)

  const { status, data, error, reload } = useAsyncData(
    (signal) => listProjectFacts(projectId, signal),
    [projectId, refreshKey],
  )

  const handleReview = async (
    fact: ExtractedFact,
    action: 'confirmed' | 'rejected',
  ) => {
    setBusyId(fact.id)
    try {
      await reviewFact(fact.id, {
        status: action,
        ...(action === 'rejected'
          ? { reviewer_note: 'Rejected by officer during fact review' }
          : {}),
      })
      notify({
        title: action === 'confirmed' ? 'Fact confirmed' : 'Fact rejected',
        description: `${FACT_FIELD_LABELS[fact.field_key] ?? fact.field_key} was updated.`,
        variant: 'success',
      })
      reload()
    } catch (reviewError) {
      notify({
        title: 'Fact could not be reviewed',
        description: toApiError(reviewError).message,
        variant: 'error',
      })
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-sm font-semibold">Extracted project facts</p>
          <p className="text-xs text-muted-foreground">
            Only confirmed or corrected facts are treated as available. A pending
            fact never silently satisfies a rule.
          </p>
        </div>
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

      {status === 'loading' && !data ? (
        <LoadingState label="Loading extracted facts" rows={2} />
      ) : null}

      {status === 'error' ? (
        <ErrorState
          message={error?.message ?? 'Extracted facts could not be loaded.'}
          onRetry={reload}
        />
      ) : null}

      {data && data.length === 0 ? (
        <EmptyState
          icon={ShieldQuestion}
          title="No facts have been extracted"
          description="Upload a DPR and run extraction. Facts that are not extracted or reviewed remain unavailable to the rule evaluator, which may produce PENDING results."
        />
      ) : null}

      {data && data.length > 0 ? (
        <Table aria-label="Extracted project facts">
          <TableHeader>
            <TableRow>
              <TableHead>Fact</TableHead>
              <TableHead>Value</TableHead>
              <TableHead className="hidden sm:table-cell">Source</TableHead>
              <TableHead>Status</TableHead>
              <TableHead className="text-right">Review</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.map((fact) => (
              <TableRow key={fact.id} className="align-top">
                <TableCell>
                  <p className="font-medium">
                    {FACT_FIELD_LABELS[fact.field_key] ?? humanise(fact.field_key.replace(/^fact\./, ''))}
                  </p>
                  <p className="mt-0.5 font-mono text-[11px] text-muted-foreground">
                    {fact.field_key}
                  </p>
                  {fact.reviewer_note ? (
                    <p className="mt-1 max-w-xs text-[11px] text-muted-foreground">
                      Note: {fact.reviewer_note}
                    </p>
                  ) : null}
                </TableCell>
                <TableCell className="max-w-[260px] text-sm">
                  {factValue(fact)}
                </TableCell>
                <TableCell className="hidden text-xs text-muted-foreground sm:table-cell">
                  {fact.page_no ? `Page ${fact.page_no}` : 'No page'}
                  <p className="mt-0.5">Confidence {confidenceLabel(fact)}</p>
                  {fact.extraction_model ? (
                    <p className="mt-0.5 break-all font-mono text-[10px]">
                      {fact.extraction_model}
                    </p>
                  ) : null}
                </TableCell>
                <TableCell>
                  <Badge variant={STATUS_VARIANTS[fact.status]}>
                    {humanise(fact.status)}
                  </Badge>
                  {fact.reviewed_at ? (
                    <p className="mt-1 text-[10px] text-muted-foreground">
                      {formatDateTime(fact.reviewed_at)}
                    </p>
                  ) : null}
                </TableCell>
                <TableCell className="text-right">
                  {canReview && fact.status === 'extracted' ? (
                    <div className="flex flex-col items-end gap-1">
                      <div className="flex gap-1">
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          disabled={busyId === fact.id}
                          onClick={() => handleReview(fact, 'confirmed')}
                        >
                          <Check aria-hidden="true" />
                          Confirm
                        </Button>
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          disabled={busyId === fact.id}
                          onClick={() => handleReview(fact, 'rejected')}
                          aria-label={`Reject ${FACT_FIELD_LABELS[fact.field_key] ?? fact.field_key}`}
                        >
                          <X aria-hidden="true" />
                        </Button>
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          disabled={busyId === fact.id}
                          onClick={() =>
                            setEditingId(editingId === fact.id ? null : fact.id)
                          }
                          aria-label={`Correct ${FACT_FIELD_LABELS[fact.field_key] ?? fact.field_key}`}
                        >
                          <Pencil aria-hidden="true" />
                        </Button>
                      </div>
                    </div>
                  ) : (
                    <span className="text-[11px] text-muted-foreground">
                      {canReview ? 'Reviewed' : 'Read only'}
                    </span>
                  )}
                  {editingId === fact.id ? (
                    <CorrectionForm
                      fact={fact}
                      onDone={() => {
                        setEditingId(null)
                        reload()
                      }}
                      onCancel={() => setEditingId(null)}
                    />
                  ) : null}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      ) : null}

      {!canReview ? (
        <Alert variant="info" title="Fact review is restricted">
          Your role can read extracted facts but cannot confirm or correct them.
          Confirmations require the compliance run capability.
        </Alert>
      ) : null}
    </div>
  )
}
