import type { ReactNode } from 'react'

import { AccessDenied } from '@/components/common/AccessDenied'
import { useAuth } from '@/contexts/AuthContext'
import type { Capability } from '@/lib/capabilities'

interface RequireCapabilityProps {
  capabilities: readonly Capability[]
  mode?: 'any' | 'all'
  children: ReactNode
  title?: string
  description?: string
}

export function RequireCapability({
  capabilities,
  mode = 'any',
  children,
  title,
  description,
}: RequireCapabilityProps) {
  const { hasCapability } = useAuth()
  const allowed =
    mode === 'all'
      ? capabilities.every((capability) => hasCapability(capability))
      : capabilities.some((capability) => hasCapability(capability))

  if (!allowed) {
    return <AccessDenied title={title} description={description} />
  }
  return <>{children}</>
}
