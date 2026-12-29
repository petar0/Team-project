import { useCallback, useMemo, useState, type ReactNode } from 'react'
import { useLocation } from 'react-router-dom'
import { ButtonLink } from '../components/ui/Button'
import { Dialog } from '../components/ui/Dialog'
import { AuthPromptContext } from './authPromptContext'

export function AuthPromptProvider({ children }: { children: ReactNode }) {
  const [reason, setReason] = useState<string | null>(null)
  const location = useLocation()
  const from = location.pathname + location.search

  const promptSignIn = useCallback((text: string) => setReason(text), [])
  const close = useCallback(() => setReason(null), [])
  const value = useMemo(() => ({ promptSignIn }), [promptSignIn])

  return (
    <AuthPromptContext value={value}>
      {children}
      <Dialog open={reason !== null} onClose={close} title="Sign in to continue">
        <p className="text-mist">{reason} You’ll come straight back to this page.</p>
        <div className="mt-6 flex flex-wrap gap-3">
          <ButtonLink to="/login" state={{ from }} onClick={close}>
            Sign in
          </ButtonLink>
          <ButtonLink to="/register" state={{ from }} variant="secondary" onClick={close}>
            Create account
          </ButtonLink>
        </div>
      </Dialog>
    </AuthPromptContext>
  )
}
