export const TOKEN_KEY = 'cinematch.access_token'

// Used when the browser blocks localStorage; the session then lasts until reload.
let memoryToken: string | null = null

export const tokenStorage = {
  get(): string | null {
    try {
      return localStorage.getItem(TOKEN_KEY)
    } catch {
      return memoryToken
    }
  },
  set(token: string): void {
    memoryToken = token
    try {
      localStorage.setItem(TOKEN_KEY, token)
    } catch {
      // The in-memory copy is enough for this visit.
    }
  },
  clear(): void {
    memoryToken = null
    try {
      localStorage.removeItem(TOKEN_KEY)
    } catch {
      // Nothing was stored.
    }
  },
}
