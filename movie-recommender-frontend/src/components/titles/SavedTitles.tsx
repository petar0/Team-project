import { useCallback, type ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useAsync } from '../../hooks/useAsync'
import { useDocumentTitle } from '../../hooks/useDocumentTitle'
import { useLibrary } from '../../hooks/useLibrary'
import { listSaved } from '../../services/libraryService'
import type { SavedListName } from '../../types/library'
import { readPage } from '../../utils/discoverParams'
import { formatCount, formatDate } from '../../utils/format'
import { ButtonLink } from '../ui/Button'
import { EmptyState, ErrorState } from '../ui/Messages'
import { Pagination } from '../ui/Pagination'
import { TitleCard, TitleGridSkeleton } from './TitleCard'

const PAGE_SIZE = 20

interface SavedTitlesProps {
  list: SavedListName
  heading: string
  emptyTitle: string
  emptyText: string
}

/** Shared body of the watchlist and favorites pages, which differ only in words. */
export function SavedTitles({ list, heading, emptyTitle, emptyText }: SavedTitlesProps) {
  useDocumentTitle(heading)
  const [searchParams] = useSearchParams()
  const page = readPage(searchParams)
  const library = useLibrary()
  const revision = library.revisions[list]

  const load = useCallback(
    (signal: AbortSignal) => {
      void revision // A changed list has to be read again.
      return listSaved(list, { page, page_size: PAGE_SIZE }, signal)
    },
    [list, page, revision],
  )
  const saved = useAsync(load)
  const result = saved.data ?? (saved.isLoading ? saved.previousData : undefined)
  const hrefFor = (target: number) => (target === 1 ? `/${list}` : `/${list}?page=${target}`)

  let content: ReactNode
  if (saved.error) {
    content = (
      <ErrorState title={`${heading} didn’t load`} error={saved.error} onRetry={saved.reload} />
    )
  } else if (!result) {
    content = <TitleGridSkeleton />
  } else if (result.total === 0) {
    content = (
      <EmptyState
        title={emptyTitle}
        action={<ButtonLink to="/discover">Find something to watch</ButtonLink>}
      >
        {emptyText}
      </EmptyState>
    )
  } else if (result.items.length === 0) {
    content = (
      <EmptyState
        title="Nothing left on this page"
        action={
          <ButtonLink to={hrefFor(result.pages)} variant="secondary">
            Go to the last page
          </ButtonLink>
        }
      >
        Your other titles are on the earlier pages.
      </EmptyState>
    )
  } else {
    // A removed title disappears at once, before the list has been read again.
    const items =
      library.status === 'ready'
        ? result.items.filter((item) => library.isSaved(list, item.title.id))
        : result.items
    content = (
      <>
        <ul aria-busy={saved.isLoading} className="title-grid">
          {items.map(({ title, added_at }) => (
            <li key={title.id}>
              <TitleCard
                title={title}
                list={list}
                headingLevel="h2"
                note={<span className="text-mist">Added {formatDate(added_at)}</span>}
              />
            </li>
          ))}
        </ul>
        <Pagination
          page={result.page}
          pages={result.pages}
          hrefFor={hrefFor}
          label={`Pages of ${heading.toLowerCase()}`}
        />
      </>
    )
  }

  return (
    <div className="shell pt-8 sm:pt-12">
      <div className="mb-8 flex flex-wrap items-baseline gap-x-5">
        <h1 className="display text-5xl sm:text-6xl">{heading}</h1>
        {result && result.total > 0 && (
          <p className="text-mist">
            {formatCount(result.total)} {result.total === 1 ? 'title' : 'titles'}
          </p>
        )}
      </div>
      {content}
    </div>
  )
}
