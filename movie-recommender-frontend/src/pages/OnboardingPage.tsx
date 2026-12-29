import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { GenrePicker, GenrePickerSkeleton } from '../components/forms/GenrePicker'
import { Button } from '../components/ui/Button'
import { ErrorState, FormMessage } from '../components/ui/Messages'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../hooks/useAuth'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { toApiError } from '../services/apiError'
import { listGenres } from '../services/titleService'
import { updatePreferredGenres } from '../services/userService'
import { getReturnPath } from '../utils/returnPath'

const NONE: ReadonlySet<number> = new Set()

export function OnboardingPage() {
  useDocumentTitle('Choose your genres')
  const { user } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const genres = useAsync(listGenres)
  const [selected, setSelected] = useState(NONE)
  const [isBusy, setIsBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const finish = () => navigate(getReturnPath(location.state), { replace: true })

  const save = async () => {
    setIsBusy(true)
    setError(null)
    try {
      await updatePreferredGenres([...selected])
      finish()
    } catch (failure) {
      setError(toApiError(failure).message)
      setIsBusy(false)
    }
  }

  return (
    <div className="shell pt-10 sm:pt-16">
      <div className="max-w-3xl">
        <h1 className="display text-5xl sm:text-7xl">What do you like to watch?</h1>
        <p className="mt-5 max-w-prose text-lg text-mist">
          Welcome, {user?.username}. Choose a few genres and your first recommendations will start
          from them. You can change them in your profile at any time.
        </p>
        <div className="mt-10">
          {genres.data ? (
            <GenrePicker
              legend="Favorite genres"
              genres={genres.data}
              selected={selected}
              onChange={setSelected}
              disabled={isBusy}
            />
          ) : genres.error ? (
            <ErrorState
              title="Genres didn’t load"
              error={genres.error}
              onRetry={genres.reload}
            />
          ) : (
            <GenrePickerSkeleton />
          )}
        </div>
        {error && (
          <div className="mt-6">
            <FormMessage>Your genres weren’t saved. {error}</FormMessage>
          </div>
        )}
        <div className="mt-10 flex flex-wrap items-center gap-4">
          <Button onClick={save} isBusy={isBusy} disabled={selected.size === 0}>
            {selected.size === 0
              ? 'Save genres'
              : `Save ${selected.size} ${selected.size === 1 ? 'genre' : 'genres'}`}
          </Button>
          <Button variant="quiet" onClick={finish} disabled={isBusy}>
            Skip for now
          </Button>
        </div>
      </div>
    </div>
  )
}
