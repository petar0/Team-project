import { X } from 'lucide-react'
import { Link, useLocation } from 'react-router-dom'
import { useAuth } from '../../hooks/useAuth'

/** Tells the user why they are suddenly a guest, or that sign-in cannot be checked. */
export function SessionNotice() {
  const { status, sessionExpired, dismissSessionExpired, retry } = useAuth()
  const { pathname, search } = useLocation()

  if (status === 'unavailable') {
    return (
      <Bar>
        <p>CineMatch can’t reach its server, so your account isn’t loaded.</p>
        <button type="button" onClick={retry} className={ACTION}>
          Try again
        </button>
      </Bar>
    )
  }

  // The sign-in page shows its own message.
  if (!sessionExpired || pathname === '/login') return null

  return (
    <Bar>
      <p>Your session has expired.</p>
      <Link to="/login" state={{ from: pathname + search }} className={ACTION}>
        Sign in again
      </Link>
      <button
        type="button"
        aria-label="Dismiss"
        onClick={dismissSessionExpired}
        className="ml-auto grid size-9 place-items-center rounded text-mist hover:text-paper"
      >
        <X aria-hidden="true" className="size-4" />
      </button>
    </Bar>
  )
}

const ACTION = 'rounded font-semibold text-lilac underline underline-offset-4 hover:text-paper'

function Bar({ children }: { children: React.ReactNode }) {
  return (
    <div role="status" className="border-b border-line bg-raised">
      <div className="shell flex min-h-12 items-center gap-4 py-2 text-sm">{children}</div>
    </div>
  )
}
