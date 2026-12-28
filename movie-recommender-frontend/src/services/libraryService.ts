import type { Page, PageQuery } from '../types/common'
import type { Rating, SavedListName, SavedTitle } from '../types/library'
import { apiClient } from './apiClient'
import { hasStatus } from './apiError'

const MAX_PAGE_SIZE = 100

/* Watchlist and favorites */

export async function listSaved(list: SavedListName, params: PageQuery, signal?: AbortSignal) {
  const { data } = await apiClient.get<Page<SavedTitle>>(`/${list}`, { params, signal })
  return data
}

export async function addSaved(list: SavedListName, titleId: number): Promise<void> {
  try {
    await apiClient.post<SavedTitle>(`/${list}`, { title_id: titleId })
  } catch (error) {
    // Already saved, for example from another tab: the goal is reached.
    if (!hasStatus(error, 409)) throw error
  }
}

export async function removeSaved(list: SavedListName, titleId: number): Promise<void> {
  try {
    await apiClient.delete(`/${list}/${titleId}`)
  } catch (error) {
    if (!hasStatus(error, 404)) throw error
  }
}

/* Ratings */

export async function listRatings(params: PageQuery, signal?: AbortSignal) {
  const { data } = await apiClient.get<Page<Rating>>('/ratings', { params, signal })
  return data
}

async function createRating(titleId: number, score: number): Promise<Rating> {
  const { data } = await apiClient.post<Rating>('/ratings', { title_id: titleId, score })
  return data
}

async function updateRating(titleId: number, score: number): Promise<Rating> {
  const { data } = await apiClient.put<Rating>(`/ratings/${titleId}`, { score })
  return data
}

/**
 * The API separates creating (POST) from changing (PUT). `alreadyRated` picks the
 * likely one; the other is tried when another tab has changed the rating meanwhile.
 */
export async function saveRating(
  titleId: number,
  score: number,
  alreadyRated: boolean,
): Promise<Rating> {
  try {
    return await (alreadyRated ? updateRating : createRating)(titleId, score)
  } catch (error) {
    if (alreadyRated && hasStatus(error, 404)) return createRating(titleId, score)
    if (!alreadyRated && hasStatus(error, 409)) return updateRating(titleId, score)
    throw error
  }
}

export async function deleteRating(titleId: number): Promise<void> {
  try {
    await apiClient.delete(`/ratings/${titleId}`)
  } catch (error) {
    if (!hasStatus(error, 404)) throw error
  }
}

/* Snapshot of everything the user saved */

async function loadAll<T>(loadPage: (params: PageQuery) => Promise<Page<T>>): Promise<T[]> {
  const first = await loadPage({ page: 1, page_size: MAX_PAGE_SIZE })
  const rest = await Promise.all(
    Array.from({ length: Math.max(first.pages - 1, 0) }, (_, index) =>
      loadPage({ page: index + 2, page_size: MAX_PAGE_SIZE }),
    ),
  )
  return [first, ...rest].flatMap((page) => page.items)
}

export interface LibrarySnapshot {
  watchlist: ReadonlySet<number>
  favorites: ReadonlySet<number>
  ratings: ReadonlyMap<number, number>
}

/**
 * Title responses do not say whether the user saved or rated them, so the
 * lists are read once per session and kept as ids.
 */
export async function loadLibrary(signal?: AbortSignal): Promise<LibrarySnapshot> {
  const [watchlist, favorites, ratings] = await Promise.all([
    loadAll((params) => listSaved('watchlist', params, signal)),
    loadAll((params) => listSaved('favorites', params, signal)),
    loadAll((params) => listRatings(params, signal)),
  ])
  return {
    watchlist: new Set(watchlist.map((item) => item.title.id)),
    favorites: new Set(favorites.map((item) => item.title.id)),
    ratings: new Map(ratings.map((item) => [item.title.id, item.score])),
  }
}
