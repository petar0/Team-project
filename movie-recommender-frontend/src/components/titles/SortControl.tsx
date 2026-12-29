import { ArrowDown, ArrowUp } from 'lucide-react'
import type { SortBy, SortOrder } from '../../types/title'
import type { DiscoverFilters } from '../../utils/discoverParams'
import { Select } from '../ui/Select'

const SORTS: { value: SortBy; label: string; asc: string; desc: string }[] = [
  { value: 'popularity', label: 'Popularity', asc: 'Least popular first', desc: 'Most popular first' },
  { value: 'rating', label: 'Rating', asc: 'Lowest first', desc: 'Highest first' },
  { value: 'votes', label: 'Number of votes', asc: 'Fewest first', desc: 'Most first' },
  { value: 'year', label: 'Release year', asc: 'Oldest first', desc: 'Newest first' },
  { value: 'name', label: 'Name', asc: 'A to Z', desc: 'Z to A' },
]

interface SortControlProps {
  filters: DiscoverFilters
  onChange: (change: Partial<DiscoverFilters>) => void
}

export function SortControl({ filters, onChange }: SortControlProps) {
  // Without a choice, the API ranks searches by best match and lists by popularity.
  const isBestMatch = filters.sort === null && filters.q !== ''
  const sort = SORTS.find(({ value }) => value === (filters.sort ?? 'popularity')) ?? SORTS[0]
  const defaultOrder: SortOrder = sort.value === 'name' ? 'asc' : 'desc'
  const order = filters.order ?? defaultOrder
  const OrderIcon = order === 'asc' ? ArrowUp : ArrowDown

  return (
    <div className="flex items-center gap-2">
      <Select
        label="Sort by"
        layout="inline"
        value={isBestMatch ? '' : sort.value}
        onChange={(event) => {
          const next = SORTS.find(({ value }) => value === event.target.value)
          onChange({ sort: next?.value ?? null, order: null })
        }}
      >
        {filters.q && <option value="">Best match</option>}
        {SORTS.map(({ value, label }) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </Select>
      {!isBestMatch && (
        <button
          type="button"
          aria-label={`Order: ${sort[order]}. Reverse it`}
          onClick={() => onChange({ order: order === 'asc' ? 'desc' : 'asc' })}
          className="flex h-11 items-center gap-2 rounded-md border border-line bg-raised px-3 text-sm hover:border-mist/60"
        >
          <OrderIcon aria-hidden="true" className="size-4 text-mist" />
          <span className="max-sm:hidden">{sort[order]}</span>
        </button>
      )}
    </div>
  )
}
