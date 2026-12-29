import { CircleAlert } from 'lucide-react'
import type { ReactNode } from 'react'
import type { ApiError } from '../../services/apiError'
import { Button } from './Button'

function describe(error: ApiError): string {
  if (error.kind === 'network') {
    return 'CineMatch can’t reach its server. Check your connection, then try again.'
  }
  if (error.kind === 'timeout') return 'The server took too long to answer. Try again in a moment.'
  return error.message
}

interface ErrorStateProps {
  /** What could not be shown, for example "Popular movies didn’t load". */
  title: string
  error: ApiError
  onRetry: () => void
  headingLevel?: 'h1' | 'h2' | 'p'
}

export function ErrorState({ title, error, onRetry, headingLevel: Tag = 'p' }: ErrorStateProps) {
  return (
    <div role="alert" className="flex flex-col items-start gap-3 rounded-md bg-coal p-6">
      <Tag className="flex items-center gap-2 text-lg font-semibold">
        <CircleAlert aria-hidden="true" className="size-5 shrink-0 text-rose" />
        {title}
      </Tag>
      <p className="max-w-prose text-mist">{describe(error)}</p>
      <Button variant="secondary" onClick={onRetry}>
        Try again
      </Button>
    </div>
  )
}

interface EmptyStateProps {
  title: string
  children: ReactNode
  action?: ReactNode
}

export function EmptyState({ title, children, action }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-start gap-3 py-8">
      <p className="display text-3xl sm:text-4xl">{title}</p>
      <p className="max-w-prose text-mist">{children}</p>
      {action && <div className="mt-3">{action}</div>}
    </div>
  )
}

export function FormMessage({ children }: { children: ReactNode }) {
  return (
    <p role="alert" className="flex gap-2 rounded-md border border-rose/40 bg-rose/10 p-3 text-sm">
      <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-rose" />
      <span>{children}</span>
    </p>
  )
}
