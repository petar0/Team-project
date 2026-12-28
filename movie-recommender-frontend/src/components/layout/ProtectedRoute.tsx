import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../../hooks/useAuth'
import { Button } from '../ui/Button'
import { EmptyState } from '../ui/Messages'
import { PageLoader } from '../ui/Spinner'

/** Lets members through and sends guests to sign in, then back to the same page. */
export function ProtectedRoute() {
  const { status, retry } = useAuth()
  const { pathname, search } = useLocation()

  switch (status) {
    case 'loading':
      return <PageLoader label="Checking your account" />
    case 'unavailable':
      return (
        <div className="shell pt-10">
          <EmptyState
            title="Your account didn’t load"
            action={<Button onClick={retry}>Try again</Button>}
          >
            CineMatch can’t reach its server. You are still signed in; check your connection, then
            try again.
          </EmptyState>
        </div>
      )
    case 'guest':
      return <Navigate to="/login" replace state={{ from: pathname + search }} />
    case 'authenticated':
      return <Outlet />
  }
}
