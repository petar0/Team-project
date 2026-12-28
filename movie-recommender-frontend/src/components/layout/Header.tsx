import { Menu, X } from 'lucide-react'
import { useState } from 'react'
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../../hooks/useAuth'
import { ButtonLink } from '../ui/Button'
import { HeaderSearch } from './HeaderSearch'
import { Logo } from './Logo'

const PUBLIC_LINKS = [
  { to: '/', label: 'Home' },
  { to: '/discover', label: 'Discover' },
]
const MEMBER_LINKS = [
  { to: '/watchlist', label: 'Watchlist' },
  { to: '/favorites', label: 'Favorites' },
]

export function Header() {
  const { status, user, logout } = useAuth()
  const navigate = useNavigate()
  const { pathname, search } = useLocation()
  // Remembers the page the menu was opened on, so moving to another one closes it.
  const [menuPath, setMenuPath] = useState<string | null>(null)
  const isMenuOpen = menuPath === pathname
  const closeMenu = () => setMenuPath(null)

  const isMember = status === 'authenticated'
  const links = isMember ? [...PUBLIC_LINKS, ...MEMBER_LINKS] : PUBLIC_LINKS
  const isAuthPage = pathname === '/login' || pathname === '/register'
  const authState = isAuthPage ? undefined : { from: pathname + search }

  const signOut = async () => {
    // Leave first: a member-only page would otherwise ask to sign in again.
    await navigate('/', { flushSync: true })
    logout()
  }

  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `flex min-h-11 items-center border-b-2 font-medium transition-colors ${
      isActive ? 'border-lilac text-paper' : 'border-transparent text-mist hover:text-paper'
    }`

  const account = isMember ? (
    <>
      <NavLink to="/profile" className={linkClass} onClick={closeMenu}>
        <span className="max-w-40 truncate">
          <span className="sr-only">Profile of </span>
          {user?.username}
        </span>
      </NavLink>
      <button
        type="button"
        onClick={signOut}
        className="min-h-11 rounded text-left font-medium text-mist hover:text-paper"
      >
        Sign out
      </button>
    </>
  ) : status === 'guest' ? (
    <>
      <NavLink to="/login" state={authState} className={linkClass} onClick={closeMenu}>
        Sign in
      </NavLink>
      <ButtonLink to="/register" state={authState} onClick={closeMenu}>
        Create account
      </ButtonLink>
    </>
  ) : null

  return (
    <header className="sticky top-0 z-30 border-b border-line/60 bg-night">
      <div className="shell flex h-16 items-center gap-8">
        <Link to="/" aria-label="CineMatch home" className="rounded">
          <Logo />
        </Link>
        <nav aria-label="Main" className="hidden gap-6 md:flex">
          {links.map((link) => (
            <NavLink key={link.to} to={link.to} end={link.to === '/'} className={linkClass}>
              {link.label}
            </NavLink>
          ))}
        </nav>
        <div className="ml-auto hidden items-center gap-6 md:flex">
          {/* Discover has its own, larger search field. */}
          {pathname !== '/discover' && (
            <div className="hidden w-52 lg:block xl:w-64">
              <HeaderSearch />
            </div>
          )}
          {account}
        </div>
        <button
          type="button"
          aria-expanded={isMenuOpen}
          aria-controls="mobile-menu"
          aria-label={isMenuOpen ? 'Close menu' : 'Open menu'}
          onClick={() => setMenuPath(isMenuOpen ? null : pathname)}
          className="-mr-2 ml-auto grid size-11 place-items-center rounded-md md:hidden"
        >
          {isMenuOpen ? (
            <X aria-hidden="true" className="size-6" />
          ) : (
            <Menu aria-hidden="true" className="size-6" />
          )}
        </button>
      </div>
      <div
        id="mobile-menu"
        hidden={!isMenuOpen}
        className="shell border-t border-line/60 pt-4 pb-6 md:hidden"
        onKeyDown={(event) => {
          if (event.key === 'Escape') closeMenu()
        }}
      >
        <HeaderSearch onSearch={closeMenu} />
        <nav aria-label="Main" className="mt-3 flex flex-col items-start gap-1 text-lg">
          {links.map((link) => (
            <NavLink
              key={link.to}
              to={link.to}
              end={link.to === '/'}
              className={linkClass}
              onClick={closeMenu}
            >
              {link.label}
            </NavLink>
          ))}
          {account}
        </nav>
      </div>
    </header>
  )
}
