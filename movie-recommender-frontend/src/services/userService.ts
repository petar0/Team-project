import type { Genre } from '../types/title'
import type { Preferences, ProfileUpdate, User } from '../types/user'
import { apiClient } from './apiClient'

export async function getProfile(signal?: AbortSignal): Promise<User> {
  const { data } = await apiClient.get<User>('/users/me', { signal })
  return data
}

export async function updateProfile(input: ProfileUpdate): Promise<User> {
  const { data } = await apiClient.put<User>('/users/me', input)
  return data
}

export async function getPreferredGenres(signal?: AbortSignal): Promise<Genre[]> {
  const { data } = await apiClient.get<Preferences>('/users/me/preferences', { signal })
  return data.genres
}

/** Replaces the whole list; an empty array removes every preference. */
export async function updatePreferredGenres(genreIds: number[]): Promise<Genre[]> {
  const { data } = await apiClient.put<Preferences>('/users/me/preferences', {
    genre_ids: genreIds,
  })
  return data.genres
}
