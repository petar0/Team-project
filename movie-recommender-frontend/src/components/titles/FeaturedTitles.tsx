import { useCallback, useState } from 'react'
import { useAsync } from '../../hooks/useAsync'
import { getTitle } from '../../services/titleService'
import type { Recommendation } from '../../types/recommendation'
import { getBandColor } from '../../utils/posterArt'
import { ButtonLink } from '../ui/Button'
import { Poster } from './Poster'
import { SavedButton } from './SavedButton'
import { TitleFacts } from './TitleFacts'

/** Top of the home page: the most popular titles, one shown large at a time. */
export function FeaturedTitles({ items }: { items: Recommendation[] }) {
  const [selectedId, setSelectedId] = useState(items[0].title.id)
  const title = (items.find((item) => item.title.id === selectedId) ?? items[0]).title

  // The list has no overview, so it is read from the details. The panel works without it.
  const details = useAsync(
    useCallback((signal: AbortSignal) => getTitle(title.id, signal), [title.id]),
  )

  return (
    <section
      aria-label="Most popular right now"
      className="transition-colors duration-500"
      style={{ backgroundColor: getBandColor(title) }}
    >
      <div className="shell grid gap-x-16 gap-y-8 py-8 md:grid-cols-[1fr_auto] md:py-14">
        <div className="flex flex-col md:min-h-112">
          <h2 className="display max-w-[16ch] text-5xl wrap-break-word sm:text-6xl lg:text-[5.5rem]">
            {title.name}
          </h2>
          <TitleFacts title={title} className="mt-5" />
          <p className="mt-4 min-h-18 max-w-[56ch] text-lg text-paper/85">
            {details.data?.overview}
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <ButtonLink to={`/titles/${title.id}`}>View details</ButtonLink>
            <SavedButton list="watchlist" title={title} />
          </div>
          <div className="mt-10 md:mt-auto md:pt-10">
            <p id="featured-label" className="mb-3 text-sm text-paper/75">
              Most popular right now
            </p>
            <ul aria-labelledby="featured-label" className="flex gap-2 sm:gap-3">
              {items.map((item) => {
                const isSelected = item.title.id === title.id
                return (
                  <li key={item.title.id} className="w-1/5 max-w-20">
                    <button
                      type="button"
                      aria-pressed={isSelected}
                      aria-label={`Show ${item.title.name}`}
                      onClick={() => setSelectedId(item.title.id)}
                      className={`block w-full rounded outline-offset-2 transition-opacity ${
                        isSelected ? 'outline-2 outline-paper' : 'opacity-60 hover:opacity-100'
                      }`}
                    >
                      <Poster title={item.title} priority />
                    </button>
                  </li>
                )
              })}
            </ul>
          </div>
        </div>
        <div className="hidden w-64 md:block lg:w-80">
          <Poster key={title.id} title={title} priority className="shadow-2xl shadow-black/40" />
        </div>
      </div>
    </section>
  )
}

export function FeaturedTitlesSkeleton() {
  return (
    <div role="status" className="bg-coal">
      <span className="sr-only">Loading popular titles</span>
      <div className="shell grid gap-x-16 py-8 md:grid-cols-[1fr_auto] md:py-14">
        <div className="md:min-h-112">
          <div className="skeleton h-14 w-4/5 max-w-lg lg:h-20" />
          <div className="skeleton mt-6 h-4 w-56" />
          <div className="skeleton mt-6 h-4 w-full max-w-md" />
          <div className="skeleton mt-3 h-4 w-2/3 max-w-sm" />
          <div className="skeleton mt-8 h-11 w-36" />
        </div>
        <div className="skeleton hidden aspect-2/3 w-64 md:block lg:w-80" />
      </div>
    </div>
  )
}
