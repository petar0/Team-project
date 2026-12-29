import { createContext } from 'react'

export interface AuthPromptContextValue {
  /** Explains to a guest why the action needs an account. */
  promptSignIn: (reason: string) => void
}

export const AuthPromptContext = createContext<AuthPromptContextValue | null>(null)
