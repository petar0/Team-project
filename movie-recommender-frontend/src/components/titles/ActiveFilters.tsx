import { X } from 'lucide-react'
import { countFilters, type DiscoverFilters } from '../../utils/discoverParams'

interface ActiveFiltersProps {
  filters: DiscoverFilters
  onChange: (change: Partial<DiscoverFilters>) => void
  onClear: () => void
}

function describeRange(from: number | null, to: number | null): string {
  if (from !== null && to !== null) return from === to ? `${from}` : `${from} to ${to}`
  return from !== null ? `${from} or later` : `${to} or earlier`
}

function describeScores(min: number | null, max: number | null): string {
  if (min !== null && max !== null) return `Rated ${min} to ${max}`
  return min !== null ? `Rated ${min} or higher` : `Rated ${max} or lower`
}

export function ActiveFilters({ filters, onChange, onClear }: ActiveFiltersProps) {
  if (countFilters(filters) === 0) return null

  const chips: { label: string; without: Partial<DiscoverFilters> }[] = []
  if (filters.type) {
    chips.push({ label: filters.type === 'movie' ? 'Movies' : 'Series', without: { type: null } })
  }
  for (const genre of filters.genres) {
    chips.push({
      label: genre,
      without: { genres: filters.genres.filter((name) => name !== genre) },
    })
  }
  if (filters.yearFrom !== null || filters.yearTo !== null) {
    chips.push({
      label: describeRange(filters.yearFrom, filters.yearTo),
      without: { yearFrom: null, yearTo: null },
    })
  }
  if (filters.minRating !== null || filters.maxRating !== null) {
    chips.push({
      label: describeScores(filters.minRating, filters.maxRating),
      without: { minRating: null, maxRating: null },
    })
  }

  return (
    <div className="mb-6 flex flex-wrap items-center gap-2">
      <ul aria-label="Active filters" className="contents">
        {chips.map(({ label, without }) => (
          <li key={label}>
            <button
              type="button"
              aria-label={`Remove filter: ${label}`}
              onClick={() => onChange(without)}
              className="flex min-h-9 items-center gap-1.5 rounded-md bg-raised pr-2 pl-3 text-sm hover:bg-line"
            >
              {label}
              <X aria-hidden="true" className="size-3.5 text-mist" />
            </button>
          </li>
        ))}
      </ul>
      <button
        type="button"
        onClick={onClear}
        className="min-h-9 rounded px-2 text-sm font-semibold text-lilac hover:text-paper"
      >
        Clear filters
      </button>
    </div>
  )
}
