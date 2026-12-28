import axios from 'axios'
import { toApiError } from './apiError'
import { tokenStorage } from './tokenStorage'

const DEFAULT_API_URL = 'http://localhost:8000'

export const apiClient = axios.create({
  baseURL: (import.meta.env.VITE_API_URL || DEFAULT_API_URL).replace(/\/+$/, ''),
  timeout: 15_000,
  // Repeats array parameters: ?genre=Drama&genre=Crime
  paramsSerializer: { indexes: null },
})

type SessionExpiredListener = () => void
const sessionExpiredListeners = new Set<SessionExpiredListener>()

/** Runs the listener when the API rejects the stored token. Returns an unsubscribe function. */
export function onSessionExpired(listener: SessionExpiredListener): () => void {
  sessionExpiredListeners.add(listener)
  return () => sessionExpiredListeners.delete(listener)
}

const isAuthRequest = (url: string | undefined) => url?.startsWith('/auth/') ?? false

apiClient.interceptors.request.use((config) => {
  const token = tokenStorage.get()
  if (token && !isAuthRequest(config.url)) {
    config.headers.set('Authorization', `Bearer ${token}`)
  }
  return config
})

apiClient.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    // Aborted requests are not failures; callers ignore them through their signal.
    if (axios.isCancel(error)) return Promise.reject(error)

    if (axios.isAxiosError(error) && error.response?.status === 401) {
      const sent = error.config?.headers.get('Authorization')
      const current = tokenStorage.get()
      // A late answer to an older token must not end a newer session.
      if (current && sent === `Bearer ${current}`) {
        tokenStorage.clear()
        sessionExpiredListeners.forEach((listener) => listener())
      }
    }
    return Promise.reject(toApiError(error))
  },
)
