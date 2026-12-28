// Mirrors movie-recommender-backend/app/schemas/recommendation.py
import type { TitleSummary, TitleType } from './title'

export interface Recommendation {
  title: TitleSummary
  /** Comparable only between items of the same algorithm. */
  score: number
  reason: string
  algorithm: string
}

export interface RecommendationList {
  items: Recommendation[]
}

/** Query parameters of GET /recommendations/popular. */
export interface PopularQuery {
  limit?: number
  title_type?: TitleType
  genre?: string[]
}
