import type { ReactNode } from 'react'

interface AuthPanelProps {
  title: string
  intro?: ReactNode
  children: ReactNode
  footer: ReactNode
}

export function AuthPanel({ title, intro, children, footer }: AuthPanelProps) {
  return (
    <div className="shell flex justify-center pt-10 sm:pt-16">
      <div className="w-full max-w-md">
        <h1 className="display text-5xl sm:text-6xl">{title}</h1>
        {intro && <p className="mt-4 text-mist">{intro}</p>}
        <div className="mt-8">{children}</div>
        <p className="mt-8 border-t border-line pt-6 text-mist">{footer}</p>
      </div>
    </div>
  )
}
