import type { PopularQuery, Recommendation, RecommendationList } from '../types/recommendation'
import { apiClient } from './apiClient'
import { hasStatus } from './apiError'

export async function getPopular(params: PopularQuery, signal?: AbortSignal) {
  const { data } = await apiClient.get<RecommendationList>('/recommendations/popular', {
    params,
    signal,
  })
  return data.items
}

export async function getSimilar(titleId: number, limit: number, signal?: AbortSignal) {
  const { data } = await apiClient.get<RecommendationList>(`/recommendations/similar/${titleId}`, {
    params: { limit },
    signal,
  })
  return data.items
}

export async function getPersonal(limit: number, signal?: AbortSignal) {
  const { data } = await apiClient.get<RecommendationList>('/recommendations', {
    params: { limit },
    signal,
  })
  return data.items
}

export interface PersonalResult {
  items: Recommendation[]
  /** True when the personal list was unavailable and popular titles took its place. */
  isFallback: boolean
}

/**
 * The API already fills personal lists with popular titles. This covers the
 * remaining cases: the personal endpoint fails, or it has nothing to return.
 */
export async function getPersonalOrPopular(
  limit: number,
  signal?: AbortSignal,
): Promise<PersonalResult> {
  try {
    const items = await getPersonal(limit, signal)
    if (items.length > 0) return { items, isFallback: false }
  } catch (error) {
    if (signal?.aborted || hasStatus(error, 401)) throw error
  }
  return { items: await getPopular({ limit }, signal), isFallback: true }
}
