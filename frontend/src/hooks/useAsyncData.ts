import { useCallback, useEffect, useRef, useState } from 'react'

import { toApiError, type ApiError } from '@/services/api/client'

export type AsyncStatus = 'loading' | 'success' | 'error'

interface AsyncState<T> {
  status: AsyncStatus
  data: T | null
  error: ApiError | null
}

/**
 * Small request lifecycle helper for page-level loads.
 *
 * Callers provide the dependency list that should trigger a reload. The
 * AbortSignal is passed to the service so an unmount or filter change cannot
 * commit a stale response.
 */
export function useAsyncData<T>(
  load: (signal: AbortSignal) => Promise<T>,
  dependencies: readonly unknown[],
) {
  const [state, setState] = useState<AsyncState<T>>({
    status: 'loading',
    data: null,
    error: null,
  })
  const [reloadKey, setReloadKey] = useState(0)
  const loadRef = useRef(load)
  loadRef.current = load

  useEffect(() => {
    const controller = new AbortController()
    setState((current) => ({
      status: 'loading',
      data: current.data,
      error: null,
    }))
    loadRef
      .current(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) {
          setState({ status: 'success', data, error: null })
        }
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          setState({ status: 'error', data: null, error: toApiError(error) })
        }
      })
    return () => controller.abort()
    // The caller owns the dependency list for the request.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...dependencies, reloadKey])

  const reload = useCallback(() => setReloadKey((value) => value + 1), [])

  return { ...state, reload }
}

export function useDebouncedValue<T>(value: T, delay = 300): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay)
    return () => clearTimeout(timer)
  }, [value, delay])
  return debounced
}
