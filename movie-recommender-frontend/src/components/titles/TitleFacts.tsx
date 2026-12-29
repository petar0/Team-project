import type { TitleSummary } from '../../types/title'
import { formatRuntime, formatType, formatVotes, formatYears } from '../../utils/format'
import { AverageScore } from './AverageScore'

/** The line of facts under a large title. */
export function TitleFacts({ title, className = '' }: { title: TitleSummary; className?: string }) {
  const years = formatYears(title)
  const { runtime_minutes: runtime, title_type: type } = title
  return (
    <ul className={`flex flex-wrap items-baseline gap-x-5 gap-y-1 text-paper/85 ${className}`}>
      {title.average_rating !== null && (
        <li className="flex items-baseline gap-2">
          <AverageScore value={title.average_rating} className="text-xl font-bold text-paper" />
          <span className="text-sm">{formatVotes(title.vote_count)}</span>
        </li>
      )}
      <li>{formatType(type)}</li>
      {years && <li>{years}</li>}
      {runtime !== null && (
        <li>{type === 'series' ? `${formatRuntime(runtime)} episodes` : formatRuntime(runtime)}</li>
      )}
    </ul>
  )
}
