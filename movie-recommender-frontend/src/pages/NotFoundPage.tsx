import { ButtonLink } from '../components/ui/Button'
import { useDocumentTitle } from '../hooks/useDocumentTitle'

interface NotFoundPageProps {
  title?: string
  text?: string
}

export function NotFoundPage({
  title = 'There’s nothing at this address',
  text = 'The address may be mistyped, or the page has moved.',
}: NotFoundPageProps) {
  useDocumentTitle('Page not found')
  return (
    <div className="shell pt-16 sm:pt-24">
      <p className="text-lg text-lilac">Error 404</p>
      <h1 className="display mt-3 max-w-[14ch] text-6xl sm:text-8xl">{title}</h1>
      <p className="mt-6 max-w-prose text-lg text-mist">{text}</p>
      <div className="mt-8 flex flex-wrap gap-3">
        <ButtonLink to="/discover">Browse all titles</ButtonLink>
        <ButtonLink to="/" variant="secondary">
          Go to the home page
        </ButtonLink>
      </div>
    </div>
  )
}
