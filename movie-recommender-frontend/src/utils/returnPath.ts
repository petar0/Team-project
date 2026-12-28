/**
 * Where to go after signing in. Only router state is read, never the URL, so a
 * crafted link cannot redirect anyone; the check keeps the value inside the app.
 */
export function getReturnPath(state: unknown): string {
  const from = (state as { from?: unknown } | null)?.from
  return typeof from === 'string' && /^\/(?!\/)/.test(from) ? from : '/'
}
