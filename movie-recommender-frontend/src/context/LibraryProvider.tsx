import { useCallback, useMemo, useState, type ReactNode } from 'react'
import { useAsync } from '../hooks/useAsync'
import { useAuth } from '../hooks/useAuth'
import { useToast } from '../hooks/useToast'
import { hasStatus, toApiError } from '../services/apiError'
import * as libraryService from '../services/libraryService'
import type { LibrarySnapshot } from '../services/libraryService'
import type { SavedListName } from '../types/library'
import { LibraryContext, type LibraryStatus, type TitleRef } from './libraryContext'

const LIST_LABELS: Record<SavedListName, string> = {
  watchlist: 'your watchlist',
  favorites: 'your favorites',
}

const NO_REVISIONS = { watchlist: 0, favorites: 0, ratings: 0 }

function withMember(ids: ReadonlySet<number>, id: number, member: boolean) {
  const next = new Set(ids)
  if (member) next.add(id)
  else next.delete(id)
  return next
}

/** Knows which titles the signed-in user saved and rated, and changes them. */
export function LibraryProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth()
  const { showToast } = useToast()
  const [revisions, setRevisions] = useState(NO_REVISIONS)

  // A new function per user, so signing in as someone else loads their library.
  const userId = user?.id ?? null
  const loader = useMemo(
    () =>
      userId === null ? null : (signal: AbortSignal) => libraryService.loadLibrary(signal),
    [userId],
  )
  const { data, error, isLoading, reload, setData } = useAsync<LibrarySnapshot>(loader)

  let status: LibraryStatus = 'ready'
  if (userId === null) status = 'idle'
  else if (isLoading) status = 'loading'
  else if (error) status = 'error'

  const bump = useCallback((name: keyof typeof NO_REVISIONS) => {
    setRevisions((current) => ({ ...current, [name]: current[name] + 1 }))
  }, [])

  const reportFailure = useCallback(
    (failure: unknown, action: string) => {
      // An expired session has its own message.
      if (hasStatus(failure, 401)) return
      showToast({ tone: 'error', message: `Couldn’t ${action}. ${toApiError(failure).message}` })
    },
    [showToast],
  )

  const setSaved = useCallback(
    async (list: SavedListName, title: TitleRef, saved: boolean): Promise<void> => {
      const label = LIST_LABELS[list]
      try {
        await (saved ? libraryService.addSaved : libraryService.removeSaved)(list, title.id)
      } catch (failure) {
        reportFailure(failure, saved ? `add ${title.name} to ${label}` : `remove ${title.name}`)
        return
      }
      setData((library) => ({ ...library, [list]: withMember(library[list], title.id, saved) }))
      bump(list)
      showToast({
        message: saved ? `Added ${title.name} to ${label}` : `Removed ${title.name} from ${label}`,
      })
    },
    [bump, reportFailure, setData, showToast],
  )

  const rate = useCallback(
    async (title: TitleRef, score: number) => {
      try {
        const alreadyRated = data?.ratings.has(title.id) ?? false
        const rating = await libraryService.saveRating(title.id, score, alreadyRated)
        setData((library) => ({
          ...library,
          ratings: new Map(library.ratings).set(title.id, rating.score),
        }))
        bump('ratings')
        showToast({ message: `Rated ${title.name} ${rating.score} out of 10` })
        return rating
      } catch (failure) {
        reportFailure(failure, `rate ${title.name}`)
        return null
      }
    },
    [bump, data, reportFailure, setData, showToast],
  )

  const removeRating = useCallback(
    async (title: TitleRef) => {
      try {
        await libraryService.deleteRating(title.id)
      } catch (failure) {
        reportFailure(failure, `remove your rating of ${title.name}`)
        return false
      }
      setData((library) => {
        const ratings = new Map(library.ratings)
        ratings.delete(title.id)
        return { ...library, ratings }
      })
      bump('ratings')
      showToast({ message: `Removed your rating of ${title.name}` })
      return true
    },
    [bump, reportFailure, setData, showToast],
  )

  const value = useMemo(
    () => ({
      status,
      revisions,
      isSaved: (list: SavedListName, titleId: number) => data?.[list].has(titleId) ?? false,
      ratingFor: (titleId: number) => data?.ratings.get(titleId) ?? null,
      setSaved,
      rate,
      removeRating,
      reload,
    }),
    [status, revisions, data, setSaved, rate, removeRating, reload],
  )

  return <LibraryContext value={value}>{children}</LibraryContext>
}
