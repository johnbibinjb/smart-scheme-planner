import {
  ArrowLeft,
  Building2,
  CirclePlus,
  FileText,
  Info,
  Loader2,
  MapPin,
  Plus,
  Save,
  Target,
  Trash2,
  Wallet,
} from 'lucide-react'
import type { FormEvent } from 'react'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { Alert } from '@/components/ui/alert'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { LoadingState } from '@/components/common/LoadingState'
import { PageHeader } from '@/components/common/PageHeader'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Field, Input, Select, Textarea } from '@/components/ui/form'
import { useAuth } from '@/contexts/AuthContext'
import { useToast } from '@/contexts/ToastContext'
import { useAsyncData } from '@/hooks/useAsyncData'
import {
  filterBlocks,
  filterDistricts,
  filterPanchayats,
} from '@/lib/scope'
import { formatCurrency } from '@/lib/format'
import {
  isNonNegativeAmount,
  isPositiveAmount,
  parseAmount,
} from '@/lib/validation'
import { toApiError } from '@/services/api/client'
import { createProject, getProject, updateProject } from '@/services/api/projects'
import { getReferenceData } from '@/services/api/reference'
import type { OfficerProfile } from '@/types/auth'
import type {
  Project,
  ProjectActivityInput,
  ProjectBudgetInput,
  ProjectInput,
  ProjectObjectiveInput,
} from '@/types/projects'
import type { ReferenceData } from '@/types/reference'

interface ObjectiveRow {
  key: number
  statement: string
}

interface ActivityRow {
  key: number
  activityCode: string
  description: string
  quantity: string
  unit: string
  estimatedCost: string
}

interface BudgetRow {
  key: number
  component: string
  amount: string
  fundingSourceHint: string
  fiscalYear: string
}

interface FormState {
  title: string
  objectiveText: string
  departmentId: string
  districtId: string
  blockId: string
  panchayatId: string
  address: string
  estimatedCost: string
  fiscalYear: string
  objectives: ObjectiveRow[]
  activities: ActivityRow[]
  budgets: BudgetRow[]
}

let nextRowKey = 1
function rowKey(): number {
  const key = nextRowKey
  nextRowKey += 1
  return key
}

function emptyObjective(): ObjectiveRow {
  return { key: rowKey(), statement: '' }
}

function emptyActivity(): ActivityRow {
  return {
    key: rowKey(),
    activityCode: '',
    description: '',
    quantity: '',
    unit: '',
    estimatedCost: '',
  }
}

function emptyBudget(): BudgetRow {
  return {
    key: rowKey(),
    component: '',
    amount: '',
    fundingSourceHint: '',
    fiscalYear: '',
  }
}

function initialForm(project: Project | null): FormState {
  if (!project) {
    return {
      title: '',
      objectiveText: '',
      departmentId: '',
      districtId: '',
      blockId: '',
      panchayatId: '',
      address: '',
      estimatedCost: '',
      fiscalYear: '',
      objectives: [emptyObjective()],
      activities: [emptyActivity()],
      budgets: [],
    }
  }
  return {
    title: project.title,
    objectiveText: project.objective_text ?? '',
    departmentId: project.department?.id ?? '',
    districtId: project.district.id,
    blockId: project.block?.id ?? '',
    panchayatId: project.panchayat?.id ?? '',
    address: project.location?.address ?? '',
    estimatedCost: project.estimated_cost ?? '',
    fiscalYear: project.fiscal_year ?? '',
    objectives:
      project.objectives.length > 0
        ? [...project.objectives]
            .sort((left, right) => left.sequence - right.sequence)
            .map((objective) => ({
              key: rowKey(),
              statement: objective.statement,
            }))
        : [emptyObjective()],
    activities:
      project.activities.length > 0
        ? project.activities.map((activity) => ({
            key: rowKey(),
            activityCode: activity.activity_code ?? '',
            description: activity.description,
            quantity: activity.quantity ?? '',
            unit: activity.unit ?? '',
            estimatedCost: activity.estimated_cost ?? '',
          }))
        : [emptyActivity()],
    budgets: project.budgets.map((budget) => ({
      key: rowKey(),
      component: budget.component,
      amount: budget.amount,
      fundingSourceHint: budget.funding_source_hint ?? '',
      fiscalYear: budget.fiscal_year ?? '',
    })),
  }
}

