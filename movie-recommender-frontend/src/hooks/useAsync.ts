import { useCallback, useEffect, useState } from 'react'
import { toApiError, type ApiError } from '../services/apiError'

export type Loader<T> = (signal: AbortSignal) => Promise<T>

interface Settled<T> {
  loader: Loader<T>
  attempt: number
  data: T | undefined
  error: ApiError | null
}

export interface AsyncState<T> {
  /** Result for the current loader, kept while the same loader reloads. */
  data: T | undefined
  /** Last result of any loader, to keep a page filled while the next one loads. */
  previousData: T | undefined
  error: ApiError | null
  isLoading: boolean
  reload: () => void
  setData: (update: (data: T) => T) => void
}

/**
 * Loads data and cancels the request when the loader changes or the component
 * unmounts. The loader must be stable: a module function or a useCallback.
 * Pass null to wait.
 */
export function useAsync<T>(loader: Loader<T> | null): AsyncState<T> {
  const [attempt, setAttempt] = useState(0)
  const [settled, setSettled] = useState<Settled<T> | null>(null)

  useEffect(() => {
    if (!loader) return
    const controller = new AbortController()
    loader(controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) setSettled({ loader, attempt, data, error: null })
      },
      (error: unknown) => {
        if (controller.signal.aborted) return
        setSettled((previous) => ({
          loader,
          attempt,
          data: previous?.loader === loader ? previous.data : undefined,
          error: toApiError(error),
        }))
      },
    )
    return () => controller.abort()
  }, [loader, attempt])

  const reload = useCallback(() => setAttempt((value) => value + 1), [])

  const setData = useCallback((update: (data: T) => T) => {
    setSettled((previous) =>
      previous?.data === undefined ? previous : { ...previous, data: update(previous.data) },
    )
  }, [])

  const current = loader && settled?.loader === loader ? settled : null
  const isLoading = loader !== null && current?.attempt !== attempt

  return {
    data: current?.data,
    previousData: settled?.data,
    error: isLoading ? null : (current?.error ?? null),
    isLoading,
    reload,
    setData,
  }
}
