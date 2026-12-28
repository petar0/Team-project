import { ChevronLeft, ChevronRight } from 'lucide-react'
import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import type { AsyncState } from '../../hooks/useAsync'
import type { Recommendation } from '../../types/recommendation'
import { ErrorState } from '../ui/Messages'
import { TitleCard, TitleCardSkeleton } from './TitleCard'

interface TitleRowProps {
  heading: string
  state: Pick<AsyncState<Recommendation[]>, 'data' | 'error' | 'isLoading' | 'reload'>
  /** Line under the heading. */
  intro?: ReactNode
  /** Link beside the heading. */
  action?: ReactNode
  showReasons?: boolean
  emptyText: string
}

const ITEM = 'w-[42vw] shrink-0 snap-start sm:w-44 lg:w-48'

export function TitleRow({
  heading,
  state,
  intro,
  action,
  showReasons = false,
  emptyText,
}: TitleRowProps) {
  const headingId = useId()
  const { data: items, error, reload } = state

  let content: ReactNode
  if (items && items.length > 0) {
    content = (
      <Scroller label={heading}>
        {items.map((item) => (
          <li key={item.title.id} className={ITEM}>
            <TitleCard title={item.title} note={showReasons ? item.reason : undefined} />
          </li>
        ))}
      </Scroller>
    )
  } else if (error) {
    content = <ErrorState title={`${heading} didn’t load`} error={error} onRetry={reload} />
  } else if (items) {
    content = <p className="text-mist">{emptyText}</p>
  } else {
    content = (
      <div role="status" className="flex gap-5 overflow-hidden">
        <span className="sr-only">Loading {heading}</span>
        {Array.from({ length: 7 }, (_, index) => (
          <div key={index} className={ITEM}>
            <TitleCardSkeleton />
          </div>
        ))}
      </div>
    )
  }

  return (
    <section aria-labelledby={headingId}>
      <div className="mb-5 flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
        <div>
          <h2 id={headingId} className="display text-3xl sm:text-4xl">
            {heading}
          </h2>
          {intro && <div className="mt-2 max-w-prose text-mist">{intro}</div>}
        </div>
        {action}
      </div>
      {content}
    </section>
  )
}

/** Horizontal list with touch scrolling, plus buttons for mouse users. */
function Scroller({ label, children }: { label: string; children: ReactNode }) {
  const ref = useRef<HTMLUListElement>(null)
  const [edges, setEdges] = useState({ start: true, end: true })

  useEffect(() => {
    const list = ref.current
    if (!list) return
    const update = () => {
      setEdges({
        start: list.scrollLeft <= 4,
        end: list.scrollLeft + list.clientWidth >= list.scrollWidth - 4,
      })
    }
    const observer = new ResizeObserver(update)
    observer.observe(list)
    list.addEventListener('scroll', update, { passive: true })
    return () => {
      observer.disconnect()
      list.removeEventListener('scroll', update)
    }
  }, [children])

  const scroll = (direction: 1 | -1) => {
    const list = ref.current
    list?.scrollBy({ left: direction * list.clientWidth * 0.85, behavior: 'smooth' })
  }

  const arrow = (direction: 1 | -1, isHidden: boolean) => {
    const Icon = direction === 1 ? ChevronRight : ChevronLeft
    return (
      <button
        type="button"
        aria-label={`${direction === 1 ? 'Next' : 'Previous'} titles in ${label}`}
        onClick={() => scroll(direction)}
        className={`absolute top-28 z-20 hidden size-11 place-items-center rounded-full border border-line bg-coal text-paper shadow-lg shadow-black/40 hover:bg-raised ${
          direction === 1 ? '-right-4' : '-left-4'
        } ${isHidden ? '' : 'md:grid'}`}
      >
        <Icon aria-hidden="true" className="size-5" />
      </button>
    )
  }

  return (
    <div className="relative">
      {arrow(-1, edges.start)}
      <ul
        ref={ref}
        className="no-scrollbar -mx-4 -my-1 flex snap-x scroll-px-4 gap-5 overflow-x-auto scroll-smooth px-4 py-1 sm:-mx-1 sm:scroll-px-1 sm:px-1"
      >
        {children}
      </ul>
      {arrow(1, edges.end)}
    </div>
  )
}
