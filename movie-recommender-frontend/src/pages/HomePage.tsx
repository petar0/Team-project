import { useCallback } from 'react'
import { Link } from 'react-router-dom'
import { FeaturedTitles, FeaturedTitlesSkeleton } from '../components/titles/FeaturedTitles'
import { TitleRow } from '../components/titles/TitleRow'
import { ButtonLink } from '../components/ui/Button'
import { ErrorState } from '../components/ui/Messages'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../hooks/useAuth'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { getPersonalOrPopular, getPopular } from '../services/recommendationService'
import { listGenres } from '../services/titleService'
import { getPreferredGenres } from '../services/userService'

const ROW_SIZE = 14
const FEATURED_SIZE = 5

const loadFeatured = (signal: AbortSignal) => getPopular({ limit: FEATURED_SIZE }, signal)
const loadMovies = (signal: AbortSignal) =>
  getPopular({ limit: ROW_SIZE, title_type: 'movie' }, signal)
const loadSeries = (signal: AbortSignal) =>
  getPopular({ limit: ROW_SIZE, title_type: 'series' }, signal)

const SEE_ALL = 'rounded font-semibold text-lilac hover:text-paper'

export function HomePage() {
  useDocumentTitle()
  const { status, user } = useAuth()
  const featured = useAsync(loadFeatured)
  const movies = useAsync(loadMovies)
  const series = useAsync(loadSeries)

  // One message when nothing loads, instead of the same one in every row.
  if (featured.error && movies.error && series.error) {
    return (
      <div className="shell pt-10">
        <ErrorState
          title="CineMatch didn’t load"
          error={featured.error}
          onRetry={() => {
            featured.reload()
            movies.reload()
            series.reload()
          }}
          headingLevel="h1"
        />
      </div>
    )
  }

  return (
    <>
      <h1 className="sr-only">CineMatch: movies and series picked for you</h1>
      {featured.data && featured.data.length > 0 ? (
        <FeaturedTitles items={featured.data} />
      ) : featured.isLoading ? (
        <FeaturedTitlesSkeleton />
      ) : (
        featured.error && (
          <div className="shell pt-10">
            <ErrorState
              title="Popular titles didn’t load"
              error={featured.error}
              onRetry={featured.reload}
            />
          </div>
        )
      )}

      <div className="shell mt-14 space-y-16">
        {status === 'authenticated' && user && <PersonalRow key={user.id} />}
        {status === 'guest' && <GuestInvitation />}
        <TitleRow
          heading="Popular movies"
          state={movies}
          emptyText="No movie has any votes yet."
          action={
            <Link to="/discover?type=movie" className={SEE_ALL}>
              See all movies
            </Link>
          }
        />
        <TitleRow
          heading="Popular series"
          state={series}
          emptyText="No series has any votes yet."
          action={
            <Link to="/discover?type=series" className={SEE_ALL}>
              See all series
            </Link>
          }
        />
        <GenreIndex />
      </div>
    </>
  )
}

function PersonalRow() {
  const personal = useAsync(
    useCallback((signal: AbortSignal) => getPersonalOrPopular(ROW_SIZE, signal), []),
  )
  const preferences = useAsync(getPreferredGenres)

  const { data } = personal
  const isOnlyPopular = data?.items.every((item) => item.algorithm === 'popularity') ?? false
  const hasNoGenres = preferences.data?.length === 0

  let intro = null
  if (data?.isFallback) {
    intro = 'Your personal picks aren’t available right now, so these are popular titles.'
  } else if (isOnlyPopular && hasNoGenres) {
    intro = (
      <>
        These are popular titles for now.{' '}
        <Link
          to="/profile#genres"
          className="font-semibold text-lilac underline underline-offset-4 hover:text-paper"
        >
          Choose your favorite genres
        </Link>{' '}
        to make this list yours.
      </>
    )
  }

  return (
    <TitleRow
      heading="Picked for you"
      state={{ ...personal, data: data?.items }}
      intro={intro}
      showReasons
      emptyText="You have rated or favorited everything here. New titles will show up in this row."
    />
  )
}

function GuestInvitation() {
  return (
    <section
      aria-labelledby="invitation"
      className="flex flex-col gap-6 border-l-4 border-violet bg-coal p-6 sm:p-8 md:flex-row md:items-center md:justify-between"
    >
      <div>
        <h2 id="invitation" className="display text-3xl sm:text-4xl">
          Get picks of your own
        </h2>
        <p className="mt-3 max-w-[58ch] text-mist">
          Create an account, choose the genres you like and rate what you’ve seen. CineMatch
          recommends what to watch next and keeps your watchlist.
        </p>
      </div>
      <div className="flex shrink-0 flex-wrap gap-3">
        <ButtonLink to="/register">Create account</ButtonLink>
        <ButtonLink to="/login" variant="secondary">
          Sign in
        </ButtonLink>
      </div>
    </section>
  )
}

function GenreIndex() {
  const genres = useAsync(listGenres)

  if (genres.error) {
    return <ErrorState title="Genres didn’t load" error={genres.error} onRetry={genres.reload} />
  }
  if (genres.data?.length === 0) return null

  return (
    <section aria-labelledby="genre-index">
      <h2 id="genre-index" className="display mb-5 text-3xl sm:text-4xl">
        Browse by genre
      </h2>
      {genres.data ? (
        <ul className="flex flex-wrap gap-x-7 gap-y-1 border-t border-line pt-5">
          {genres.data.map((genre) => (
            <li key={genre.id}>
              <Link
                to={`/discover?${new URLSearchParams({ genre: genre.name })}`}
                className="display block rounded py-1.5 text-3xl text-mist transition-colors hover:text-paper sm:text-5xl"
              >
                {genre.name}
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <div className="skeleton h-32" />
      )}
    </section>
  )
}
