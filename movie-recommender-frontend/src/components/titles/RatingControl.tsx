import { useState } from 'react'
import type { TitleRef } from '../../context/libraryContext'
import { useAuth } from '../../hooks/useAuth'
import { useAuthPrompt } from '../../hooks/useAuthPrompt'
import { useLibrary } from '../../hooks/useLibrary'
import type { Rating } from '../../types/library'

const SCORES = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]

interface RatingControlProps {
  title: TitleRef
  /** The API answers with the title's new average, so the page can show it. */
  onRated?: (rating: Rating) => void
  onRemoved?: () => void
}

/** Ten frames of film; the ones up to your score are lit. */
export function RatingControl({ title, onRated, onRemoved }: RatingControlProps) {
  const { status } = useAuth()
  const library = useLibrary()
  const { promptSignIn } = useAuthPrompt()
  const [isBusy, setIsBusy] = useState(false)
  const [preview, setPreview] = useState<number | null>(null)
  const own = library.ratingFor(title.id)
  const lit = preview ?? own ?? 0
  const isDisabled = isBusy || library.status === 'loading'

  const save = async (score: number) => {
    if (status !== 'authenticated') {
      promptSignIn('Your ratings shape what CineMatch recommends to you.')
      return
    }
    if (score === own) return
    setIsBusy(true)
    const rating = await library.rate(title, score)
    setIsBusy(false)
    if (rating) onRated?.(rating)
  }

  const remove = async () => {
    setIsBusy(true)
    const isRemoved = await library.removeRating(title)
    setIsBusy(false)
    if (isRemoved) onRemoved?.()
  }

  return (
    <div>
      <div className="flex min-h-9 items-center gap-4">
        <p className="font-semibold">
          {own === null ? 'Rate this title' : `Your rating: ${own} out of 10`}
        </p>
        {own !== null && (
          <button
            type="button"
            onClick={remove}
            disabled={isDisabled}
            className="rounded py-1 text-sm text-mist underline underline-offset-4 hover:text-paper disabled:opacity-60"
          >
            Remove
          </button>
        )}
      </div>
      <div
        role="group"
        aria-label={`Rate ${title.name}`}
        className="mt-1 grid max-w-md grid-cols-10 gap-0.5 overflow-hidden rounded sm:gap-1"
        onMouseLeave={() => setPreview(null)}
      >
        {SCORES.map((score) => (
          <button
            key={score}
            type="button"
            aria-label={`${score} out of 10`}
            aria-pressed={score === own}
            disabled={isDisabled}
            onClick={() => save(score)}
            onMouseEnter={() => setPreview(score)}
            onFocus={() => setPreview(score)}
            onBlur={() => setPreview(null)}
            className={`h-11 text-sm font-semibold tabular-nums -outline-offset-2 transition-colors disabled:cursor-wait ${
              score <= lit ? 'bg-violet text-white' : 'bg-paper/10 text-paper'
            }`}
          >
            {score}
          </button>
        ))}
      </div>
    </div>
  )
}
