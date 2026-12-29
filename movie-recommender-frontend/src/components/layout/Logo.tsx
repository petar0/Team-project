/** Two frames that overlap; the shared part is the match. */
export function Logo() {
  return (
    <span className="flex items-center gap-2.5">
      <svg viewBox="0 0 32 24" aria-hidden="true" className="h-5 w-auto">
        <path d="M0 0h20v18H0z" fill="#eeedf4" />
        <path d="M12 6h20v18H12z" fill="#7655ee" />
        <path d="M12 6h8v12h-8z" fill="#0d1220" />
      </svg>
      <span className="text-lg font-bold tracking-tight [font-stretch:112%]">CineMatch</span>
    </span>
  )
}
