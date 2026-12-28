import { useState } from 'react'
import type { TitleSummary } from '../../types/title'
import { PosterArt } from './PosterArt'

interface PosterProps {
  title: TitleSummary
  className?: string
  /** Load at once instead of when scrolled into view; for posters at the top of a page. */
  priority?: boolean
}

/** The real poster, or drawn art when there is none or it fails to load. */
export function Poster({ title, className = '', priority = false }: PosterProps) {
  const [failedUrl, setFailedUrl] = useState<string | null>(null)
  const url = title.poster_url

  return (
    <div className={`relative aspect-2/3 overflow-hidden rounded bg-raised ${className}`}>
      {url && url !== failedUrl ? (
        <img
          src={url}
          alt=""
          loading={priority ? 'eager' : 'lazy'}
          decoding="async"
          onError={() => setFailedUrl(url)}
          className="size-full object-cover"
        />
      ) : (
        <PosterArt title={title} />
      )}
    </div>
  )
}
