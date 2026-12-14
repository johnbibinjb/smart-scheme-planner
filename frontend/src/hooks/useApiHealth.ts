import { useCallback, useEffect, useState } from 'react'

import { describeApiError, getHealth } from '@/services/health'
import type { ApiHealthState } from '@/types/api'

export function useApiHealth() {
  const [state, setState] = useState<ApiHealthState>({ status: 'checking' })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()

    getHealth(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) {
          setState({ status: 'online', data })
        }
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          setState({ status: 'offline', message: describeApiError(error) })
        }
      })

    return () => controller.abort()
  }, [attempt])

  const retry = useCallback(() => {
    setState({ status: 'checking' })
    setAttempt((value) => value + 1)
  }, [])

  return { ...state, retry }
}
