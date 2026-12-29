// Mirrors movie-recommender-backend/app/schemas/common.py
export interface Page<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface PageQuery {
  page?: number
  page_size?: number
}

export interface FieldError {
  field: string
  message: string
}

/** Body of every error response; `errors` is present only with status 422. */
export interface ErrorBody {
  detail: string
  errors?: FieldError[]
}
