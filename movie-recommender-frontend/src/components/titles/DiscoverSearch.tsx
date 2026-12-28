import { Search, X } from 'lucide-react'
import { useEffect, useEffectEvent, useRef } from 'react'
import { useDraft } from '../../hooks/useDraft'

const TYPING_PAUSE_MS = 350

export function DiscoverSearch({
  value,
  onChange,
}: {
  value: string
  onChange: (value: string) => void
}) {
  const inputRef = useRef<HTMLInputElement>(null)
  const { draft, setDraft, commit } = useDraft(value, onChange)
  const commitDraft = useEffectEvent(() => commit(draft.trim()))

  // Search once typing pauses.
  useEffect(() => {
    const timer = window.setTimeout(() => commitDraft(), TYPING_PAUSE_MS)
    return () => window.clearTimeout(timer)
  }, [draft])

  return (
    <form
      role="search"
      className="relative"
      onSubmit={(event) => {
        event.preventDefault()
        commit(draft.trim())
      }}
    >
      <Search
        aria-hidden="true"
        className="pointer-events-none absolute top-1/2 left-4 size-5 -translate-y-1/2 text-mist sm:size-6"
      />
      <input
        ref={inputRef}
        type="text"
        inputMode="search"
        enterKeyHint="search"
        maxLength={200}
        value={draft}
        onChange={(event) => setDraft(event.target.value)}
        aria-label="Search movies and series by name"
        placeholder="Search by name"
        autoComplete="off"
        className="h-14 w-full rounded-md border border-line bg-coal px-12 text-lg outline-offset-0 placeholder:text-mist hover:border-mist/60 sm:h-16 sm:px-14 sm:text-xl"
      />
      {draft && (
        <button
          type="button"
          aria-label="Clear search"
          onClick={() => {
            setDraft('')
            commit('')
            inputRef.current?.focus()
          }}
          className="absolute inset-y-0 right-1 my-auto grid size-11 place-items-center rounded-md text-mist hover:text-paper"
        >
          <X aria-hidden="true" className="size-5" />
        </button>
      )}
    </form>
  )
}
