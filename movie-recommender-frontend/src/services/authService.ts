import type { Token, User, UserCreate } from '../types/user'
import { apiClient } from './apiClient'

/** The API expects form data here, with the email in the `username` field. */
export async function login(email: string, password: string): Promise<Token> {
  const form = new URLSearchParams({ username: email, password })
  const { data } = await apiClient.post<Token>('/auth/login', form)
  return data
}

/** Creates the account only. The API returns no token, so a login has to follow. */
export async function register(input: UserCreate): Promise<User> {
  const { data } = await apiClient.post<User>('/auth/register', input)
  return data
}
