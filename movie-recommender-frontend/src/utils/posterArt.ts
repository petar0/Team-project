import type { TitleSummary } from '../types/title'

export interface PosterTone {
  /** Flat colour of the poster. */
  ground: string
  /** Colour of the drawn shape. */
  shape: string
  /** Colour of the lettering. */
  ink: string
}

const TONES: readonly PosterTone[] = [
  { ground: '#5c1f2c', shape: '#c94c40', ink: '#f8e6d6' },
  { ground: '#0f4851', shape: '#3a9a92', ink: '#e6f4e8' },
  { ground: '#8a4f1d', shape: '#e2a03f', ink: '#fff2d8' },
  { ground: '#3b2b7a', shape: '#8d70f2', ink: '#f0eaff' },
  { ground: '#23406f', shape: '#8aaedd', ink: '#f0f5fc' },
  { ground: '#33482f', shape: '#a0ad5c', ink: '#f4f4dd' },
  { ground: '#d8d1c3', shape: '#a83c2f', ink: '#1b1a1f' },
  { ground: '#20253a', shape: '#d9c9a7', ink: '#f3eee3' },
  { ground: '#6a2a57', shape: '#e28ca3', ink: '#ffecf1' },
]

export const POSTER_SHAPES = ['disc', 'beam', 'horizon', 'bars', 'rings'] as const
export type PosterShape = (typeof POSTER_SHAPES)[number]

type Seed = Pick<TitleSummary, 'id'>

/** The same title always gets the same colours, on every page. */
export const getPosterTone = ({ id }: Seed) => TONES[(id * 5) % TONES.length]

/** Page area behind a large title: navy with a trace of the poster's colour. */
export const getBandColor = (title: Seed) =>
  `color-mix(in oklab, ${getPosterTone(title).ground} 13%, #161d36)`
export const getPosterShape = ({ id }: Seed) => POSTER_SHAPES[(id * 3) % POSTER_SHAPES.length]

/**
 * Lettering size in container units (percent of the poster width): as large as
 * possible while the longest word fits the width and the name fits the height.
 */
export function getPosterLetterSize(name: string): number {
  const longestWord = Math.max(...name.split(/[\s-]+/).map((word) => word.length), 1)
  const byWord = 86 / (longestWord * 0.47)
  const byLength = 62 / Math.sqrt(name.length * 0.62)
  return Math.round(Math.max(7, Math.min(24, byWord, byLength)) * 10) / 10
}
