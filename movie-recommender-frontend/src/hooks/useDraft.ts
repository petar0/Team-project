import { useState } from 'react'

/**
 * Text being typed for a value that lives elsewhere (here: the URL). The draft
 * follows outside changes, such as the back button, but not the echo of its own
 * commit, so letters typed meanwhile are never lost.
 */
export function useDraft(value: string, onCommit: (value: string) => void) {
  const [draft, setDraft] = useState(value)
  const [known, setKnown] = useState(value)

  if (value !== known) {
    setKnown(value)
    setDraft(value)
  }

  const commit = (next: string) => {
    if (next === known) return
    setKnown(next)
    onCommit(next)
  }

  return { draft, setDraft, commit }
}
