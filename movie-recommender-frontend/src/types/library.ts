// Mirrors movie-recommender-backend/app/schemas/user_lists.py
import type { TitleSummary } from './title'

export interface Rating {
  score: number
  created_at: string
  updated_at: string
  title: TitleSummary
}

export interface SavedTitle {
  added_at: string
  title: TitleSummary
}

/** The two lists share one shape and one set of endpoints. */
export type SavedListName = 'watchlist' | 'favorites'
