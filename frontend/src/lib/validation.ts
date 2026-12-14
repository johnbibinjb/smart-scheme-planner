export interface ValidationResult {
  ok: boolean
  errors: Record<string, string>
}

export function isValidEmail(value: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim())
}

export function validateLogin(email: string, password: string): ValidationResult {
  const errors: Record<string, string> = {}
  if (!email.trim()) errors.email = 'Enter your official email address.'
  else if (!isValidEmail(email)) errors.email = 'Enter a valid email address.'
  if (!password) errors.password = 'Enter your password.'
  else if (password.length < 8)
    errors.password = 'Passwords are at least 8 characters.'
  else if (password.length > 128)
    errors.password = 'Passwords are at most 128 characters.'
  return { ok: Object.keys(errors).length === 0, errors }
}

export function parseAmount(value: string): number | null {
  const cleaned = value.replace(/,/g, '').trim()
  if (!cleaned) return null
  const parsed = Number(cleaned)
  return Number.isFinite(parsed) ? parsed : null
}

export function isNonNegativeAmount(value: string): boolean {
  if (!value.trim()) return true
  const parsed = parseAmount(value)
  return parsed !== null && parsed >= 0
}

export function isPositiveAmount(value: string): boolean {
  if (!value.trim()) return true
  const parsed = parseAmount(value)
  return parsed !== null && parsed > 0
}

export const MAX_UPLOAD_BYTES = 26_214_400
export const ALLOWED_UPLOAD_EXTENSIONS = ['.pdf', '.png', '.jpg', '.jpeg']

export interface UploadValidation {
  ok: boolean
  message: string | null
}

export function validateUploadFile(
  file: File,
  documentType: string,
): UploadValidation {
  if (file.size === 0) {
    return { ok: false, message: 'The selected file is empty.' }
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    return {
      ok: false,
      message: 'The file exceeds the 25 MB upload limit.',
    }
  }
  const name = file.name.toLowerCase()
  const extension = name.slice(name.lastIndexOf('.'))
  if (!ALLOWED_UPLOAD_EXTENSIONS.includes(extension)) {
    return {
      ok: false,
      message: 'Only PDF, PNG and JPEG files are accepted.',
    }
  }
  if (documentType === 'dpr') {
    const isPdf =
      extension === '.pdf' &&
      (!file.type || file.type === 'application/pdf')
    if (!isPdf) {
      return {
        ok: false,
        message: 'A DPR must be uploaded as a PDF document.',
      }
    }
  }
  if (
    file.type &&
    !['application/pdf', 'image/png', 'image/jpeg'].includes(file.type)
  ) {
    return {
      ok: false,
      message: 'The browser reported a file type the API will not accept.',
    }
  }
  return { ok: true, message: null }
}
