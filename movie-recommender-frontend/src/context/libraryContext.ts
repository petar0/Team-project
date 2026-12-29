import { createContext } from 'react'
import type { Rating, SavedListName } from '../types/library'

export type LibraryStatus = 'idle' | 'loading' | 'ready' | 'error'

export interface TitleRef {
  id: number
  name: string
}

export interface LibraryContextValue {
  /** idle for guests. */
  status: LibraryStatus
  /** Grows with every change to a list, so pages showing it know when to reload. */
  revisions: Record<SavedListName | 'ratings', number>
  isSaved: (list: SavedListName, titleId: number) => boolean
  ratingFor: (titleId: number) => number | null
  setSaved: (list: SavedListName, title: TitleRef, saved: boolean) => Promise<void>
  /** Resolves to null when saving failed; the user has been told already. */
  rate: (title: TitleRef, score: number) => Promise<Rating | null>
  /** Resolves to false when removing failed. */
  removeRating: (title: TitleRef) => Promise<boolean>
  reload: () => void
}

export const LibraryContext = createContext<LibraryContextValue | null>(null)
