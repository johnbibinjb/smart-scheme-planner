import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'

import { capabilitiesFor, type Capability } from '@/lib/capabilities'
import { getMe, login, logout } from '@/services/api/auth'
import { getAccessToken, setAccessToken } from '@/services/api/session'
import type { OfficerProfile } from '@/types/auth'

export type AuthStatus = 'checking' | 'authenticated' | 'unauthenticated'

interface AuthContextValue {
  status: AuthStatus
  user: OfficerProfile | null
  capabilities: ReadonlySet<Capability>
  hasCapability: (capability: Capability) => boolean
  hasAnyCapability: (capabilities: readonly Capability[]) => boolean
  signIn: (email: string, password: string) => Promise<OfficerProfile>
  signOut: () => Promise<void>
  refreshProfile: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<OfficerProfile | null>(null)
  const [status, setStatus] = useState<AuthStatus>(() =>
    getAccessToken() ? 'checking' : 'unauthenticated',
  )

  useEffect(() => {
    if (!getAccessToken()) return
    let active = true
    getMe()
      .then((profile) => {
        if (!active) return
        setUser(profile)
        setStatus('authenticated')
      })
      .catch(() => {
        if (!active) return
        setAccessToken(null)
        setUser(null)
        setStatus('unauthenticated')
      })
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    const handleUnauthorized = () => {
      setAccessToken(null)
      setUser(null)
      setStatus('unauthenticated')
    }
    window.addEventListener('schemewise:unauthorized', handleUnauthorized)
    return () =>
      window.removeEventListener('schemewise:unauthorized', handleUnauthorized)
  }, [])

  const signIn = useCallback(async (email: string, password: string) => {
    const session = await login({ email: email.trim(), password })
    setUser(session.user)
    setStatus('authenticated')
    return session.user
  }, [])

  const signOut = useCallback(async () => {
    try {
      await logout()
    } catch {
      // A provider-side revocation failure must not keep a local session alive.
      setAccessToken(null)
    } finally {
      setUser(null)
      setStatus('unauthenticated')
    }
  }, [])

  const refreshProfile = useCallback(async () => {
    const profile = await getMe()
    setUser(profile)
    setStatus('authenticated')
  }, [])

  const capabilities = useMemo(() => capabilitiesFor(user), [user])

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      user,
      capabilities,
      hasCapability: (capability) => capabilities.has(capability),
      hasAnyCapability: (required) =>
        required.some((capability) => capabilities.has(capability)),
      signIn,
      signOut,
      refreshProfile,
    }),
    [status, user, capabilities, signIn, signOut, refreshProfile],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider')
  return context
}
