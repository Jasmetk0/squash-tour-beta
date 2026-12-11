import type { GrandSlamWeekEvent } from './atpCalendarReferencePackages'
import type { RunSourcePackagePreview } from './runPackageSetup'

export type GrandSlamSetup = Record<string, unknown> & {
  package_id: string
  package_type: 'Setup'
  source_version: number
}
export type GrandSlamSetupPreview = Omit<RunSourcePackagePreview, 'document'> & {
  document: GrandSlamSetup
  reference_window_count: number
  reference_windows: GrandSlamWeekEvent[]
  source_reference_only: true
}

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function scoped(scope: unknown): boolean {
  return Array.isArray(scope) && scope.length > 0 && scope.every(
    item => typeof item === 'string' && item.startsWith('tennis.grand_slam.'),
  )
}

/** Narrow this Admin import to the three Grand Slam reference packages. */
export function readGrandSlamSetup(value: unknown): GrandSlamSetup | undefined {
  if (!record(value) || value.package_type !== 'Setup' ||
      typeof value.package_id !== 'string' || value.package_id.length === 0 ||
      typeof value.source_version !== 'number' || !Number.isSafeInteger(value.source_version) ||
      value.source_version < 1 || !scoped(value.explicit_scope) ||
      !Array.isArray(value.children) || value.children.length !== 3) return undefined

  const kinds = new Set(['Category', 'Series', 'Calendar'])
  for (const child of value.children) {
    if (!record(child) || typeof child.package_type !== 'string' || !kinds.delete(child.package_type) ||
        !scoped(child.explicit_scope) || !Array.isArray(child.entities) || child.entities.length === 0 ||
        child.entities.some(entity => !record(entity) || !scoped([entity.scope, entity.entity_kind]))) {
      return undefined
    }
    if (child.package_type === 'Calendar' &&
        (child.package_id !== 'calendar-grand-slams' ||
          child.entities.some(entity => entity.entity_kind !== 'tennis.grand_slam.occurrence.reference.v1'))) {
      return undefined
    }
  }
  return value as GrandSlamSetup
}