interface FormErrors {
  [key: string]: string
}

function validateForm(form: FormState): FormErrors {
  const errors: FormErrors = {}
  const title = form.title.trim()
  if (title.length < 3) errors.title = 'Enter a project title of at least 3 characters.'
  else if (title.length > 300) errors.title = 'Keep the title within 300 characters.'
  if (!form.districtId) errors.districtId = 'Select the district where the project is located.'
  if (form.objectiveText.length > 5000)
    errors.objectiveText = 'The objective summary must be 5,000 characters or fewer.'
  if (form.address.trim().length > 500)
    errors.address = 'The address must be 500 characters or fewer.'
  if (!isNonNegativeAmount(form.estimatedCost))
    errors.estimatedCost = 'Enter a non-negative estimated cost, without a currency symbol.'
  if (form.fiscalYear.trim().length > 16)
    errors.fiscalYear = 'Use 16 characters or fewer (for example, 2026-27).'

  form.objectives.forEach((objective) => {
    if (objective.statement.length > 500) {
      errors[`objective-${objective.key}`] = 'Each objective must be 500 characters or fewer.'
    }
    if (
      form.objectives.filter((item) => item.statement.trim()).length > 50 &&
      objective.statement.trim()
    ) {
      errors.objectives = 'At most 50 objectives can be stored on one project.'
    }
  })

  form.activities.forEach((activity) => {
    const hasContent =
      activity.activityCode.trim() ||
      activity.description.trim() ||
      activity.quantity.trim() ||
      activity.unit.trim() ||
      activity.estimatedCost.trim()
    if (!hasContent) return
    if (!activity.description.trim()) {
      errors[`activity-description-${activity.key}`] =
        'Describe the activity or remove the row.'
    }
    if (activity.description.length > 1000) {
      errors[`activity-description-${activity.key}`] =
        'Keep the activity description within 1,000 characters.'
    }
    if (!isPositiveAmount(activity.quantity)) {
      errors[`activity-quantity-${activity.key}`] =
        'Quantity must be greater than zero.'
    }
    if (!isNonNegativeAmount(activity.estimatedCost)) {
      errors[`activity-cost-${activity.key}`] =
        'Activity cost must be a non-negative amount.'
    }
  })

  form.budgets.forEach((budget) => {
    const hasContent =
      budget.component.trim() ||
      budget.amount.trim() ||
      budget.fundingSourceHint.trim() ||
      budget.fiscalYear.trim()
    if (!hasContent) return
    if (!budget.component.trim()) {
      errors[`budget-component-${budget.key}`] =
        'Enter a budget component or remove the row.'
    }
    if (budget.component.length > 120) {
      errors[`budget-component-${budget.key}`] =
        'Keep the component name within 120 characters.'
    }
    if (!budget.amount.trim() || !isNonNegativeAmount(budget.amount)) {
      errors[`budget-amount-${budget.key}`] =
        'Enter a non-negative budget amount.'
    }
    if (budget.fundingSourceHint.length > 120) {
      errors[`budget-funding-${budget.key}`] =
        'Keep the funding hint within 120 characters.'
    }
    if (budget.fiscalYear.length > 16) {
      errors[`budget-year-${budget.key}`] =
        'Use 16 characters or fewer for the fiscal year.'
    }
  })

  const estimated = parseAmount(form.estimatedCost)
  const budgetTotal = form.budgets.reduce(
    (sum, budget) => sum + (parseAmount(budget.amount) ?? 0),
    0,
  )
  if (estimated !== null && budgetTotal > estimated) {
    errors.budgets = 'Budget components cannot exceed the estimated project cost.'
  }

  return errors
}

