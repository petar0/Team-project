import type { SortBy, SortOrder, TitleQuery, TitleType } from '../types/title'

export const MIN_YEAR = 1870
export const MAX_YEAR = 2100
export const MAX_GENRES = 20
const MAX_QUERY_LENGTH = 200
const MAX_PAGE = 100_000

const SORT_FIELDS: readonly SortBy[] = ['popularity', 'rating', 'votes', 'year', 'name']

/** State of the Discover page. It lives in the URL, so results can be shared. */
export interface DiscoverFilters {
  q: string
  type: TitleType | null
  genres: string[]
  yearFrom: number | null
  yearTo: number | null
  minRating: number | null
  maxRating: number | null
  /** null: the API default, popularity or the best name match when searching. */
  sort: SortBy | null
  /** null: the API default, ascending for names and descending for the rest. */
  order: SortOrder | null
  page: number
}

export const NO_FILTERS: DiscoverFilters = {
  q: '',
  type: null,
  genres: [],
  yearFrom: null,
  yearTo: null,
  minRating: null,
  maxRating: null,
  sort: null,
  order: null,
  page: 1,
}

function readInteger(value: string | null, min: number, max: number): number | null {
  if (value === null || !/^\d+$/.test(value)) return null
  const number = Number(value)
  return number >= min && number <= max ? number : null
}

export const readPage = (params: URLSearchParams) =>
  readInteger(params.get('page'), 1, MAX_PAGE) ?? 1

/** Reads the URL and ignores everything the API would reject. */
export function parseFilters(params: URLSearchParams): DiscoverFilters {
  const type = params.get('type')
  const sort = params.get('sort')
  const order = params.get('order')
  return {
    q: (params.get('q') ?? '').trim().slice(0, MAX_QUERY_LENGTH),
    type: type === 'movie' || type === 'series' ? type : null,
    genres: [...new Set(params.getAll('genre').filter(Boolean))].slice(0, MAX_GENRES),
    yearFrom: readInteger(params.get('year_from'), MIN_YEAR, MAX_YEAR),
    yearTo: readInteger(params.get('year_to'), MIN_YEAR, MAX_YEAR),
    minRating: readInteger(params.get('min_rating'), 1, 10),
    maxRating: readInteger(params.get('max_rating'), 1, 10),
    sort: SORT_FIELDS.find((field) => field === sort) ?? null,
    order: order === 'asc' || order === 'desc' ? order : null,
    page: readPage(params),
  }
}

export function toSearchParams(filters: DiscoverFilters): URLSearchParams {
  const params = new URLSearchParams()
  const set = (key: string, value: string | number | null) => {
    if (value !== null && value !== '') params.set(key, String(value))
  }
  set('q', filters.q)
  set('type', filters.type)
  filters.genres.forEach((genre) => params.append('genre', genre))
  set('year_from', filters.yearFrom)
  set('year_to', filters.yearTo)
  set('min_rating', filters.minRating)
  set('max_rating', filters.maxRating)
  set('sort', filters.sort)
  set('order', filters.order)
  if (filters.page > 1) set('page', filters.page)
  return params
}

export function toTitleQuery(filters: DiscoverFilters, pageSize: number): TitleQuery {
  return {
    page: filters.page,
    page_size: pageSize,
    title_type: filters.type ?? undefined,
    genre: filters.genres,
    year_from: filters.yearFrom ?? undefined,
    year_to: filters.yearTo ?? undefined,
    min_rating: filters.minRating ?? undefined,
    max_rating: filters.maxRating ?? undefined,
    sort_by: filters.sort ?? undefined,
    order: filters.order ?? undefined,
  }
}

/** Counts the filters in the panel; the search text and the sorting are not among them. */
export function countFilters(filters: DiscoverFilters): number {
  const single = [
    filters.type,
    filters.yearFrom,
    filters.yearTo,
    filters.minRating,
    filters.maxRating,
  ]
  return filters.genres.length + single.filter((value) => value !== null).length
}
