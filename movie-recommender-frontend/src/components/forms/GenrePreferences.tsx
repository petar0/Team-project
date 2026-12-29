import { useState } from 'react'
import { useAsync } from '../../hooks/useAsync'
import { useToast } from '../../hooks/useToast'
import { hasStatus, toApiError } from '../../services/apiError'
import { listGenres } from '../../services/titleService'
import { getPreferredGenres, updatePreferredGenres } from '../../services/userService'
import type { Genre } from '../../types/title'
import { Button } from '../ui/Button'
import { ErrorState, FormMessage } from '../ui/Messages'
import { GenrePicker, GenrePickerSkeleton } from './GenrePicker'

const load = async (signal: AbortSignal) => {
  const [genres, preferred] = await Promise.all([listGenres(signal), getPreferredGenres(signal)])
  return { genres, preferred }
}

export function GenrePreferences() {
  const { data, error, reload } = useAsync(load)

  if (data) return <PreferencesEditor genres={data.genres} preferred={data.preferred} />
  if (error) return <ErrorState title="Your genres didn’t load" error={error} onRetry={reload} />
  return <GenrePickerSkeleton />
}

const toIds = (genres: Genre[]): ReadonlySet<number> => new Set(genres.map((genre) => genre.id))

function PreferencesEditor({ genres, preferred }: { genres: Genre[]; preferred: Genre[] }) {
  const { showToast } = useToast()
  const [saved, setSaved] = useState(() => toIds(preferred))
  const [selected, setSelected] = useState(saved)
  const [isBusy, setIsBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const isChanged = saved.size !== selected.size || [...selected].some((id) => !saved.has(id))

  const save = async () => {
    setIsBusy(true)
    setError(null)
    try {
      const stored = toIds(await updatePreferredGenres([...selected]))
      setSaved(stored)
      setSelected(stored)
      showToast({ message: 'Saved your genres' })
    } catch (failure) {
      if (!hasStatus(failure, 401)) setError(toApiError(failure).message)
    } finally {
      setIsBusy(false)
    }
  }

  return (
    <div className="space-y-5">
      <GenrePicker
        legend="Favorite genres"
        genres={genres}
        selected={selected}
        onChange={setSelected}
        disabled={isBusy}
      />
      {error && <FormMessage>Your genres weren’t saved. {error}</FormMessage>}
      <Button onClick={save} isBusy={isBusy} disabled={!isChanged}>
        Save genres
      </Button>
    </div>
  )
}
