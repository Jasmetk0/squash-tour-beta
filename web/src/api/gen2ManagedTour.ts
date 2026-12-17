import {validateTourPreview, validateTourView, type TourCommand, type TourPreview, type TourView} from './calendarTour'
import {digest, managedBranchApi, managedRequestWithHeaders, record} from './gen2Managed'

export type ManagedTour = {view: TourView; snapshot: string}
const tourPath = (run: string, branch: string) => managedBranchApi(run, branch) + '/calendar-tour'

export async function inspectManagedTour(run: string, branch: string, signal?: AbortSignal): Promise<ManagedTour> {
  const {value, snapshot} = await managedRequestWithHeaders(tourPath(run, branch), undefined, signal)
  if (!snapshot || snapshot.length > 512 || !record(value)) throw new Error('Gen II Tour snapshot proof is unavailable')
  const view = validateTourView(value as TourView, run, branch)
  if (!view.state || !digest(view.tour_fingerprint) || !digest(view.checkpoint_fingerprint)
    || !Number.isSafeInteger(view.draft_version) || view.draft_version < 0 || typeof view.saved !== 'boolean'
    || !record(view.edition_evidence)) throw new Error('Gen II Tour state is incomplete')
  return {view, snapshot}
}

export async function previewManagedTour(current: ManagedTour, command: TourCommand, signal?: AbortSignal): Promise<TourPreview> {
  const {view, snapshot} = current
  const {value} = await managedRequestWithHeaders(tourPath(view.run_id, view.branch_id) + '/preview', command, signal, snapshot)
  if (!record(value) || !record(value.impact)) throw new Error('Gen II Tour preview could not be verified')
  return validateTourPreview(value as TourPreview, command, view.run_id, view.branch_id)
}

export async function executeManagedTour(current: ManagedTour, review: TourPreview, signal?: AbortSignal): Promise<ManagedTour> {
  const {view, snapshot} = current
  await managedRequestWithHeaders(tourPath(view.run_id, view.branch_id) + '/execute', {
    command: review.command, expected_preview_fingerprint: review.preview_fingerprint, explicit_confirmation: true,
  }, signal, snapshot)
  const latest = await inspectManagedTour(view.run_id, view.branch_id, signal)
  if (latest.view.saved || latest.view.saved_head_revision_id !== view.saved_head_revision_id
    || latest.view.draft_version !== view.draft_version + 1) {
    throw new Error('Gen II Tour changed after execution; reload before continuing')
  }
  return latest
}

export async function saveManagedTour(current: ManagedTour, signal?: AbortSignal): Promise<ManagedTour> {
  const {view, snapshot} = current
  const {value} = await managedRequestWithHeaders(tourPath(view.run_id, view.branch_id) + '/save', {
    expected_draft_version: view.draft_version, expected_calendar_tour_fingerprint: view.tour_fingerprint,
  }, signal, snapshot)
  if (!record(value) || value.schema_version !== 'calendar_tour_save_receipt.v1'
    || value.run_id !== view.run_id || value.branch_id !== view.branch_id || !record(value.saved_revision)
    || value.saved_revision.run_id !== view.run_id || value.saved_revision.branch_id !== view.branch_id
    || typeof value.saved_revision.revision_id !== 'string' || value.saved_revision.revision_id === view.saved_head_revision_id
    || value.saved_revision.parent_revision_id !== view.saved_head_revision_id) {
    throw new Error('Gen II Tour Save receipt is invalid; reload before continuing')
  }
  const latest = await inspectManagedTour(view.run_id, view.branch_id, signal)
  if (!latest.view.saved || latest.view.saved_head_revision_id !== value.saved_revision.revision_id
    || latest.view.tour_fingerprint !== view.tour_fingerprint) {
    throw new Error('Gen II Tour changed after Save; reload before continuing')
  }
  return latest
}

export type ManagedSavedRow = {
  revision_id: string; root: string; revision_branch_id: string; sequence: number;
  kind: string; parent_revision_id: string | null; is_shared_revision: boolean; is_branch_head: boolean
}
export type ManagedSavedPage = {saved_revisions: ManagedSavedRow[]; next_before_revision_id: string | null; total_count: number}
export async function inspectManagedSavedHistory(view: TourView, before?: string, signal?: AbortSignal): Promise<ManagedSavedPage> {
  const request = new URLSearchParams({limit:'50'})
  if (before) request.set('before_revision_id', before)
  const {value} = await managedRequestWithHeaders(tourPath(view.run_id, view.branch_id) + '/saved-revisions?' + request, undefined, signal)
  if (!record(value) || value.schema_version !== 'gen2_saved_history.v1' || value.run_id !== view.run_id
    || value.branch_id !== view.branch_id || value.saved_head_revision_id !== view.saved_head_revision_id
    || !digest(value.head_root) || typeof value.total_count !== 'number' || !Number.isSafeInteger(value.total_count)
    || !(value.next_before_revision_id === null || typeof value.next_before_revision_id === 'string') || !Array.isArray(value.saved_revisions)) {
    throw new Error('Saved history does not match the loaded career and Branch')
  }
  const rows = value.saved_revisions.map(row => {
    if (!record(row) || typeof row.revision_id !== 'string' || !digest(row.root) || typeof row.revision_branch_id !== 'string'
      || typeof row.sequence !== 'number' || !Number.isSafeInteger(row.sequence) || typeof row.kind !== 'string'
      || !(row.parent_revision_id === null || typeof row.parent_revision_id === 'string')
      || typeof row.is_shared_revision !== 'boolean' || row.is_branch_head !== (row.revision_id === view.saved_head_revision_id)
      || (row.is_branch_head && row.root !== value.head_root)) throw new Error('Saved history row is invalid')
    return row as ManagedSavedRow
  })
  if (!rows.length || rows.length > value.total_count
    || new Set(rows.map(row => row.revision_id)).size !== rows.length
    || rows.some((row, i) => i > 0 && row.parent_revision_id !== rows[i - 1].revision_id)
    || (before === undefined && !rows[rows.length - 1].is_branch_head)
    || (value.next_before_revision_id !== null && value.next_before_revision_id !== rows[0].revision_id)) {
    throw new Error('Saved history is incomplete or unordered')
  }
  return {saved_revisions: rows, next_before_revision_id:value.next_before_revision_id, total_count:value.total_count}
}

export async function inspectManagedSavedRevision(view: TourView, row: ManagedSavedRow, signal?: AbortSignal):
Promise<{season_index: number; week: number}> {
  const path = tourPath(view.run_id, view.branch_id) + '/saved-revisions/' + encodeURIComponent(row.revision_id)
  const {value} = await managedRequestWithHeaders(path, undefined, signal)
  if (!record(value) || value.schema_version !== 'gen2_saved_history_detail.v1' || value.run_id !== view.run_id
    || value.branch_id !== view.branch_id || value.revision_id !== row.revision_id || value.root !== row.root
    || value.parent_revision_id !== row.parent_revision_id || value.is_branch_head !== row.is_branch_head
    || !record(value.week) || typeof value.week.season_index !== 'number' || typeof value.week.week !== 'number'
    || !Number.isSafeInteger(value.week.season_index) || !Number.isSafeInteger(value.week.week)
    || value.week.season_index < 0 || value.week.week < 1) {
    throw new Error('Saved revision detail does not match its verified lineage')
  }
  return {season_index:value.week.season_index, week:value.week.week}
}
