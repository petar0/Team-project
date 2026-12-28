import { createContext } from 'react'
import type { User, UserCreate } from '../types/user'

/**
 * loading       a stored token is being checked
 * guest         nobody is signed in
 * authenticated `user` is set
 * unavailable   a token exists, but the API could not be reached to check it
 */
export type AuthStatus = 'loading' | 'guest' | 'authenticated' | 'unavailable'

export interface AuthContextValue {
  status: AuthStatus
  user: User | null
  /** True after the API rejected the token, until the next sign-in or dismissal. */
  sessionExpired: boolean
  login: (email: string, password: string) => Promise<void>
  register: (input: UserCreate) => Promise<void>
  logout: () => void
  setUser: (user: User) => void
  retry: () => void
  dismissSessionExpired: () => void
}

export const AuthContext = createContext<AuthContextValue | null>(null)
