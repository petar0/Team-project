import type { Page } from '../types/common'
import type { Genre, TitleDetail, TitleQuery, TitleSearchQuery, TitleSummary } from '../types/title'
import { apiClient } from './apiClient'

export async function listTitles(params: TitleQuery, signal?: AbortSignal) {
  const { data } = await apiClient.get<Page<TitleSummary>>('/titles', { params, signal })
  return data
}

export async function searchTitles(params: TitleSearchQuery, signal?: AbortSignal) {
  const { data } = await apiClient.get<Page<TitleSummary>>('/titles/search', { params, signal })
  return data
}

export async function getTitle(titleId: number, signal?: AbortSignal): Promise<TitleDetail> {
  const { data } = await apiClient.get<TitleDetail>(`/titles/${titleId}`, { signal })
  return data
}

export async function listGenres(signal?: AbortSignal): Promise<Genre[]> {
  const { data } = await apiClient.get<Genre[]>('/genres', { signal })
  return data
}
