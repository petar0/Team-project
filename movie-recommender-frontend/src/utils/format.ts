import type { TitleSummary, TitleType } from '../types/title'

const compactNumber = new Intl.NumberFormat('en', {
  notation: 'compact',
  maximumFractionDigits: 1,
})
const fullNumber = new Intl.NumberFormat('en')
const shortDate = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
})

export const formatCount = (value: number) => fullNumber.format(value)
export const formatDate = (iso: string) => shortDate.format(new Date(iso))
export const formatScore = (score: number) => score.toFixed(1)
export const formatType = (type: TitleType) => (type === 'movie' ? 'Movie' : 'TV series')

export function formatVotes(votes: number): string {
  return `${compactNumber.format(votes)} ${votes === 1 ? 'vote' : 'votes'}`
}

/** 1999 for a movie, 2008–2013 for a finished series, 2016– when no end is known. */
export function formatYears(
  title: Pick<TitleSummary, 'title_type' | 'start_year' | 'end_year'>,
): string | null {
  const { start_year: start, end_year: end } = title
  if (start === null) return null
  if (title.title_type === 'movie' || end === start) return String(start)
  return `${start}–${end ?? ''}`
}

export function formatRuntime(minutes: number): string {
  const hours = Math.floor(minutes / 60)
  const rest = minutes % 60
  if (hours === 0) return `${rest}m`
  return rest === 0 ? `${hours}h` : `${hours}h ${rest}m`
}