function buildPayload(form: FormState): ProjectInput {
  const objectives: ProjectObjectiveInput[] = form.objectives
    .filter((objective) => objective.statement.trim())
    .map((objective, index) => ({
      statement: objective.statement.trim(),
      sequence: index + 1,
    }))

  const activities: ProjectActivityInput[] = form.activities
    .filter((activity) =>
      [
        activity.activityCode,
        activity.description,
        activity.quantity,
        activity.unit,
        activity.estimatedCost,
      ].some((value) => value.trim()),
    )
    .map((activity) => ({
      activity_code: activity.activityCode.trim() || null,
      description: activity.description.trim(),
      quantity: activity.quantity.trim() || null,
      unit: activity.unit.trim() || null,
      estimated_cost: activity.estimatedCost.trim() || null,
    }))

  const budgets: ProjectBudgetInput[] = form.budgets
    .filter((budget) =>
      [
        budget.component,
        budget.amount,
        budget.fundingSourceHint,
        budget.fiscalYear,
      ].some((value) => value.trim()),
    )
    .map((budget) => ({
      component: budget.component.trim(),
      amount: budget.amount.trim(),
      funding_source_hint: budget.fundingSourceHint.trim() || null,
      fiscal_year: budget.fiscalYear.trim() || null,
    }))

  return {
    title: form.title.trim(),
    objective_text: form.objectiveText.trim() || null,
    department_id: form.departmentId || null,
    district_id: form.districtId,
    block_id: form.blockId || null,
    panchayat_id: form.panchayatId || null,
    estimated_cost: form.estimatedCost.trim() || null,
    fiscal_year: form.fiscalYear.trim() || null,
    objectives,
    activities,
    budgets,
    location: form.address.trim()
      ? {
          address: form.address.trim(),
          location_type: null,
        }
      : null,
  }
}

interface ProjectFormProps {
  project: Project | null
  reference: ReferenceData
  user: OfficerProfile
}

