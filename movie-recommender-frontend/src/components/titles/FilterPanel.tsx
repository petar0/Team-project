import { useId } from 'react'
import type { AsyncState } from '../../hooks/useAsync'
import type { Genre, TitleType } from '../../types/title'
import { MAX_GENRES, type DiscoverFilters } from '../../utils/discoverParams'
import { Button } from '../ui/Button'
import { Select } from '../ui/Select'
import { YearRangeFilter } from './YearRangeFilter'

const TYPES: { value: TitleType | null; label: string }[] = [
  { value: null, label: 'All' },
  { value: 'movie', label: 'Movies' },
  { value: 'series', label: 'Series' },
]
const SCORES = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]

interface FilterPanelProps {
  filters: DiscoverFilters
  genres: AsyncState<Genre[]>
  onChange: (change: Partial<DiscoverFilters>) => void
}

export function FilterPanel({ filters, genres, onChange }: FilterPanelProps) {
  const id = useId()

  const isSelected = (genre: Genre) =>
    filters.genres.some((name) => name.toLowerCase() === genre.name.toLowerCase())

  const toggleGenre = (genre: Genre) => {
    const others = filters.genres.filter((name) => name.toLowerCase() !== genre.name.toLowerCase())
    onChange({ genres: isSelected(genre) ? others : [...filters.genres, genre.name] })
  }

  const readScore = (value: string) => (value === '' ? null : Number(value))

  return (
    <div className="space-y-8">
      <fieldset>
        <legend className="mb-2 font-semibold">Type</legend>
        <div className="grid grid-cols-3 rounded-md border border-line bg-raised p-1">
          {TYPES.map(({ value, label }) => (
            <label
              key={label}
              className="relative grid h-9 cursor-pointer place-items-center rounded text-sm font-medium text-mist transition-colors hover:text-paper has-checked:bg-violet has-checked:text-white has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-lilac"
            >
              <input
                type="radio"
                name={`${id}-type`}
                className="sr-only"
                checked={filters.type === value}
                onChange={() => onChange({ type: value })}
              />
              {label}
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset>
        <legend className="font-semibold">Genre</legend>
        <p className="mt-0.5 mb-3 text-sm text-mist">Shows titles with any genre you pick.</p>
        {genres.data ? (
          <div className="grid grid-cols-2 gap-x-3">
            {genres.data.map((genre) => {
              const checked = isSelected(genre)
              return (
                <label key={genre.id} className="flex min-h-9 cursor-pointer items-center gap-2.5">
                  <input
                    type="checkbox"
                    className="checkbox"
                    checked={checked}
                    disabled={!checked && filters.genres.length >= MAX_GENRES}
                    onChange={() => toggleGenre(genre)}
                  />
                  <span className={`text-[0.95rem] ${checked ? '' : 'text-mist'}`}>
                    {genre.name}
                  </span>
                </label>
              )
            })}
          </div>
        ) : genres.error ? (
          <div role="alert" className="text-sm text-mist">
            <p>Genres didn’t load.</p>
            <Button variant="quiet" className="px-0" onClick={genres.reload}>
              Try again
            </Button>
          </div>
        ) : (
          <div className="skeleton h-56" />
        )}
      </fieldset>

      <YearRangeFilter from={filters.yearFrom} to={filters.yearTo} onChange={onChange} />

      <fieldset>
        <legend className="mb-2 font-semibold">Average rating</legend>
        <div className="flex gap-3">
          <Select
            label="From"
            value={filters.minRating ?? ''}
            onChange={(event) => onChange({ minRating: readScore(event.target.value) })}
          >
            <option value="">Any</option>
            {SCORES.map((score) => (
              <option
                key={score}
                value={score}
                disabled={filters.maxRating !== null && score > filters.maxRating}
              >
                {score}
              </option>
            ))}
          </Select>
          <Select
            label="To"
            value={filters.maxRating ?? ''}
            onChange={(event) => onChange({ maxRating: readScore(event.target.value) })}
          >
            <option value="">Any</option>
            {SCORES.map((score) => (
              <option
                key={score}
                value={score}
                disabled={filters.minRating !== null && score < filters.minRating}
              >
                {score}
              </option>
            ))}
          </Select>
        </div>
      </fieldset>
    </div>
  )
}
