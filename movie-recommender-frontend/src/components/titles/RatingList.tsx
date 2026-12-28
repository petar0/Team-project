import { Trash2 } from 'lucide-react'
import { useCallback, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useAsync } from '../../hooks/useAsync'
import { useLibrary } from '../../hooks/useLibrary'
import { listRatings } from '../../services/libraryService'
import type { Rating } from '../../types/library'
import { readPage } from '../../utils/discoverParams'
import { formatDate, formatType, formatYears } from '../../utils/format'
import { ButtonLink } from '../ui/Button'
import { EmptyState, ErrorState } from '../ui/Messages'
import { Pagination } from '../ui/Pagination'
import { Poster } from './Poster'

const PAGE_SIZE = 10
const SCORES = [10, 9, 8, 7, 6, 5, 4, 3, 2, 1]

const hrefFor = (page: number) => (page === 1 ? '/profile#ratings' : `/profile?page=${page}#ratings`)

export function RatingList() {
  const [searchParams] = useSearchParams()
  const page = readPage(searchParams)
  const revision = useLibrary().revisions.ratings

  const load = useCallback(
    (signal: AbortSignal) => {
      void revision // A changed rating has to be read again.
      return listRatings({ page, page_size: PAGE_SIZE }, signal)
    },
    [page, revision],
  )
  const ratings = useAsync(load)
  const result = ratings.data ?? (ratings.isLoading ? ratings.previousData : undefined)

  if (ratings.error) {
    return (
      <ErrorState
        title="Your ratings didn’t load"
        error={ratings.error}
        onRetry={ratings.reload}
      />
    )
  }
  if (!result) {
    return (
      <div role="status" className="space-y-3">
        <span className="sr-only">Loading your ratings</span>
        {[1, 2, 3, 4].map((n) => (
          <div key={n} className="skeleton h-24" />
        ))}
      </div>
    )
  }
  if (result.total === 0) {
    return (
      <EmptyState
        title="You haven’t rated anything yet"
        action={<ButtonLink to="/discover">Find titles you’ve seen</ButtonLink>}
      >
        Rate a few movies or series you know, and your recommendations get closer to your taste.
      </EmptyState>
    )
  }
  if (result.items.length === 0) {
    return (
      <EmptyState
        title="Nothing left on this page"
        action={
          <ButtonLink to={hrefFor(result.pages)} variant="secondary">
            Go to the last page
          </ButtonLink>
        }
      >
        Your other ratings are on the earlier pages.
      </EmptyState>
    )
  }

  return (
    <>
      <ul aria-busy={ratings.isLoading} className="border-t border-line">
        {result.items.map((rating) => (
          <RatingItem key={rating.title.id} rating={rating} />
        ))}
      </ul>
      <Pagination
        page={result.page}
        pages={result.pages}
        hrefFor={hrefFor}
        label="Pages of ratings"
      />
    </>
  )
}

function RatingItem({ rating }: { rating: Rating }) {
  const { title, score, updated_at } = rating
  const { rate, removeRating } = useLibrary()
  const [isBusy, setIsBusy] = useState(false)
  const years = formatYears(title)

  const run = async (action: () => Promise<unknown>) => {
    setIsBusy(true)
    await action()
    setIsBusy(false)
  }

  return (
    <li className="flex items-center gap-4 border-b border-line py-4">
      <Link to={`/titles/${title.id}`} tabIndex={-1} aria-hidden="true" className="w-12 shrink-0">
        <Poster title={title} />
      </Link>
      <div className="min-w-0 flex-1">
        <Link to={`/titles/${title.id}`} className="rounded font-semibold hover:text-lilac">
          {title.name}
        </Link>
        <p className="mt-0.5 flex flex-wrap gap-x-3 text-sm text-mist">
          <span>{formatType(title.title_type)}</span>
          {years && <span>{years}</span>}
          <span className="max-sm:hidden">Rated {formatDate(updated_at)}</span>
        </p>
      </div>
      <select
        aria-label={`Your rating of ${title.name}`}
        value={score}
        disabled={isBusy}
        onChange={(event) => {
          const next = Number(event.target.value)
          void run(() => rate(title, next))
        }}
        className="h-11 rounded-md border border-line bg-raised px-2 font-semibold tabular-nums hover:border-mist/60 disabled:opacity-60"
      >
        {SCORES.map((value) => (
          <option key={value} value={value}>
            {value} / 10
          </option>
        ))}
      </select>
      <button
        type="button"
        aria-label={`Remove your rating of ${title.name}`}
        title="Remove rating"
        disabled={isBusy}
        onClick={() => run(() => removeRating(title))}
        className="grid size-11 shrink-0 place-items-center rounded-md text-mist hover:bg-raised hover:text-paper disabled:opacity-60"
      >
        <Trash2 aria-hidden="true" className="size-5" />
      </button>
    </li>
  )
}