function ProjectForm({ project, reference, user }: ProjectFormProps) {
  const navigate = useNavigate()
  const { notify } = useToast()
  const [form, setForm] = useState<FormState>(() => initialForm(project))
  const [errors, setErrors] = useState<FormErrors>({})
  const [apiError, setApiError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const districts = filterDistricts(user, reference.districts)
  const selectedDistrict = districts.find(
    (district) => district.id === form.districtId,
  )
  const blocks = selectedDistrict ? filterBlocks(user, selectedDistrict) : []
  const selectedBlock = blocks.find((block) => block.id === form.blockId)
  const panchayats =
    selectedDistrict && selectedBlock
      ? filterPanchayats(user, selectedDistrict, selectedBlock)
      : []

  const departmentOptions = reference.departments

  const update = <K extends keyof FormState>(key: K, value: FormState[K]) => {
    setForm((current) => ({ ...current, [key]: value }))
  }

  const updateObjective = (key: number, statement: string) => {
    setForm((current) => ({
      ...current,
      objectives: current.objectives.map((row) =>
        row.key === key ? { ...row, statement } : row,
      ),
    }))
  }

  const updateActivity = (
    key: number,
    field: keyof Omit<ActivityRow, 'key'>,
    value: string,
  ) => {
    setForm((current) => ({
      ...current,
      activities: current.activities.map((row) =>
        row.key === key ? { ...row, [field]: value } : row,
      ),
    }))
  }

  const updateBudget = (
    key: number,
    field: keyof Omit<BudgetRow, 'key'>,
    value: string,
  ) => {
    setForm((current) => ({
      ...current,
      budgets: current.budgets.map((row) =>
        row.key === key ? { ...row, [field]: value } : row,
      ),
    }))
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setApiError(null)
    const validation = validateForm(form)
    setErrors(validation)
    if (Object.keys(validation).length > 0) return

    setSubmitting(true)
    try {
      const payload = buildPayload(form)
      const saved = project
        ? await updateProject(project.id, payload)
        : await createProject(payload)
      notify({
        title: project ? 'Project updated' : 'Project created',
        description: `${saved.code} · ${saved.title}`,
        variant: 'success',
      })
      navigate(`/projects/${saved.id}`, { replace: true })
    } catch (error) {
      setApiError(toApiError(error).message)
    } finally {
      setSubmitting(false)
    }
  }

  if (districts.length === 0) {
    return (
      <EmptyState
        icon={MapPin}
        title="No authorized districts are available"
        description="Your role grants do not include a district that can populate this form. Ask an administrator to review your geographic scope."
        action={
          <Button asChild variant="outline">
            <Link to="/projects">Back to projects</Link>
          </Button>
        }
      />
    )
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-6">
      {apiError ? (
        <Alert variant="error" title="The project could not be saved">
          {apiError}
        </Alert>
      ) : null}

      {Object.keys(errors).length > 0 ? (
        <Alert variant="warning" title="Check the highlighted fields">
          The project was not submitted. Correct the validation messages below
          and try again.
        </Alert>
      ) : null}

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_330px]">
        <div className="space-y-6">
          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex items-center gap-2">
                <FileText className="size-4 text-primary" aria-hidden="true" />
                <CardTitle className="text-lg">Project identity</CardTitle>
              </div>
              <CardDescription>
                The title and summary officers will see throughout planning and
                compliance.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-5 pt-6">
              <Field id="title" label="Project title" required error={errors.title}>
                <Input
                  id="title"
                  value={form.title}
                  onChange={(event) => update('title', event.target.value)}
                  maxLength={300}
                  aria-invalid={Boolean(errors.title)}
                  aria-describedby={errors.title ? 'title-error' : undefined}
                  placeholder="e.g. Renovation of village skill-training centre"
                />
              </Field>

              <Field
                id="objective-text"
                label="Objective summary"
                hint="Describe the problem, the intended change and any known constraints."
                error={errors.objectiveText}
              >
                <Textarea
                  id="objective-text"
                  value={form.objectiveText}
                  onChange={(event) => update('objectiveText', event.target.value)}
                  rows={4}
                  maxLength={5000}
                  aria-invalid={Boolean(errors.objectiveText)}
                  placeholder="Summarise the development need and what the project will deliver."
                />
              </Field>

              <div className="grid gap-4 sm:grid-cols-2">
                <Field id="department" label="Department">
                  <Select
                    id="department"
                    value={form.departmentId}
                    onChange={(event) => update('departmentId', event.target.value)}
                  >
                    <option value="">Not specified</option>
                    {departmentOptions.map((department) => (
                      <option key={department.id} value={department.id}>
                        {department.name}
                      </option>
                    ))}
                  </Select>
                </Field>

                <Field
                  id="estimated-cost"
                  label="Estimated cost (INR)"
                  error={errors.estimatedCost}
                  hint="Approximate project cost. Budget components cannot exceed it."
                >
                  <Input
                    id="estimated-cost"
                    inputMode="decimal"
                    value={form.estimatedCost}
                    onChange={(event) => update('estimatedCost', event.target.value)}
                    aria-invalid={Boolean(errors.estimatedCost)}
                    placeholder="e.g. 2500000"
                  />
                </Field>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <Field
                  id="fiscal-year"
                  label="Fiscal year"
                  error={errors.fiscalYear}
                  hint="Use the department's format, for example 2026-27."
                >
                  <Input
                    id="fiscal-year"
                    value={form.fiscalYear}
                    onChange={(event) => update('fiscalYear', event.target.value)}
                    maxLength={16}
                    aria-invalid={Boolean(errors.fiscalYear)}
                    placeholder="2026-27"
                  />
                </Field>
                <Field
                  id="state-code"
                  label="State"
                  hint="Derived from the selected district; not separately editable."
                >
                  <Input
                    id="state-code"
                    value={selectedDistrict?.state_code ?? ''}
                    disabled
                    placeholder="Select a district"
                  />
                </Field>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <MapPin className="size-4 text-primary" aria-hidden="true" />
                    <CardTitle className="text-lg">Location</CardTitle>
                  </div>
                  <CardDescription>
                    The location must fall within your authorized role scope.
                  </CardDescription>
                </div>
              </div>
            </CardHeader>
            <CardContent className="space-y-5 pt-6">
              <div className="grid gap-4 sm:grid-cols-3">
                <Field id="district" label="District" required error={errors.districtId}>
                  <Select
                    id="district"
                    value={form.districtId}
                    onChange={(event) => {
                      update('districtId', event.target.value)
                      update('blockId', '')
                      update('panchayatId', '')
                    }}
                    aria-invalid={Boolean(errors.districtId)}
                  >
                    <option value="">Select district</option>
                    {districts.map((district) => (
                      <option key={district.id} value={district.id}>
                        {district.name}
                      </option>
                    ))}
                  </Select>
                </Field>

                <Field id="block" label="Block">
                  <Select
                    id="block"
                    value={form.blockId}
                    onChange={(event) => {
                      update('blockId', event.target.value)
                      update('panchayatId', '')
                    }}
                    disabled={!selectedDistrict || blocks.length === 0}
                  >
                    <option value="">Not specified</option>
                    {blocks.map((block) => (
                      <option key={block.id} value={block.id}>
                        {block.name}
                      </option>
                    ))}
                  </Select>
                </Field>

                <Field id="panchayat" label="Panchayat / village">
                  <Select
                    id="panchayat"
                    value={form.panchayatId}
                    onChange={(event) => update('panchayatId', event.target.value)}
                    disabled={!selectedBlock || panchayats.length === 0}
                  >
                    <option value="">Not specified</option>
                    {panchayats.map((panchayat) => (
                      <option key={panchayat.id} value={panchayat.id}>
                        {panchayat.name}
                      </option>
                    ))}
                  </Select>
                </Field>
              </div>

              <Field
                id="address"
                label="Site address or landmark"
                error={errors.address}
                hint="Optional. Do not include personal data that is not required for the project."
              >
                <Input
                  id="address"
                  value={form.address}
                  onChange={(event) => update('address', event.target.value)}
                  maxLength={500}
                  aria-invalid={Boolean(errors.address)}
                  placeholder="Village, ward or nearby landmark"
                />
              </Field>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <Target className="size-4 text-primary" aria-hidden="true" />
                    <CardTitle className="text-lg">Objectives</CardTitle>
                  </div>
                  <CardDescription>
                    Specific outcomes the project is expected to deliver.
                  </CardDescription>
                </div>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() =>
                    update('objectives', [...form.objectives, emptyObjective()])
                  }
                  disabled={form.objectives.length >= 50}
                >
                  <Plus aria-hidden="true" />
                  Add objective
                </Button>
              </div>
            </CardHeader>
            <CardContent className="space-y-3 pt-6">
              {errors.objectives ? (
                <p className="text-xs font-medium text-destructive">
                  {errors.objectives}
                </p>
              ) : null}
              {form.objectives.map((objective, index) => (
                <div key={objective.key} className="flex items-start gap-2">
                  <span className="mt-2.5 w-6 shrink-0 text-right text-xs font-semibold text-muted-foreground">
                    {index + 1}.
                  </span>
                  <Field
                    id={`objective-${objective.key}`}
                    label={`Objective ${index + 1}`}
                    className="flex-1"
                    error={errors[`objective-${objective.key}`]}
                  >
                    <Input
                      id={`objective-${objective.key}`}
                      value={objective.statement}
                      onChange={(event) =>
                        updateObjective(objective.key, event.target.value)
                      }
                      maxLength={500}
                      placeholder="e.g. Provide certified skills training to 120 rural youth"
                    />
                  </Field>
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="mt-7 shrink-0 text-muted-foreground"
                    onClick={() =>
                      update(
                        'objectives',
                        form.objectives.filter((row) => row.key !== objective.key),
                      )
                    }
                    aria-label={`Remove objective ${index + 1}`}
                  >
                    <Trash2 aria-hidden="true" />
                  </Button>
                </div>
              ))}
              {form.objectives.length === 0 ? (
                <p className="rounded-md border border-dashed bg-muted/20 p-4 text-sm text-muted-foreground">
                  No objectives added. The project can still be saved, but a
                  planning review will be weaker without them.
                </p>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <CirclePlus className="size-4 text-primary" aria-hidden="true" />
                    <CardTitle className="text-lg">Activities</CardTitle>
                  </div>
                  <CardDescription>
                    The works or services the project will actually deliver.
                  </CardDescription>
                </div>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() =>
                    update('activities', [...form.activities, emptyActivity()])
                  }
                  disabled={form.activities.length >= 200}
                >
                  <Plus aria-hidden="true" />
                  Add activity
                </Button>
              </div>
            </CardHeader>
            <CardContent className="space-y-4 pt-6">
              {form.activities.map((activity, index) => (
                <div
                  key={activity.key}
                  className="rounded-lg border bg-background p-4"
                >
                  <div className="mb-3 flex items-center justify-between gap-2">
                    <p className="text-xs font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                      Activity {index + 1}
                    </p>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      className="size-8 text-muted-foreground"
                      onClick={() =>
                        update(
                          'activities',
                          form.activities.filter(
                            (row) => row.key !== activity.key,
                          ),
                        )
                      }
                      aria-label={`Remove activity ${index + 1}`}
                    >
                      <Trash2 aria-hidden="true" />
                    </Button>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <Field
                      id={`activity-code-${activity.key}`}
                      label="Activity code"
                      className="sm:col-span-2"
                    >
                      <Input
                        id={`activity-code-${activity.key}`}
                        value={activity.activityCode}
                        onChange={(event) =>
                          updateActivity(
                            activity.key,
                            'activityCode',
                            event.target.value,
                          )
                        }
                        maxLength={64}
                        placeholder="Optional internal or scheme activity code"
                      />
                    </Field>
                    <Field
                      id={`activity-description-${activity.key}`}
                      label="Description"
                      className="sm:col-span-2"
                      error={errors[`activity-description-${activity.key}`]}
                    >
                      <Input
                        id={`activity-description-${activity.key}`}
                        value={activity.description}
                        onChange={(event) =>
                          updateActivity(
                            activity.key,
                            'description',
                            event.target.value,
                          )
                        }
                        maxLength={1000}
                        aria-invalid={Boolean(
                          errors[`activity-description-${activity.key}`],
                        )}
                        placeholder="What will be delivered?"
                      />
                    </Field>
                    <Field
                      id={`activity-quantity-${activity.key}`}
                      label="Quantity"
                      error={errors[`activity-quantity-${activity.key}`]}
                    >
                      <Input
                        id={`activity-quantity-${activity.key}`}
                        value={activity.quantity}
                        onChange={(event) =>
                          updateActivity(
                            activity.key,
                            'quantity',
                            event.target.value,
                          )
                        }
                        inputMode="decimal"
                        aria-invalid={Boolean(
                          errors[`activity-quantity-${activity.key}`],
                        )}
                        placeholder="e.g. 120"
                      />
                    </Field>
                    <Field id={`activity-unit-${activity.key}`} label="Unit">
                      <Input
                        id={`activity-unit-${activity.key}`}
                        value={activity.unit}
                        onChange={(event) =>
                          updateActivity(activity.key, 'unit', event.target.value)
                        }
                        maxLength={32}
                        placeholder="e.g. trainees, metres"
                      />
                    </Field>
                    <Field
                      id={`activity-cost-${activity.key}`}
                      label="Estimated activity cost (INR)"
                      className="sm:col-span-2"
                      error={errors[`activity-cost-${activity.key}`]}
                    >
                      <Input
                        id={`activity-cost-${activity.key}`}
                        value={activity.estimatedCost}
                        onChange={(event) =>
                          updateActivity(
                            activity.key,
                            'estimatedCost',
                            event.target.value,
                          )
                        }
                        inputMode="decimal"
                        aria-invalid={Boolean(
                          errors[`activity-cost-${activity.key}`],
                        )}
                        placeholder="Optional"
                      />
                    </Field>
                  </div>
                </div>
              ))}
              {form.activities.length === 0 ? (
                <p className="rounded-md border border-dashed bg-muted/20 p-4 text-sm text-muted-foreground">
                  No activities added yet.
                </p>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="border-b bg-muted/30">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <Wallet className="size-4 text-primary" aria-hidden="true" />
                    <CardTitle className="text-lg">Budget components</CardTitle>
                  </div>
                  <CardDescription>
                    Optional breakdown of the estimated cost. The total cannot
                    exceed the project estimate.
                  </CardDescription>
                </div>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() =>
                    update('budgets', [...form.budgets, emptyBudget()])
                  }
                  disabled={form.budgets.length >= 100}
                >
                  <Plus aria-hidden="true" />
                  Add component
                </Button>
              </div>
            </CardHeader>
            <CardContent className="space-y-4 pt-6">
              {errors.budgets ? (
                <p className="text-xs font-medium text-destructive">
                  {errors.budgets}
                </p>
              ) : null}
              {form.budgets.map((budget, index) => (
                <div
                  key={budget.key}
                  className="rounded-lg border bg-background p-4"
                >
                  <div className="mb-3 flex items-center justify-between gap-2">
                    <p className="text-xs font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                      Component {index + 1}
                    </p>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      className="size-8 text-muted-foreground"
                      onClick={() =>
                        update(
                          'budgets',
                          form.budgets.filter((row) => row.key !== budget.key),
                        )
                      }
                      aria-label={`Remove budget component ${index + 1}`}
                    >
                      <Trash2 aria-hidden="true" />
                    </Button>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <Field
                      id={`budget-component-${budget.key}`}
                      label="Component"
                      className="sm:col-span-2"
                      error={errors[`budget-component-${budget.key}`]}
                    >
                      <Input
                        id={`budget-component-${budget.key}`}
                        value={budget.component}
                        onChange={(event) =>
                          updateBudget(budget.key, 'component', event.target.value)
                        }
                        maxLength={120}
                        aria-invalid={Boolean(
                          errors[`budget-component-${budget.key}`],
                        )}
                        placeholder="e.g. Civil works"
                      />
                    </Field>
                    <Field
                      id={`budget-amount-${budget.key}`}
                      label="Amount (INR)"
                      error={errors[`budget-amount-${budget.key}`]}
                    >
                      <Input
                        id={`budget-amount-${budget.key}`}
                        value={budget.amount}
                        onChange={(event) =>
                          updateBudget(budget.key, 'amount', event.target.value)
                        }
                        inputMode="decimal"
                        aria-invalid={Boolean(
                          errors[`budget-amount-${budget.key}`],
                        )}
                        placeholder="e.g. 1500000"
                      />
                    </Field>
                    <Field
                      id={`budget-funding-${budget.key}`}
                      label="Funding source hint"
                      error={errors[`budget-funding-${budget.key}`]}
                    >
                      <Input
                        id={`budget-funding-${budget.key}`}
                        value={budget.fundingSourceHint}
                        onChange={(event) =>
                          updateBudget(
                            budget.key,
                            'fundingSourceHint',
                            event.target.value,
                          )
                        }
                        maxLength={120}
                        aria-invalid={Boolean(
                          errors[`budget-funding-${budget.key}`],
                        )}
                        placeholder="Not a confirmed sanction"
                      />
                    </Field>
                    <Field
                      id={`budget-year-${budget.key}`}
                      label="Fiscal year"
                      error={errors[`budget-year-${budget.key}`]}
                    >
                      <Input
                        id={`budget-year-${budget.key}`}
                        value={budget.fiscalYear}
                        onChange={(event) =>
                          updateBudget(budget.key, 'fiscalYear', event.target.value)
                        }
                        maxLength={16}
                        aria-invalid={Boolean(
                          errors[`budget-year-${budget.key}`],
                        )}
                        placeholder="2026-27"
                      />
                    </Field>
                  </div>
                </div>
              ))}
              {form.budgets.length === 0 ? (
                <p className="rounded-md border border-dashed bg-muted/20 p-4 text-sm text-muted-foreground">
                  No budget breakdown added. The estimated cost is still saved.
                </p>
              ) : null}
            </CardContent>
          </Card>
        </div>

        <aside className="space-y-4">
          <Card className="border-dashed bg-muted/20">
            <CardHeader>
              <div className="flex items-center gap-2">
                <Info className="size-4 text-primary" aria-hidden="true" />
                <CardTitle className="text-lg">Record preview</CardTitle>
              </div>
              <CardDescription>
                Values update as you type. Nothing is sent to the API until you
                save.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                  Title
                </p>
                <p className="mt-1 font-medium">
                  {form.title.trim() || 'Untitled project'}
                </p>
              </div>
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                  Location
                </p>
                <p className="mt-1">
                  {[
                    panchayats.find((item) => item.id === form.panchayatId)?.name,
                    selectedBlock?.name,
                    selectedDistrict?.name,
                    selectedDistrict?.state_code,
                  ]
                    .filter(Boolean)
                    .join(', ') || 'Not selected'}
                </p>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                    Estimated cost
                  </p>
                  <p className="mt-1">{formatCurrency(form.estimatedCost)}</p>
                </div>
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                    Objectives
                  </p>
                  <p className="mt-1">
                    {form.objectives.filter((item) => item.statement.trim()).length}
                  </p>
                </div>
              </div>
            </CardContent>
          </Card>

          <Card className="border-info/20 bg-info/5">
            <CardContent className="p-5">
              <div className="flex items-start gap-2">
                <Building2 className="mt-0.5 size-4 shrink-0 text-info" aria-hidden="true" />
                <div>
                  <p className="text-sm font-semibold">Fields deferred by the schema</p>
                  <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
                    Project category, beneficiary counts and expected outcome
                    metrics are not stored by the current project contract. They
                    are not collected here and are never inferred. The planning
                    engine receives only the fields recorded on the project.
                  </p>
                </div>
              </div>
            </CardContent>
          </Card>

          {project ? (
            <Card>
              <CardContent className="p-5 text-xs leading-relaxed text-muted-foreground">
                <p className="text-sm font-semibold text-foreground">
                  Editing {project.code}
                </p>
                <p className="mt-1">
                  Saving replaces the objectives, activities, budgets and site
                  location with the values shown here. Status changes are made
                  separately from the project detail page.
                </p>
              </CardContent>
            </Card>
          ) : null}
        </aside>
      </div>

      <div className="sticky bottom-0 -mx-4 flex flex-col-reverse gap-2 border-t bg-background/95 px-4 py-3 backdrop-blur sm:flex-row sm:justify-end sm:px-6 lg:-mx-10 lg:px-10">
        <Button asChild variant="outline">
          <Link to={project ? `/projects/${project.id}` : '/projects'}>
            <ArrowLeft aria-hidden="true" />
            Cancel
          </Link>
        </Button>
        <Button type="submit" disabled={submitting}>
          {submitting ? (
            <>
              <Loader2 className="animate-spin" aria-hidden="true" />
              Saving…
            </>
          ) : (
            <>
              <Save aria-hidden="true" />
              {project ? 'Save changes' : 'Create project'}
            </>
          )}
        </Button>
      </div>
    </form>
  )
}

export function ProjectFormPage() {
  const { projectId } = useParams<{ projectId: string }>()
  const { user } = useAuth()
  const isEdit = Boolean(projectId)

  const { status, data, error, reload } = useAsyncData(
    async (signal) => {
      const [reference, project] = await Promise.all([
        getReferenceData(),
        projectId ? getProject(projectId, signal) : Promise.resolve(null),
      ])
      return { reference, project }
    },
    [projectId],
  )

  const project = data?.project ?? null
  const editable = project
    ? project.status === 'draft' || project.status === 'planning'
    : true

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <PageHeader
        eyebrow={isEdit ? 'Edit project' : 'New project'}
        title={isEdit ? project?.title ?? 'Edit project' : 'Create a development project'}
        description={
          isEdit
            ? 'Update the project record. Only draft and planning projects are editable.'
            : 'Capture the location, objectives, activities and estimated budget that planning and compliance reviews will use.'
        }
        actions={
          <Button asChild variant="outline">
            <Link to={project ? `/projects/${project.id}` : '/projects'}>
              <ArrowLeft aria-hidden="true" />
              Back
            </Link>
          </Button>
        }
      />

      {status === 'loading' && !data ? (
        <LoadingState label="Loading project record" rows={4} />
      ) : null}

      {status === 'error' ? (
        <ErrorState
          message={error?.message ?? 'The project record could not be loaded.'}
          onRetry={reload}
        />
      ) : null}

      {data && user ? (
        project && !editable ? (
          <Alert variant="warning" title="This project is read-only">
            A project in {project.status.replace(/_/g, ' ')} state cannot be
            edited. Return to the project to review its record or change its
            status where the permitted transition allows it.
          </Alert>
        ) : (
          <ProjectForm
            key={project?.id ?? 'new'}
            project={project}
            reference={data.reference}
            user={user}
          />
        )
      ) : null}

      {data && project && !editable ? (
        <Button asChild variant="outline">
          <Link to={`/projects/${project.id}`}>
            <ArrowLeft aria-hidden="true" />
            Back to project
          </Link>
        </Button>
      ) : null}
    </div>
  )
}
