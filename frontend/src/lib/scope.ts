import type { BlockReference, DistrictReference, PanchayatReference } from '@/types/reference'
import type { OfficerProfile } from '@/types/auth'

function grantsFor(user: OfficerProfile) {
  return user.roles
}

export function hasGlobalScope(user: OfficerProfile): boolean {
  return grantsFor(user).some((grant) => grant.scope_type === 'global')
}

/**
 * Narrow reference data to the caller's authorized geography for form choices.
 *
 * The backend still validates scope on every write. This only prevents officers
 * from being offered locations the API will reject.
 */
export function filterDistricts(
  user: OfficerProfile,
  districts: DistrictReference[],
): DistrictReference[] {
  if (hasGlobalScope(user)) return districts
  const allowed = new Set(
    grantsFor(user)
      .map((grant) => grant.district_id)
      .filter((value): value is string => Boolean(value)),
  )
  return districts.filter((district) => allowed.has(district.id))
}

export function filterBlocks(
  user: OfficerProfile,
  district: DistrictReference,
): BlockReference[] {
  if (hasGlobalScope(user)) return district.blocks
  const grants = grantsFor(user).filter(
    (grant) => grant.district_id === district.id,
  )
  if (grants.some((grant) => grant.scope_type === 'district')) {
    return district.blocks
  }
  const allowed = new Set(
    grants
      .map((grant) => grant.block_id)
      .filter((value): value is string => Boolean(value)),
  )
  return district.blocks.filter((block) => allowed.has(block.id))
}

export function filterPanchayats(
  user: OfficerProfile,
  district: DistrictReference,
  block: BlockReference,
): PanchayatReference[] {
  if (hasGlobalScope(user)) return block.panchayats
  const grants = grantsFor(user).filter(
    (grant) => grant.district_id === district.id,
  )
  if (
    grants.some(
      (grant) =>
        grant.scope_type === 'district' ||
        (grant.scope_type === 'block' && grant.block_id === block.id),
    )
  ) {
    return block.panchayats
  }
  const allowed = new Set(
    grants
      .filter((grant) => grant.scope_type === 'panchayat')
      .map((grant) => grant.panchayat_id)
      .filter((value): value is string => Boolean(value)),
  )
  return block.panchayats.filter((panchayat) => allowed.has(panchayat.id))
}
