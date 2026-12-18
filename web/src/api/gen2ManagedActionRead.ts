import {digest, identity, managedBranchApi, managedRequestWithHeaders} from './gen2Managed'
import {readManagedActionEvidence} from './gen2ManagedActionEvidence'
import {decodeManagedActionInspection, type ManagedActionInspection} from './gen2ManagedActionInspection'
import {readManagedActionSlot} from './gen2ManagedActionSlot'
import {readManagedActionAux} from './gen2ManagedTour'

type SelectedScope = {run: string; branch: string; snapshot?: string}
type CompactPosition = {inspection: Extract<ManagedActionInspection, {ready: false}>}
  | {inspection: Extract<ManagedActionInspection, {ready: true}>;
      nextSlot: ReturnType<typeof readManagedActionSlot>; editionEvidence: ReturnType<typeof readManagedActionEvidence>;
      auxiliary: ReturnType<typeof readManagedActionAux>}

/**
 * Explicit experimental GET only. This is not the normal Managed page loader
 * and has no legacy fallback, mutation capability or historical authority.
 */
export async function inspectManagedAction(scope: SelectedScope, signal?: AbortSignal): Promise<CompactPosition> {
  if (!identity(scope.run) || !identity(scope.branch) || (scope.snapshot !== undefined && !digest(scope.snapshot))) {
    throw new Error('Invalid selected Managed Tour position')
  }
  const endpoint = managedBranchApi(scope.run, scope.branch) + '/calendar-tour/action-inspection'
  const {value, snapshot} = await managedRequestWithHeaders(endpoint, undefined, signal)
  const inspection = decodeManagedActionInspection(value, snapshot, scope)
  if (!inspection.ready) return {inspection}
  const editions = new Set(inspection.authority.state.editions.map(row => row.edition.edition_id))
  return {
    inspection,
    nextSlot: readManagedActionSlot(inspection.payload.next_slot, editions),
    editionEvidence: readManagedActionEvidence(inspection.payload.edition_evidence),
    auxiliary: readManagedActionAux(inspection.payload, inspection.authority),
  }
}
