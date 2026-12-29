import { Search } from 'lucide-react'
import { useNavigate } from 'react-router-dom'

export function HeaderSearch({ onSearch }: { onSearch?: () => void }) {
  const navigate = useNavigate()

  return (
    <form
      role="search"
      className="relative"
      onSubmit={(event) => {
        event.preventDefault()
        const form = event.currentTarget
        const q = String(new FormData(form).get('q') ?? '').trim()
        navigate(q ? `/discover?${new URLSearchParams({ q })}` : '/discover')
        form.reset()
        onSearch?.()
      }}
    >
      <Search
        aria-hidden="true"
        className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-mist"
      />
      <input
        type="search"
        name="q"
        maxLength={200}
        aria-label="Search movies and series"
        placeholder="Search titles"
        className="h-10 w-full rounded-md border border-line bg-coal pr-3 pl-9 text-base outline-offset-0 placeholder:text-mist hover:border-mist/60 md:text-sm"
      />
    </form>
  )
}
