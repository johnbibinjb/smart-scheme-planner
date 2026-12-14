import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'

import type { SchemeLevel } from '@/types/schemes'

export interface SelectedScheme {
  id: string
  versionId: string
  code: string
  name: string
  schemeLevel: SchemeLevel
}

type ToggleResult = 'added' | 'removed' | 'limit'

interface ComparisonContextValue {
  schemes: SelectedScheme[]
  maxSchemes: number
  toggle: (scheme: SelectedScheme) => ToggleResult
  remove: (schemeId: string) => void
  clear: () => void
  isSelected: (schemeId: string) => boolean
}

const STORAGE_KEY = 'schemewise.comparison'
const MAX_SCHEMES = 5

const ComparisonContext = createContext<ComparisonContextValue | null>(null)

function readStoredSelection(): SelectedScheme[] {
  try {
    const raw = window.sessionStorage.getItem(STORAGE_KEY)
    if (!raw) return []
    const parsed: unknown = JSON.parse(raw)
    if (!Array.isArray(parsed)) return []
    return parsed
      .filter(
        (item): item is SelectedScheme =>
          !!item &&
          typeof item === 'object' &&
          typeof (item as SelectedScheme).id === 'string' &&
          typeof (item as SelectedScheme).versionId === 'string' &&
          typeof (item as SelectedScheme).code === 'string' &&
          typeof (item as SelectedScheme).name === 'string',
      )
      .slice(0, MAX_SCHEMES)
  } catch {
    return []
  }
}

export function ComparisonProvider({ children }: { children: ReactNode }) {
  const [schemes, setSchemes] = useState<SelectedScheme[]>(readStoredSelection)

  useEffect(() => {
    try {
      window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(schemes))
    } catch {
      // Selection is a convenience, not authoritative state.
    }
  }, [schemes])

  const toggle = useCallback((scheme: SelectedScheme): ToggleResult => {
    let result: ToggleResult = 'added'
    setSchemes((current) => {
      if (current.some((item) => item.id === scheme.id)) {
        result = 'removed'
        return current.filter((item) => item.id !== scheme.id)
      }
      if (current.length >= MAX_SCHEMES) {
        result = 'limit'
        return current
      }
      return [...current, scheme]
    })
    return result
  }, [])

  const remove = useCallback((schemeId: string) => {
    setSchemes((current) => current.filter((item) => item.id !== schemeId))
  }, [])

  const clear = useCallback(() => setSchemes([]), [])

  const value = useMemo<ComparisonContextValue>(
    () => ({
      schemes,
      maxSchemes: MAX_SCHEMES,
      toggle,
      remove,
      clear,
      isSelected: (schemeId) =>
        schemes.some((scheme) => scheme.id === schemeId),
    }),
    [schemes, toggle, remove, clear],
  )

  return (
    <ComparisonContext.Provider value={value}>
      {children}
    </ComparisonContext.Provider>
  )
}

export function useComparison(): ComparisonContextValue {
  const context = useContext(ComparisonContext)
  if (!context)
    throw new Error('useComparison must be used inside ComparisonProvider')
  return context
}
