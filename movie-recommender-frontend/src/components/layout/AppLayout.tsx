import { useEffect, useRef } from 'react'
import { Outlet, ScrollRestoration, useLocation, useNavigation } from 'react-router-dom'
import { AuthPromptProvider } from '../../context/AuthPromptProvider'
import { Header } from './Header'
import { SessionNotice } from './SessionNotice'

export function AppLayout() {
  const { pathname } = useLocation()
  const navigation = useNavigation()
  const mainRef = useRef<HTMLElement>(null)
  const previousPath = useRef(pathname)

  // Move focus to the new page, so keyboard and screen reader users start at its top.
  useEffect(() => {
    if (previousPath.current === pathname) return
    previousPath.current = pathname
    mainRef.current?.focus({ preventScroll: true })
  }, [pathname])

  return (
    <AuthPromptProvider>
      <a
        href="#main"
        className="fixed top-2 left-2 z-50 -translate-y-20 rounded-md bg-violet px-4 py-2 font-semibold text-white focus:translate-y-0"
      >
        Skip to content
      </a>
      <div className="flex min-h-dvh flex-col">
        <Header />
        {navigation.state === 'loading' && (
          <div className="fixed inset-x-0 top-16 z-30 h-0.5 animate-pulse bg-violet" />
        )}
        <SessionNotice />
        <main id="main" ref={mainRef} tabIndex={-1} className="flex-1">
          <Outlet />
        </main>
        <footer className="mt-24 border-t border-line/60">
          <div className="shell space-y-2 py-8 text-sm text-mist">
            <p>CineMatch helps you find the next movie or series to watch.</p>
            {/* IMDb asks for exactly this sentence, see docs/DATASET_TECHNICAL_REPORT.md. */}
            <p>Information courtesy of IMDb (https://www.imdb.com). Used with permission.</p>
            <p>Recommendations are tested with the MovieLens ratings of GroupLens Research.</p>
          </div>
        </footer>
      </div>
      <ScrollRestoration />
    </AuthPromptProvider>
  )
}
