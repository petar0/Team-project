import { ChevronLeft, ChevronRight } from 'lucide-react'
import { Link } from 'react-router-dom'

interface PaginationProps {
  page: number
  pages: number
  /** Address of a page; real links can be opened in a new tab. */
  hrefFor: (page: number) => string
  label: string
}

/** First, last and the neighbours of the current page; null marks a gap. */
function visiblePages(page: number, pages: number): (number | null)[] {
  const wanted = [1, page - 1, page, page + 1, pages].filter((n) => n >= 1 && n <= pages)
  const unique = [...new Set(wanted)].sort((a, b) => a - b)
  return unique.flatMap((n, index) => {
    const gap = index > 0 ? n - unique[index - 1] : 1
    if (gap === 2) return [n - 1, n]
    return gap > 2 ? [null, n] : [n]
  })
}

const CELL = 'grid h-11 min-w-11 place-items-center rounded-md px-2 tabular-nums'

export function Pagination({ page, pages, hrefFor, label }: PaginationProps) {
  if (pages <= 1) return null

  const step = (target: number, text: string, Icon: typeof ChevronLeft) =>
    target >= 1 && target <= pages ? (
      <Link to={hrefFor(target)} aria-label={text} className={`${CELL} hover:bg-raised`}>
        <Icon aria-hidden="true" className="size-5" />
      </Link>
    ) : (
      <span aria-hidden="true" className={`${CELL} text-line`}>
        <Icon className="size-5" />
      </span>
    )

  return (
    <nav aria-label={label} className="mt-12 flex justify-center">
      <ul className="flex items-center gap-1">
        <li>{step(page - 1, 'Previous page', ChevronLeft)}</li>
        {visiblePages(page, pages).map((n, index) => (
          <li key={n ?? `gap-${index}`} className={n === page ? undefined : 'max-sm:hidden'}>
            {n === null ? (
              <span className={`${CELL} text-mist`}>…</span>
            ) : (
              <Link
                to={hrefFor(n)}
                aria-label={`Page ${n}`}
                aria-current={n === page ? 'page' : undefined}
                className={`${CELL} ${
                  n === page ? 'bg-violet font-semibold text-white max-sm:hidden' : 'hover:bg-raised'
                }`}
              >
                {n}
              </Link>
            )}
            {n === page && (
              <span className="px-3 text-sm text-mist sm:hidden">
                Page {page} of {pages}
              </span>
            )}
          </li>
        ))}
        <li>{step(page + 1, 'Next page', ChevronRight)}</li>
      </ul>
    </nav>
  )
}
