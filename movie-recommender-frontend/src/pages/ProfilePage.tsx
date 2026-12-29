import { useEffect } from 'react'
import { useLocation } from 'react-router-dom'
import { AccountForm } from '../components/forms/AccountForm'
import { GenrePreferences } from '../components/forms/GenrePreferences'
import { RatingList } from '../components/titles/RatingList'
import { useAuth } from '../hooks/useAuth'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { formatDate } from '../utils/format'

const HEADING = 'display mb-2 text-3xl sm:text-4xl'
const SECTION = 'scroll-mt-24'

export function ProfilePage() {
  useDocumentTitle('Profile')
  const { user } = useAuth()
  const { hash } = useLocation()

  // The page loads on demand, after the browser has looked for the #section.
  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView()
  }, [hash])

  if (!user) return null

  return (
    <div className="shell pt-8 sm:pt-12">
      <h1 className="display text-5xl wrap-break-word sm:text-6xl">{user.username}</h1>
      <p className="mt-3 text-mist">Member since {formatDate(user.created_at)}</p>

      <div className="mt-12 grid gap-x-20 gap-y-16 lg:grid-cols-[minmax(0,22rem)_minmax(0,1fr)]">
        <section aria-labelledby="account" className={SECTION}>
          <h2 id="account" className={`${HEADING} mb-6`}>
            Account
          </h2>
          <AccountForm key={user.id} user={user} />
        </section>
        <div className="space-y-16">
          <section id="genres" aria-labelledby="genres-heading" className={SECTION}>
            <h2 id="genres-heading" className={HEADING}>
              Favorite genres
            </h2>
            <p className="mb-6 max-w-prose text-mist">
              Your recommendations start from these.
            </p>
            <GenrePreferences />
          </section>
          <section id="ratings" aria-labelledby="ratings-heading" className={SECTION}>
            <h2 id="ratings-heading" className={HEADING}>
              Your ratings
            </h2>
            <p className="mb-6 text-mist">Most recently changed first.</p>
            <RatingList />
          </section>
        </div>
      </div>
    </div>
  )
}
