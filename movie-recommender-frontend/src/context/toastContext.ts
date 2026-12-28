import { createContext } from 'react'

export interface ToastInput {
  message: string
  tone?: 'info' | 'error'
}

export interface ToastContextValue {
  showToast: (toast: ToastInput) => void
}

export const ToastContext = createContext<ToastContextValue | null>(null)
