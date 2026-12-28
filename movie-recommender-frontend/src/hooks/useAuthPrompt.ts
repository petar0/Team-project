import { useContext } from 'react'
import { AuthPromptContext } from '../context/authPromptContext'

export function useAuthPrompt() {
  const value = useContext(AuthPromptContext)
  if (!value) throw new Error('useAuthPrompt must be used inside AuthPromptProvider')
  return value
}
