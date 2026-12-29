import { ChevronDown } from 'lucide-react'
import { useId, type SelectHTMLAttributes } from 'react'

interface SelectProps extends Omit<SelectHTMLAttributes<HTMLSelectElement>, 'id'> {
  label: string
  /** inline: label beside the control, and hidden on small screens. */
  layout?: 'stacked' | 'inline'
}

export function Select({ label, layout = 'stacked', children, ...rest }: SelectProps) {
  const id = useId()
  return (
    <div className={layout === 'inline' ? 'flex items-center gap-3' : 'flex-1'}>
      <label
        htmlFor={id}
        className={`text-sm whitespace-nowrap text-mist ${layout === 'inline' ? 'max-sm:sr-only' : 'mb-1 block'}`}
      >
        {label}
      </label>
      <div className="relative">
        <select
          id={id}
          className="h-11 w-full appearance-none rounded-md border border-line bg-raised pr-9 pl-3 outline-offset-0 hover:border-mist/60"
          {...rest}
        >
          {children}
        </select>
        <ChevronDown
          aria-hidden="true"
          className="pointer-events-none absolute top-1/2 right-3 size-4 -translate-y-1/2 text-mist"
        />
      </div>
    </div>
  )
}
