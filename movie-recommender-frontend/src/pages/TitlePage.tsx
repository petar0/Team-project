import { ExternalLink } from 'lucide-react'
import { useCallback, type ReactNode } from 'react'
import { Link, useParams } from 'react-router-dom'
import { CreditList } from '../components/titles/CreditList'
import { Poster } from '../components/titles/Poster'
import { RatingControl } from '../components/titles/RatingControl'
import { SavedButton } from '../components/titles/SavedButton'
import { TitleFacts } from '../components/titles/TitleFacts'
import { TitleRow } from '../components/titles/TitleRow'
import { ErrorState } from '../components/ui/Messages'
import { useAsync } from '../hooks/useAsync'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { useLibrary } from '../hooks/useLibrary'
import { getSimilar } from '../services/recommendationService'
import { getTitle } from '../services/titleService'
import type { TitleDetail } from '../types/title'
import { formatScore, formatVotes } from '../utils/format'
import { getBandColor } from '../utils/posterArt'
import { NotFoundPage } from './NotFoundPage'

const SIMILAR_COUNT = 12
/** Largest id the API accepts. */
const MAX_ID = 2_147_483_647

export function TitlePage() {
  const { titleId = '' } = useParams()
  const id = /^[1-9]\d*$/.test(titleId) && Number(titleId) <= MAX_ID ? Number(titleId) : null
  // A new key per title resets everything on the page, such as half-made choices.
  return id === null ? <TitleNotFound /> : <TitleView key={id} id={id} />
}

function TitleNotFound() {
  return (
    <NotFoundPage
      title="This title isn’t in the catalogue"
      text="It may have been removed, or the address is mistyped."
    />
  )
}

function TitleView({ id }: { id: number }) {
  const details = useAsync(useCallback((signal: AbortSignal) => getTitle(id, signal), [id]))
  const similar = useAsync(
    useCallback((signal: AbortSignal) => getSimilar(id, SIMILAR_COUNT, signal), [id]),
  )
  const { data: title, error } = details
  useDocumentTitle(title?.name)

  if (!title) {
    if (error?.status === 404) return <TitleNotFound />
    if (error) {
      return (
        <div className="shell pt-10">
          <ErrorState
            title="This title didn’t load"
            error={error}
            onRetry={details.reload}
            headingLevel="h1"
          />
        </div>
      )
    }
    return <TitleSkeleton />
  }

  return (
    <>
      <TitleHeader
        title={title}
        rating={
          <RatingControl
            title={title}
            onRated={(rating) => details.setData((current) => ({ ...current, ...rating.title }))}
            onRemoved={details.reload}
          />
        }
      />
      <div className="shell mt-14 space-y-16">
        <CreditList credits={title.credits} />
        <TitleRow
          heading="Similar titles"
          state={similar}
          showReasons
          emptyText="Nothing in the catalogue is close enough to recommend yet."
        />
      </div>
    </>
  )
}

function TitleHeader({ title, rating }: { title: TitleDetail; rating: ReactNode }) {
  const library = useLibrary()

  return (
    <div style={{ backgroundColor: getBandColor(title) }}>
      <div className="shell grid gap-x-14 gap-y-8 py-8 md:grid-cols-[15rem_minmax(0,1fr)] md:py-14 lg:grid-cols-[20rem_minmax(0,1fr)]">
        <Poster
          title={title}
          priority
          className="w-40 self-start shadow-2xl shadow-black/40 sm:w-52 md:w-full"
        />
        <div>
          <h1 className="display max-w-[18ch] text-5xl wrap-break-word sm:text-6xl lg:text-[5.5rem]">
            {title.name}
          </h1>
          {title.original_name && title.original_name !== title.name && (
            <p className="mt-3 text-lg text-paper/75">Original title: {title.original_name}</p>
          )}
          <TitleFacts title={title} className="mt-5" />
          {title.genres.length > 0 && (
            <ul aria-label="Genres" className="mt-4 flex flex-wrap gap-2">
              {title.genres.map((genre) => (
                <li key={genre.id}>
                  <Link
                    to={`/discover?${new URLSearchParams({ genre: genre.name })}`}
                    className="flex min-h-9 items-center rounded border border-paper/25 px-3 text-sm font-medium hover:border-paper/60"
                  >
                    {genre.name}
                  </Link>
                </li>
              ))}
            </ul>
          )}
          <p className="mt-6 max-w-[62ch] text-lg leading-relaxed text-paper/90">
            {title.overview ?? 'No description is available for this title.'}
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <SavedButton list="watchlist" title={title} />
            <SavedButton list="favorites" title={title} />
          </div>
          <div className="mt-8">{rating}</div>
          {library.status === 'error' && (
            <p role="alert" className="mt-4 text-sm text-paper/85">
              Your lists didn’t load, so saved titles may not be marked.{' '}
              <button
                type="button"
                onClick={library.reload}
                className="rounded font-semibold text-lilac underline underline-offset-4 hover:text-paper"
              >
                Try again
              </button>
            </p>
          )}
          <ImdbLine title={title} />
        </div>
      </div>
    </div>
  )
}

/** The catalogue's own IMDb figures, apart from the average that includes our users. */
function ImdbLine({ title }: { title: TitleDetail }) {
  return (
    <p className="mt-8 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-paper/75">
      {title.external_rating !== null && (
        <span>
          Rated {formatScore(title.external_rating)} on IMDb by {formatVotes(title.external_votes)}
        </span>
      )}
      <a
        href={`https://www.imdb.com/title/${title.imdb_id}/`}
        target="_blank"
        rel="noreferrer"
        className="inline-flex items-center gap-1.5 rounded py-1 underline underline-offset-4 hover:text-paper"
      >
        View on IMDb
        <ExternalLink aria-hidden="true" className="size-3.5" />
        <span className="sr-only">(opens in a new tab)</span>
      </a>
    </p>
  )
}

function TitleSkeleton() {
  return (
    <div role="status" className="bg-coal">
      <span className="sr-only">Loading title</span>
      <div className="shell grid gap-x-14 gap-y-8 py-8 md:grid-cols-[15rem_minmax(0,1fr)] md:py-14 lg:grid-cols-[20rem_minmax(0,1fr)]">
        <div className="skeleton aspect-2/3 w-40 sm:w-52 md:w-full" />
        <div>
          <div className="skeleton h-14 w-4/5 max-w-lg lg:h-20" />
          <div className="skeleton mt-6 h-4 w-60" />
          <div className="skeleton mt-8 h-4 w-full max-w-xl" />
          <div className="skeleton mt-3 h-4 w-3/4 max-w-md" />
          <div className="mt-10 flex gap-3">
            <div className="skeleton h-11 w-44" />
            <div className="skeleton h-11 w-44" />
          </div>
        </div>
      </div>
    </div>
  )
}
