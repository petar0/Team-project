// Mirrors movie-recommender-backend/app/schemas/title.py
export type TitleType = 'movie' | 'series'
export type PersonRole = 'actor' | 'director' | 'writer'
export type SortBy = 'popularity' | 'rating' | 'votes' | 'year' | 'name'
export type SortOrder = 'asc' | 'desc'

export interface Genre {
  id: number
  name: string
}

export interface TitleSummary {
  id: number
  imdb_id: string
  title_type: TitleType
  name: string
  start_year: number | null
  end_year: number | null
  runtime_minutes: number | null
  poster_url: string | null
  average_rating: number | null
  vote_count: number
  popularity_score: number
  genres: Genre[]
}

export interface Person {
  id: number
  name: string
  birth_year: number | null
}

export interface Credit {
  person: Person
  role: PersonRole
  character_name: string | null
  billing_order: number | null
}

export interface TitleDetail extends TitleSummary {
  original_name: string | null
  overview: string | null
  external_rating: number | null
  external_votes: number
  movielens_id: number | null
  tmdb_id: number | null
  credits: Credit[]
}

/** Query parameters of GET /titles. */
export interface TitleQuery {
  page?: number
  page_size?: number
  title_type?: TitleType
  /** Sent as repeated parameters; the API matches titles with any of them. */
  genre?: string[]
  year_from?: number
  year_to?: number
  min_rating?: number
  max_rating?: number
  sort_by?: SortBy
  order?: SortOrder
}

/** Query parameters of GET /titles/search. */
export interface TitleSearchQuery extends TitleQuery {
  q: string
}
