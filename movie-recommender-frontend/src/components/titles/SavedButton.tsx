import { Bookmark, Heart } from 'lucide-react'
import { useState } from 'react'
import type { TitleRef } from '../../context/libraryContext'
import { useAuth } from '../../hooks/useAuth'
import { useAuthPrompt } from '../../hooks/useAuthPrompt'
import { useLibrary } from '../../hooks/useLibrary'
import type { SavedListName } from '../../types/library'
import { Button } from '../ui/Button'

const LISTS = {
  watchlist: {
    Icon: Bookmark,
    name: 'watchlist',
    add: 'Add to watchlist',
    saved: 'In your watchlist',
    reason: 'Your watchlist is kept in your account.',
  },
  favorites: {
    Icon: Heart,
    name: 'favorites',
    add: 'Add to favorites',
    saved: 'In your favorites',
    reason: 'Your favorites are kept in your account.',
  },
} as const

interface SavedButtonProps {
  list: SavedListName
  title: TitleRef
  /** icon: a corner button on a poster. */
  variant?: 'icon' | 'button'
}

export function SavedButton({ list, title, variant = 'button' }: SavedButtonProps) {
  const { status } = useAuth()
  const library = useLibrary()
  const { promptSignIn } = useAuthPrompt()
  const [isBusy, setIsBusy] = useState(false)
  const { Icon, name, add, saved, reason } = LISTS[list]
  const isSaved = library.isSaved(list, title.id)
  const isDisabled = isBusy || library.status === 'loading'

  const toggle = async () => {
    if (status !== 'authenticated') {
      promptSignIn(reason)
      return
    }
    setIsBusy(true)
    await library.setSaved(list, title, !isSaved)
    setIsBusy(false)
  }

  const icon = (
    <Icon
      key={String(isSaved)}
      aria-hidden="true"
      className={`size-5 ${isSaved ? 'saved-beat fill-current' : ''}`}
    />
  )

  if (variant === 'icon') {
    return (
      <button
        type="button"
        aria-pressed={isSaved}
        aria-label={`${title.name} in your ${name}`}
        title={isSaved ? saved : add}
        disabled={isDisabled}
        onClick={toggle}
        className={`grid size-10 place-items-center rounded transition-colors disabled:cursor-wait ${
          isSaved ? 'bg-violet text-white' : 'bg-night/80 text-paper hover:bg-night'
        }`}
      >
        {icon}
      </button>
    )
  }

  return (
    <Button
      variant="secondary"
      aria-pressed={isSaved}
      disabled={isDisabled}
      onClick={toggle}
      className={isSaved ? 'border-lilac/60! text-lilac!' : ''}
    >
      {icon}
      {isSaved ? saved : add}
    </Button>
  )
}
