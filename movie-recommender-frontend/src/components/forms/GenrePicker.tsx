import { Check } from 'lucide-react'
import type { Genre } from '../../types/title'

interface GenrePickerProps {
  genres: Genre[]
  selected: ReadonlySet<number>
  onChange: (selected: ReadonlySet<number>) => void
  legend: string
  disabled?: boolean
}

/** The API stores at most 50 preferred genres. */
const MAX_SELECTED = 50

export function GenrePicker({ genres, selected, onChange, legend, disabled }: GenrePickerProps) {
  const toggle = (id: number) => {
    const next = new Set(selected)
    if (!next.delete(id)) next.add(id)
    onChange(next)
  }

  return (
    <fieldset disabled={disabled}>
      <legend className="sr-only">{legend}</legend>
      <div className="flex flex-wrap gap-2">
        {genres.map((genre) => {
          const isSelected = selected.has(genre.id)
          return (
            <label
              key={genre.id}
              className={`flex min-h-11 items-center gap-2 rounded-md border px-4 font-medium transition-colors has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-lilac ${
                isSelected
                  ? 'border-violet bg-violet text-white'
                  : 'border-line bg-coal hover:border-mist/60'
              } ${disabled ? 'opacity-60' : 'cursor-pointer'}`}
            >
              <input
                type="checkbox"
                className="sr-only"
                checked={isSelected}
                disabled={!isSelected && selected.size >= MAX_SELECTED}
                onChange={() => toggle(genre.id)}
              />
              {genre.name}
              {isSelected && <Check aria-hidden="true" className="size-4" />}
            </label>
          )
        })}
      </div>
    </fieldset>
  )
}

export function GenrePickerSkeleton() {
  return (
    <div role="status" className="flex flex-wrap gap-2">
      <span className="sr-only">Loading genres</span>
      {[88, 112, 104, 96, 76, 84, 80, 96, 92, 88, 100, 72].map((width, index) => (
        <div key={index} className="skeleton h-11" style={{ width }} />
      ))}
    </div>
  )
}
