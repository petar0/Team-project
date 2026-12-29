import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { onSessionExpired } from '../services/apiClient'
import * as authService from '../services/authService'
import { TOKEN_KEY, tokenStorage } from '../services/tokenStorage'
import { getProfile } from '../services/userService'
import type { User, UserCreate } from '../types/user'
import { AuthContext, type AuthStatus } from './authContext'

interface Session {
  status: AuthStatus
  user: User | null
  sessionExpired: boolean
}

const GUEST: Session = { status: 'guest', user: null, sessionExpired: false }
const LOADING: Session = { status: 'loading', user: null, sessionExpired: false }

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session>(() => (tokenStorage.get() ? LOADING : GUEST))
  const { status } = session

  // Turn a stored token into a user.
  useEffect(() => {
    if (status !== 'loading') return
    const controller = new AbortController()
    getProfile(controller.signal).then(
      (user) => {
        if (!controller.signal.aborted) {
          setSession({ status: 'authenticated', user, sessionExpired: false })
        }
      },
      () => {
        if (controller.signal.aborted) return
        // A rejected token was already handled by the listener below.
        setSession((current) =>
          current.status === 'loading' ? { ...current, status: 'unavailable' } : current,
        )
      },
    )
    return () => controller.abort()
  }, [status])

  useEffect(() => onSessionExpired(() => setSession({ ...GUEST, sessionExpired: true })), [])

  // Follow sign-in and sign-out in other tabs. A null key means storage was cleared.
  useEffect(() => {
    const onStorage = (event: StorageEvent) => {
      if (event.key !== TOKEN_KEY && event.key !== null) return
      setSession(tokenStorage.get() ? LOADING : GUEST)
    }
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [])

  const login = useCallback(async (email: string, password: string) => {
    const { access_token } = await authService.login(email, password)
    tokenStorage.set(access_token)
    try {
      const user = await getProfile()
      setSession({ status: 'authenticated', user, sessionExpired: false })
    } catch (error) {
      tokenStorage.clear()
      throw error
    }
  }, [])

  const register = useCallback(async (input: UserCreate) => {
    await authService.register(input)
  }, [])

  const logout = useCallback(() => {
    // The API has no logout endpoint; dropping the token ends the session here.
    tokenStorage.clear()
    setSession(GUEST)
  }, [])

  const setUser = useCallback((user: User) => {
    setSession((current) => (current.status === 'authenticated' ? { ...current, user } : current))
  }, [])

  const retry = useCallback(() => setSession(tokenStorage.get() ? LOADING : GUEST), [])

  const dismissSessionExpired = useCallback(() => {
    setSession((current) => ({ ...current, sessionExpired: false }))
  }, [])

  const value = useMemo(
    () => ({ ...session, login, register, logout, setUser, retry, dismissSessionExpired }),
    [session, login, register, logout, setUser, retry, dismissSessionExpired],
  )

  return <AuthContext value={value}>{children}</AuthContext>
}
