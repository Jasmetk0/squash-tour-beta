import {managedBranchApi, managedRequestWithHeaders, record} from './gen2Managed'
import type {ManagedTour} from './gen2ManagedTour'
import type {TourView} from './calendarTour'

export type ClosedEdition = {edition_id:string; name:string; week:number}
export type ClosedSeason = {season_index:number; editions:ClosedEdition[]}
export type EditionEvidence = TourView['edition_evidence'][string]

const whole = (value:unknown, min:number): value is number =>
  typeof value === 'number' && Number.isSafeInteger(value) && value >= min

/** Closed tournaments the server left out of the overview, by season. Without the server option there are none. */
export function readDeferredSeasons(view:TourView): ClosedSeason[] {
  const value = (view as unknown as Record<string, unknown>).deferred_history
  if (value === undefined) return []
  const invalid = () => Error('Invalid list of finished tournaments')
  if (!record(value) || value.schema_version !== 'gen2_deferred_history.v2' || !Array.isArray(value.seasons)
    || value.complete !== (value.seasons.length === 0)) throw invalid()
  const seen = new Set<string>(Object.keys(view.edition_evidence))
  return value.seasons.map(season => {
    if (!record(season) || !whole(season.season_index, 0) || !Array.isArray(season.editions)
      || !season.editions.length) throw invalid()
    const index = season.season_index
    return {season_index:index, editions:season.editions.map(row => {
      if (!record(row) || typeof row.edition_id !== 'string' || !row.edition_id || typeof row.name !== 'string'
        || !record(row.week) || row.week.season_index !== index || !whole(row.week.week, 1)
        || seen.has(row.edition_id)) throw invalid()
      seen.add(row.edition_id)
      return {edition_id:row.edition_id, name:row.name, week:row.week.week}
    })}
  })
}

/** The server verifies the matches of this one Edition when asked, at the position already shown. */
async function fetchClosedEdition(current:ManagedTour, editionId:string, signal:AbortSignal): Promise<EditionEvidence> {
  const {view} = current
  const {value, snapshot} = await managedRequestWithHeaders(managedBranchApi(view.run_id, view.branch_id)
    + '/calendar-tour/closed-history?edition_id=' + encodeURIComponent(editionId), undefined, signal)
  if (snapshot !== current.snapshot || !record(value) || value.schema_version !== 'gen2_closed_history.v1'
    || value.run_id !== view.run_id || value.branch_id !== view.branch_id
    || value.saved_head_revision_id !== view.saved_head_revision_id || value.draft_version !== view.draft_version
    || value.tour_fingerprint !== view.tour_fingerprint || value.checkpoint_fingerprint !== view.checkpoint_fingerprint) {
    throw new Error('The career changed; reload before opening its history')
  }
  const evidence = record(value.edition_evidence) ? value.edition_evidence : {}
  const row = evidence[editionId]
  if (Object.keys(evidence).length !== 1 || !record(row) || !Array.isArray(row.matches) || !Array.isArray(row.results)) {
    throw new Error('Invalid evidence of the closed Edition')
  }
  return row as EditionEvidence
}

type PendingEdition = {controller:AbortController; result:Promise<EditionEvidence>; readers:number}

// Automatic selection and the explicit history list use the same ManagedTour
// instance. A reload or Save replaces that instance, even at the same route.
const pending = new WeakMap<ManagedTour,Map<string,PendingEdition>>()

export async function readClosedEdition(current:ManagedTour, editionId:string, signal?:AbortSignal):Promise<EditionEvidence> {
  signal?.throwIfAborted()
  const requests = pending.get(current) ?? new Map<string,PendingEdition>()
  pending.set(current,requests)
  let request = requests.get(editionId)
  if (!request) {
    const controller = new AbortController()
    const result = fetchClosedEdition(current,editionId,controller.signal).finally(() => {
      // A late response after cancellation must not remove a newer request.
      if (requests.get(editionId)?.controller === controller) requests.delete(editionId)
    })
    request = {controller,result,readers:0}
    requests.set(editionId,request)
  }
  const active = request
  active.readers++
  if (!signal) return active.result
  return new Promise<EditionEvidence>((resolve,reject) => {
    function cancel() {
      if (--active.readers === 0 && requests.get(editionId) === active) {
        requests.delete(editionId)
        active.controller.abort()
      }
      reject(signal?.reason)
    }
    signal.addEventListener('abort',cancel,{once:true})
    active.result.then(resolve,reject).finally(() => signal.removeEventListener('abort',cancel))
  })
}
