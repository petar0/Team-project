import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import type { SavedListName } from '../../types/library'
import type { TitleSummary } from '../../types/title'
import { formatYears } from '../../utils/format'
import { AverageScore } from './AverageScore'
import { Poster } from './Poster'
import { SavedButton } from './SavedButton'

interface TitleCardProps {
  title: TitleSummary
  /** Extra line below the title, for example why it was recommended. */
  note?: ReactNode
  /** The list its corner button controls. */
  list?: SavedListName
  headingLevel?: 'h2' | 'h3'
}

export function TitleCard({
  title,
  note,
  list = 'watchlist',
  headingLevel: Heading = 'h3',
}: TitleCardProps) {
  const years = formatYears(title)
  return (
    <article className="group relative">
      <div className="relative">
        <Poster
          title={title}
          className="outline-1 -outline-offset-1 outline-paper/10 transition-[outline-color] duration-200 group-hover:outline-2 group-hover:outline-lilac"
        />
      </div>
      <Heading className="mt-3 leading-snug font-semibold">
        {/* The link covers the whole card, so the poster is clickable too. */}
        <Link
          to={`/titles/${title.id}`}
          className="line-clamp-2 after:absolute after:inset-0 group-hover:text-lilac"
        >
          {title.name}
        </Link>
      </Heading>
      <p className="mt-1 flex flex-wrap items-center gap-x-2.5 text-sm text-mist">
        <span>{title.title_type === 'movie' ? 'Movie' : 'Series'}</span>
        {years && <span>{years}</span>}
        <AverageScore value={title.average_rating} className="text-paper" />
      </p>
      {note && <p className="mt-1 line-clamp-2 text-sm text-lilac">{note}</p>}
      <div className="absolute top-2 right-2 z-10">
        <SavedButton list={list} title={title} variant="icon" />
      </div>
    </article>
  )
}

export function TitleCardSkeleton() {
  return (
    <div aria-hidden="true">
      <div className="skeleton aspect-2/3" />
      <div className="skeleton mt-3 h-4 w-4/5" />
      <div className="skeleton mt-2 h-3 w-1/2" />
    </div>
  )
}

export function TitleGridSkeleton({ count = 10 }: { count?: number }) {
  return (
    <div role="status" className="title-grid">
      <span className="sr-only">Loading titles</span>
      {Array.from({ length: count }, (_, index) => (
        <TitleCardSkeleton key={index} />
      ))}
    </div>
  )
}
