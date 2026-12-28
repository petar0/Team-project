import { useId, useState } from 'react'
import { useDraft } from '../../hooks/useDraft'
import { MAX_YEAR, MIN_YEAR } from '../../utils/discoverParams'

interface YearRangeFilterProps {
  from: number | null
  to: number | null
  onChange: (range: { yearFrom: number | null; yearTo: number | null }) => void
}

const parseYear = (text: string) => (text === '' ? null : Number(text))

function findProblem(from: string, to: string): string | null {
  const isValid = (text: string) => {
    if (text === '') return true
    return /^\d{4}$/.test(text) && Number(text) >= MIN_YEAR && Number(text) <= MAX_YEAR
  }
  if (!isValid(from) || !isValid(to)) return `Enter years between ${MIN_YEAR} and ${MAX_YEAR}.`
  if (from && to && Number(from) > Number(to)) return 'The first year must not be after the second.'
  return null
}

/** Applies the years on Enter or when leaving a field, so half-typed years never search. */
export function YearRangeFilter({ from, to, onChange }: YearRangeFilterProps) {
  const id = useId()
  const [problem, setProblem] = useState<string | null>(null)
  // One draft for both fields: they are checked and applied together.
  const { draft, setDraft, commit } = useDraft(`${from ?? ''}-${to ?? ''}`, (value) => {
    const [first, second] = value.split('-')
    onChange({ yearFrom: parseYear(first), yearTo: parseYear(second) })
  })
  const [draftFrom, draftTo] = draft.split('-')

  const apply = () => {
    const found = findProblem(draftFrom, draftTo)
    setProblem(found)
    if (!found) commit(draft)
  }

  const field = (name: 'from' | 'to', value: string) => (
    <div className="flex-1">
      <label htmlFor={`${id}-${name}`} className="mb-1 block text-sm text-mist">
        {name === 'from' ? 'From' : 'To'}
      </label>
      <input
        id={`${id}-${name}`}
        type="text"
        inputMode="numeric"
        maxLength={4}
        value={value}
        placeholder="Any"
        aria-invalid={problem ? true : undefined}
        aria-describedby={problem ? `${id}-problem` : undefined}
        onChange={(event) => {
          const digits = event.target.value.replace(/\D/g, '')
          setProblem(null)
          setDraft(name === 'from' ? `${digits}-${draftTo}` : `${draftFrom}-${digits}`)
        }}
        onBlur={apply}
        className={`h-11 w-full rounded-md border bg-raised px-3 tabular-nums outline-offset-0 placeholder:text-mist ${
          problem ? 'border-rose' : 'border-line hover:border-mist/60'
        }`}
      />
    </div>
  )

  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault()
        apply()
      }}
    >
      <fieldset>
        <legend className="mb-2 font-semibold">Release year</legend>
        <div className="flex gap-3">
          {field('from', draftFrom)}
          {field('to', draftTo)}
        </div>
        {/* Lets Enter submit the form in every browser. */}
        <button type="submit" className="sr-only" tabIndex={-1} aria-hidden="true">
          Apply years
        </button>
      </fieldset>
      {problem && (
        <p id={`${id}-problem`} role="alert" className="mt-2 text-sm text-rose">
          {problem}
        </p>
      )}
    </form>
  )
}
