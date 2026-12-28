import type { ApiError } from '../services/apiError'

// The same rules as movie-recommender-backend/app/schemas/user.py. The API stays
// the authority; checking here only saves a round trip.
const EMAIL = /^[^\s@]+@[^\s@.]+(\.[^\s@.]+)+$/
const USERNAME = /^[\p{Alphabetic}\p{M}\p{Nd}\p{Pc}.-]+$/u

export type FormErrors<Field extends string> = Partial<Record<Field | 'form', string>>

export function validateEmail(value: string): string | undefined {
  if (!value.trim()) return 'Enter your email.'
  if (!EMAIL.test(value.trim())) return 'Enter a full email address, like name@example.com.'
}

export function validateUsername(value: string): string | undefined {
  const length = [...value].length
  if (length === 0) return 'Choose a username.'
  if (length < 3 || length > 50) return 'Use between 3 and 50 characters.'
  if (!USERNAME.test(value)) return 'Use only letters, numbers, dots, hyphens and underscores.'
}

export function validateNewPassword(value: string): string | undefined {
  const length = [...value].length
  if (length === 0) return 'Choose a password.'
  if (length < 8) return 'Use at least 8 characters.'
  if (length > 128) return 'Use at most 128 characters.'
}

/** Drops the fields without an error, so an empty object means the form is valid. */
export function collectErrors<Field extends string>(
  checks: Record<Field, string | undefined>,
): FormErrors<Field> {
  return Object.fromEntries(
    Object.entries(checks).filter(([, message]) => message !== undefined),
  ) as FormErrors<Field>
}

/** Puts an API error next to the field it is about, or on the form when it has none. */
export function errorsFromApi<Field extends string>(
  error: ApiError,
  fields: readonly Field[],
): FormErrors<Field> {
  const errors: Partial<Record<string, string>> = {}
  for (const { field, message } of error.fieldErrors) {
    if ((fields as readonly string[]).includes(field)) errors[field] ??= message
  }
  if (error.status === 409) {
    // Conflicts name the field only in their text, for example
    // "This email is already registered".
    const named = fields.filter((field) => error.message.toLowerCase().includes(field))
    if (named.length === 1) errors[named[0]] = `${error.message}.`
  }
  if (Object.keys(errors).length === 0) errors.form = error.message
  return errors as FormErrors<Field>
}

/** Moves focus to the first field with an error once React has shown it. */
export function focusFirstError(form: HTMLFormElement) {
  requestAnimationFrame(() => {
    form.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus()
  })
}
