import { Button } from '../components/ui/Button'
import { EmptyState } from '../components/ui/Messages'

/** Last resort for a crash while rendering, or a page whose code did not download. */
export function RouteErrorPage() {
  return (
    <div className="shell pt-16">
      <EmptyState
        title="This page stopped working"
        action={<Button onClick={() => window.location.reload()}>Reload the page</Button>}
      >
        Something went wrong while showing it. Reloading usually fixes this.
      </EmptyState>
    </div>
  )
}
