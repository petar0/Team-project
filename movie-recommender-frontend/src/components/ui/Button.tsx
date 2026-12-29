import type { ButtonHTMLAttributes } from 'react'
import { Link, type LinkProps } from 'react-router-dom'
import { Spinner } from './Spinner'

type Variant = 'primary' | 'secondary' | 'quiet'

const BASE =
  'inline-flex min-h-11 items-center justify-center gap-2 rounded-md px-5 text-[0.95rem] font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-60'

const VARIANTS: Record<Variant, string> = {
  primary: 'bg-violet text-white hover:bg-[#8567f5]',
  secondary: 'border border-paper/25 bg-paper/5 text-paper hover:border-paper/50 hover:bg-paper/10',
  quiet: 'px-2 text-lilac hover:text-paper',
}

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant
  /** Shows a spinner and blocks a second click. */
  isBusy?: boolean
}

export function Button({
  variant = 'primary',
  isBusy = false,
  type = 'button',
  disabled,
  className = '',
  children,
  ...rest
}: ButtonProps) {
  return (
    <button
      type={type}
      disabled={disabled || isBusy}
      aria-busy={isBusy || undefined}
      className={`${BASE} ${VARIANTS[variant]} ${className}`}
      {...rest}
    >
      {isBusy && <Spinner />}
      {children}
    </button>
  )
}

export function ButtonLink({
  variant = 'primary',
  className = '',
  ...rest
}: LinkProps & { variant?: Variant; className?: string }) {
  return <Link className={`${BASE} ${VARIANTS[variant]} ${className}`} {...rest} />
}
