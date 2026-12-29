import { SlidersHorizontal } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ActiveFilters } from '../components/titles/ActiveFilters'
import { DiscoverSearch } from '../components/titles/DiscoverSearch'
import { FilterPanel } from '../components/titles/FilterPanel'
import { SortControl } from '../components/titles/SortControl'
import { TitleCard, TitleGridSkeleton } from '../components/titles/TitleCard'
import { Button, ButtonLink } from '../components/ui/Button'
import { Dialog } from '../components/ui/Dialog'
import { EmptyState, ErrorState } from '../components/ui/Messages'
import { Pagination } from '../components/ui/Pagination'
import { useAsync } from '../hooks/useAsync'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { listGenres, listTitles, searchTitles } from '../services/titleService'
import {
  countFilters,
  NO_FILTERS,
  parseFilters,
  toSearchParams,
  toTitleQuery,
  type DiscoverFilters,
} from '../utils/discoverParams'
import { formatCount } from '../utils/format'

const PAGE_SIZE = 20

export function DiscoverPage() {
  useDocumentTitle('Discover')
  const [searchParams, setSearchParams] = useSearchParams()
  const [isPanelOpen, setIsPanelOpen] = useState(false)
  const filters = useMemo(() => parseFilters(searchParams), [searchParams])
  const genres = useAsync(listGenres)

  const loadTitles = useCallback(
    (signal: AbortSignal) => {
      const query = toTitleQuery(filters, PAGE_SIZE)
      return filters.q
        ? searchTitles({ ...query, q: filters.q }, signal)
        : listTitles(query, signal)
    },
    [filters],
  )
  const titles = useAsync(loadTitles)

  // The URL changes a moment after an update. Two quick changes, such as leaving a
  // year field by clicking a genre, must build on each other instead of on the URL.
  const latest = useRef(filters)
  useEffect(() => {
    latest.current = filters
  }, [filters])

  const update = (change: Partial<DiscoverFilters>) => {
    // Any change of the result starts again on its first page.
    const next = { ...latest.current, page: 1, ...change }
    // "Order" without "sort" has no meaning for a search ranked by best match.
    if (next.q && next.sort === null) next.order = null
    latest.current = next
    setSearchParams(toSearchParams(next), {
      flushSync: true,
      preventScrollReset: true,
      // Typing should not leave one history entry per pause.
      replace: change.q !== undefined,
    })
  }

  const clearFilters = () => update({ ...NO_FILTERS, q: filters.q, sort: filters.sort })
  const hrefFor = (page: number) => `/discover?${toSearchParams({ ...filters, page })}`

  // While the next result loads, the last one stays visible but dimmed.
  const result = titles.data ?? (titles.isLoading ? titles.previousData : undefined)
  const activeCount = countFilters(filters)

  const panel = <FilterPanel filters={filters} genres={genres} onChange={update} />

  let content: ReactNode
  if (titles.error) {
    content = (
      <ErrorState title="Titles didn’t load" error={titles.error} onRetry={titles.reload} />
    )
  } else if (!result) {
    content = <TitleGridSkeleton count={PAGE_SIZE} />
  } else if (result.total === 0) {
    content = (
      <EmptyState
        title="No titles match"
        action={
          activeCount > 0 ? (
            <Button variant="secondary" onClick={clearFilters}>
              Clear filters
            </Button>
          ) : (
            filters.q && (
              <ButtonLink to="/discover" variant="secondary">
                Show all titles
              </ButtonLink>
            )
          )
        }
      >
        {filters.q
          ? `Nothing in the catalogue matches “${filters.q}”${activeCount > 0 ? ' with these filters' : ''}. Check the spelling or try a shorter part of the name.`
          : 'Try fewer genres, a wider range of years or a lower rating.'}
      </EmptyState>
    )
  } else if (result.items.length === 0) {
    content = (
      <EmptyState
        title="This page is past the end"
        action={
          <ButtonLink to={hrefFor(result.pages)} variant="secondary">
            Go to the last page
          </ButtonLink>
        }
      >
        These results have {result.pages} {result.pages === 1 ? 'page' : 'pages'}.
      </EmptyState>
    )
  } else {
    content = (
      <>
        <ul
          aria-busy={titles.isLoading}
          className={`title-grid transition-opacity ${titles.isLoading ? 'opacity-50' : ''}`}
        >
          {result.items.map((title) => (
            <li key={title.id}>
              <TitleCard title={title} headingLevel="h2" />
            </li>
          ))}
        </ul>
        <Pagination
          page={result.page}
          pages={result.pages}
          hrefFor={hrefFor}
          label="Pages of results"
        />
      </>
    )
  }

  return (
    <div className="shell pt-8 sm:pt-12">
      <h1 className="display text-5xl sm:text-6xl">Discover</h1>
      <div className="mt-6">
        <DiscoverSearch value={filters.q} onChange={(q) => update({ q })} />
      </div>

      <div className="mt-8 grid gap-x-12 lg:grid-cols-[15.5rem_minmax(0,1fr)]">
        <aside aria-label="Filters" className="hidden lg:block">
          {panel}
        </aside>
        <section aria-label="Results">
          <div className="mb-6 flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
            <p role="status" className="text-mist">
              {result && !titles.error
                ? `${formatCount(result.total)} ${result.total === 1 ? 'title' : 'titles'}`
                : ''}
            </p>
            <div className="flex items-center gap-2">
              <Button
                variant="secondary"
                className="px-4 lg:hidden"
                onClick={() => setIsPanelOpen(true)}
              >
                <SlidersHorizontal aria-hidden="true" className="size-4" />
                {activeCount > 0 ? `Filters (${activeCount})` : 'Filters'}
              </Button>
              <SortControl filters={filters} onChange={update} />
            </div>
          </div>
          <ActiveFilters filters={filters} onChange={update} onClear={clearFilters} />
          {content}
        </section>
      </div>

      <Dialog
        open={isPanelOpen}
        onClose={() => setIsPanelOpen(false)}
        title="Filters"
        variant="sheet"
      >
        {panel}
        <Button className="mt-8 w-full" onClick={() => setIsPanelOpen(false)}>
          {result && !titles.isLoading
            ? `Show ${formatCount(result.total)} ${result.total === 1 ? 'title' : 'titles'}`
            : 'Show titles'}
        </Button>
      </Dialog>
    </div>
  )
}
