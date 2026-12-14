import type { OfficerProfile } from '@/types/auth'

export type Capability =
  | 'projects:read'
  | 'projects:write'
  | 'projects:delete'
  | 'documents:read'
  | 'documents:write'
  | 'planning:run'
  | 'compliance:run'
  | 'reports:read'
  | 'reports:generate'
  | 'catalogue:read'
  | 'catalogue:write'
  | 'audit:read'
  | 'users:manage'

/**
 * Mirrors backend/app/security/permissions.py.
 *
 * This map only hides controls the caller cannot use. The backend reloads
 * roles from the database on every request and remains the authority.
 */
const ROLE_CAPABILITIES: Record<string, ReadonlySet<Capability>> = {
  admin: new Set<Capability>([
    'projects:read',
    'projects:write',
    'projects:delete',
    'documents:read',
    'documents:write',
    'planning:run',
    'compliance:run',
    'reports:read',
    'reports:generate',
    'catalogue:read',
    'catalogue:write',
    'audit:read',
    'users:manage',
  ]),
  district_officer: new Set<Capability>([
    'projects:read',
    'projects:write',
    'documents:read',
    'documents:write',
    'planning:run',
    'compliance:run',
    'reports:read',
    'reports:generate',
    'catalogue:read',
  ]),
  block_officer: new Set<Capability>([
    'projects:read',
    'projects:write',
    'documents:read',
    'documents:write',
    'planning:run',
    'compliance:run',
    'reports:read',
    'reports:generate',
    'catalogue:read',
  ]),
  panchayat_officer: new Set<Capability>([
    'projects:read',
    'projects:write',
    'documents:read',
    'documents:write',
    'planning:run',
    'compliance:run',
    'reports:read',
    'reports:generate',
    'catalogue:read',
  ]),
  auditor: new Set<Capability>([
    'projects:read',
    'documents:read',
    'reports:read',
    'catalogue:read',
    'audit:read',
  ]),
}

export function capabilitiesFor(user: OfficerProfile | null): Set<Capability> {
  const capabilities = new Set<Capability>()
  if (!user) return capabilities
  user.roles.forEach((grant) => {
    ROLE_CAPABILITIES[grant.role_code]?.forEach((capability) =>
      capabilities.add(capability),
    )
  })
  return capabilities
}

export function can(
  user: OfficerProfile | null,
  capability: Capability,
): boolean {
  return capabilitiesFor(user).has(capability)
}

export function hasAnyCapability(
  user: OfficerProfile | null,
  required: readonly Capability[],
): boolean {
  const capabilities = capabilitiesFor(user)
  return required.some((capability) => capabilities.has(capability))
}

export function isReadOnly(user: OfficerProfile | null): boolean {
  return !!user && user.roles.length > 0 && !can(user, 'projects:write')
}
