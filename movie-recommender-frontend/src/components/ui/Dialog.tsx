import { X } from 'lucide-react'
import { useEffect, useId, useRef, type ReactNode } from 'react'

interface DialogProps {
  open: boolean
  onClose: () => void
  title: string
  children: ReactNode
  /** sheet: full height at the side, for long content on small screens. */
  variant?: 'modal' | 'sheet'
}

const POSITION = {
  modal: 'm-auto w-[min(28rem,calc(100vw-2rem))] rounded-lg p-6',
  sheet: 'mr-0 ml-auto h-dvh max-h-dvh w-[min(24rem,100vw)] max-w-none overflow-y-auto p-5',
}

/** Native modal dialog: the browser traps focus, closes on Escape and restores focus. */
export function Dialog({ open, onClose, title, children, variant = 'modal' }: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()

  useEffect(() => {
    const dialog = ref.current
    if (!dialog) return
    if (open && !dialog.open) dialog.showModal()
    if (!open && dialog.open) dialog.close()
  }, [open])

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onClose={onClose}
      onClick={(event) => {
        // The dialog itself is the target only for clicks on its backdrop or padding.
        if (event.target !== event.currentTarget) return
        const box = event.currentTarget.getBoundingClientRect()
        const isInside =
          event.clientX >= box.left &&
          event.clientX <= box.right &&
          event.clientY >= box.top &&
          event.clientY <= box.bottom
        if (!isInside) onClose()
      }}
      className={`border border-line bg-coal text-paper backdrop:bg-black/70 ${POSITION[variant]}`}
    >
      {open && (
        <>
          <div className="mb-4 flex items-start justify-between gap-4">
            <h2 id={titleId} className="display text-3xl">
              {title}
            </h2>
            <button
              type="button"
              aria-label="Close"
              onClick={onClose}
              className="-mt-1 -mr-2 grid size-10 shrink-0 place-items-center rounded-md text-mist hover:text-paper"
            >
              <X aria-hidden="true" className="size-5" />
            </button>
          </div>
          {children}
        </>
      )}
    </dialog>
  )
}
