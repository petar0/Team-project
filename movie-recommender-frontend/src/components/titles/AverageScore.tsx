import { Star } from 'lucide-react'
import { formatScore } from '../../utils/format'

export function AverageScore({ value, className = '' }: { value: number | null; className?: string }) {
  if (value === null) return null
  return (
    <span className={`whitespace-nowrap tabular-nums ${className}`}>
      <Star aria-hidden="true" className="mr-1 -mt-[0.15em] inline-block size-[0.85em] fill-current" />
      <span className="sr-only">Average rating</span>
      {formatScore(value)}
    </span>
  )
}
