import type { TitleSummary } from '../../types/title'
import {
  getPosterLetterSize,
  getPosterShape,
  getPosterTone,
  type PosterShape,
} from '../../utils/posterArt'

/** One plain shape in the upper two thirds, clear of the lettering below. */
function Shape({ shape, color }: { shape: PosterShape; color: string }) {
  switch (shape) {
    case 'disc':
      return <circle cx="138" cy="84" r="86" fill={color} />
    case 'beam':
      return <path d="M200 14 0 92v96L200 34Z" fill={color} />
    case 'horizon':
      return <path d="M12 170a88 88 0 0 1 176 0Z" fill={color} />
    case 'bars':
      return <path d="M14 0h22v158H14zM52 0h22v112H52zM90 0h22v70H90zM128 0h22v38h-22z" fill={color} />
    case 'rings':
      return (
        <g fill="none" stroke={color} strokeWidth="13">
          <circle cx="42" cy="50" r="28" />
          <circle cx="42" cy="50" r="62" />
          <circle cx="42" cy="50" r="96" />
        </g>
      )
  }
}

/**
 * Stands in for a missing poster: the title set as its own poster, in colours
 * that belong to that title. The name is always repeated as real text nearby,
 * so screen readers skip this one.
 */
export function PosterArt({ title }: { title: TitleSummary }) {
  const tone = getPosterTone(title)
  return (
    <div
      aria-hidden="true"
      className="@container relative size-full overflow-hidden text-left"
      style={{ background: tone.ground, color: tone.ink }}
    >
      <svg viewBox="0 0 200 300" className="absolute inset-0 size-full">
        <Shape shape={getPosterShape(title)} color={tone.shape} />
      </svg>
      <p
        className="display absolute inset-x-[7cqw] bottom-[7cqw] wrap-break-word hyphens-none"
        style={{
          fontSize: `${getPosterLetterSize(title.name)}cqw`,
          fontStretch: '62%',
          fontWeight: 820,
          lineHeight: 0.9,
        }}
      >
        {title.name}
      </p>
    </div>
  )
}
