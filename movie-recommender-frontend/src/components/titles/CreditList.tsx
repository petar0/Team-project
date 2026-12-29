import type { Credit, PersonRole } from '../../types/title'

const byRole = (credits: Credit[], role: PersonRole) =>
  credits.filter((credit) => credit.role === role)

function Crew({ label, credits }: { label: string; credits: Credit[] }) {
  if (credits.length === 0) return null
  return (
    <div>
      <dt className="text-sm text-mist">{credits.length === 1 ? label : `${label}s`}</dt>
      <dd className="mt-0.5 font-semibold">
        {credits.map(({ person }) => person.name).join(', ')}
      </dd>
    </div>
  )
}

/** Set like the billing block of a film: character on the left, performer on the right. */
export function CreditList({ credits }: { credits: Credit[] }) {
  const cast = byRole(credits, 'actor')
  const directors = byRole(credits, 'director')
  const writers = byRole(credits, 'writer')

  return (
    <section aria-labelledby="credits">
      <h2 id="credits" className="display text-3xl sm:text-4xl">
        Cast and crew
      </h2>
      {credits.length === 0 && (
        <p className="mt-4 text-mist">No cast or crew is listed for this title.</p>
      )}
      {(directors.length > 0 || writers.length > 0) && (
        <dl className="mt-5 flex flex-wrap gap-x-12 gap-y-4">
          <Crew label="Director" credits={directors} />
          <Crew label="Writer" credits={writers} />
        </dl>
      )}
      {cast.length > 0 && (
        <ul className="mt-6 max-w-3xl border-t border-line">
          {cast.map(({ person, character_name: character }) => (
            <li
              key={person.id}
              className="flex flex-wrap items-baseline justify-between gap-x-6 border-b border-line py-3"
            >
              <span className="font-semibold">{person.name}</span>
              {character && <span className="text-mist">{character}</span>}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
