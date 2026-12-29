import axios from 'axios'
import type { ErrorBody, FieldError } from '../types/common'

export type ApiErrorKind = 'http' | 'network' | 'timeout' | 'unknown'

interface ApiErrorOptions {
  kind: ApiErrorKind
  status?: number
  fieldErrors?: FieldError[]
}

/** The one error type the rest of the application has to know about. */
export class ApiError extends Error {
  readonly kind: ApiErrorKind
  readonly status: number | null
  readonly fieldErrors: FieldError[]

  constructor(message: string, options: ApiErrorOptions) {
    super(message)
    this.name = 'ApiError'
    this.kind = options.kind
    this.status = options.status ?? null
    this.fieldErrors = options.fieldErrors ?? []
  }
}

function isErrorBody(body: unknown): body is ErrorBody {
  return typeof body === 'object' && body !== null && typeof (body as ErrorBody).detail === 'string'
}

export function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error

  if (axios.isAxiosError(error)) {
    if (error.response) {
      const { status, data } = error.response
      const body = isErrorBody(data) ? data : null
      return new ApiError(body?.detail ?? `The server answered with an error (${status}).`, {
        kind: 'http',
        status,
        fieldErrors: Array.isArray(body?.errors) ? body.errors : [],
      })
    }
    if (error.code === 'ECONNABORTED' || error.code === 'ETIMEDOUT') {
      return new ApiError('The server took too long to answer.', { kind: 'timeout' })
    }
    return new ApiError('CineMatch can’t reach its server.', { kind: 'network' })
  }

  return new ApiError('Something unexpected went wrong.', { kind: 'unknown' })
}

export function hasStatus(error: unknown, status: number): boolean {
  return error instanceof ApiError && error.status === status
}
