import { X } from 'lucide-react'
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { ToastContext, type ToastInput } from './toastContext'

const VISIBLE_MS = 6000

/** Shows one message at a time, so quick actions never stack up. */
export function ToastProvider({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<(ToastInput & { id: number }) | null>(null)

  const showToast = useCallback((input: ToastInput) => {
    setToast((current) => ({ ...input, id: (current?.id ?? 0) + 1 }))
  }, [])

  useEffect(() => {
    if (!toast) return
    const timer = window.setTimeout(() => setToast(null), VISIBLE_MS)
    return () => window.clearTimeout(timer)
  }, [toast])

  const value = useMemo(() => ({ showToast }), [showToast])

  return (
    <ToastContext value={value}>
      {children}
      <div
        role="status"
        aria-live="polite"
        className="pointer-events-none fixed inset-x-4 bottom-4 z-50 flex justify-center sm:justify-end"
      >
        {toast && (
          <div
            key={toast.id}
            className={`toast-in pointer-events-auto flex max-w-md items-center gap-4 rounded-md border bg-raised py-2 pr-2 pl-4 text-sm shadow-xl shadow-black/40 ${
              toast.tone === 'error' ? 'border-rose/60' : 'border-line'
            }`}
          >
            <p className="py-1.5">{toast.message}</p>
            <button
              type="button"
              aria-label="Dismiss message"
              className="rounded p-1.5 text-mist hover:text-paper"
              onClick={() => setToast(null)}
            >
              <X aria-hidden="true" className="size-4" />
            </button>
          </div>
        )}
      </div>
    </ToastContext>
  )
}
