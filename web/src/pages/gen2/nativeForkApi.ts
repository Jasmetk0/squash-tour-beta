import { validateTourPreview, validateTourView, type TourCommand, type TourPreview, type TourView } from '../../api/calendarTour'
import { validSavedPlayerCareer, type SavedPlayerCareer } from '../../api/savedPlayerCareer'

export const nativeForkPage = '/internal-gen2/native-fork'
export type NativeScope = { runId: string; branchId: string }
const id = (v: string) => /^[A-Za-z0-9._-]{1,128}$/.test(v) && !['.', '..'].includes(v)
const digest = /^[a-f0-9]{64}$/

export function nativeScope(): NativeScope | undefined {
  const q = new URLSearchParams(window.location.search)
  const runId = q.get('run'), branchId = q.get('branch')
  if (window.location.hostname !== '127.0.0.1' || window.location.protocol !== 'http:'
    || window.location.pathname !== nativeForkPage || !runId || !branchId || !id(runId) || !id(branchId)
    || q.getAll('run').length !== 1 || q.getAll('branch').length !== 1
    || [...q.keys()].some(k => k !== 'run' && k !== 'branch')) return
  return {runId, branchId}
}

type Inspection = TourView & {
  state: NonNullable<TourView['state']>
  checkpoint_fingerprint: string
  tour_fingerprint: string
}
export type NativePosition = {
  schema_version: 'gen2_native_fork_browser_inspection.v1'
  run_id: string; branch_id: string; snapshot: string; saved_root: string; draft_link: string
  supported_actions: string[]; inspection: Inspection
}

function path(scope: NativeScope) {
  if (!id(scope.runId) || !id(scope.branchId)) throw Error('Invalid scoped identity')
  return '/admin/runs/' + scope.runId + '/branches/' + scope.branchId + '/calendar-tour/native-fork'
}
function scopeMatches(value: {run_id: string; branch_id: string}, scope: NativeScope) {
  return value.run_id === scope.runId && value.branch_id === scope.branchId
}
export function checkPosition(value: NativePosition, scope: NativeScope): NativePosition {
  if (!value || value.schema_version !== 'gen2_native_fork_browser_inspection.v1'
    || !scopeMatches(value, scope) || ![value.snapshot, value.saved_root, value.draft_link].every(s => typeof s === 'string' && digest.test(s))
    || !Array.isArray(value.supported_actions) || !value.supported_actions.every(s => typeof s === 'string'))
    throw Error('Invalid native fork position')
  const view = validateTourView(value.inspection, scope.runId, scope.branchId)
  if (!view.state || typeof view.saved !== 'boolean' || view.saved !== (value.draft_link === '0'.repeat(64))
    || !Number.isSafeInteger(view.draft_version) || view.draft_version < 0
    || !view.checkpoint_fingerprint || !digest.test(view.checkpoint_fingerprint)
    || !view.tour_fingerprint || !digest.test(view.tour_fingerprint)) throw Error('Invalid verified inspection')
  return value
}

async function request(url: string, capability: string, signal: AbortSignal, payload?: unknown, snapshot?: string) {
  if (!digest.test(capability)) throw Error('A local hexadecimal Admin capability is required')
  if (payload !== undefined && (!snapshot || !digest.test(snapshot))) throw Error('A reviewed snapshot is required')
  const response = await fetch(url, {
    signal: typeof AbortSignal.any === 'function' ? AbortSignal.any([signal, AbortSignal.timeout(120000)]) : signal,
    mode: 'same-origin', cache: 'no-store', credentials: 'omit', redirect: 'error',
    method: payload === undefined ? 'GET' : 'POST',
    headers: payload === undefined ? {Authorization: 'Bearer ' + capability}
      : {Authorization: 'Bearer ' + capability, 'Content-Type': 'application/json', 'X-Gen2-Snapshot': snapshot!},
    body: payload === undefined ? undefined : JSON.stringify(payload)
  })
  // Do not surface raw server diagnostics or secrets in this local shell.
  if (!response.ok) throw Error('Native fork HTTP ' + response.status)
  return response.json()
}
export async function inspectFork(scope: NativeScope, capability: string, signal: AbortSignal) {
  return checkPosition(await request(path(scope) + '/browser-inspection', capability, signal), scope)
}
export async function reviewFork(scope: NativeScope, capability: string, current: NativePosition, command: TourCommand, signal: AbortSignal) {
  if (!current.supported_actions.includes(command.action)) throw Error('Action outside scoped pilot')
  const result: TourPreview = await request(path(scope) + '/preview', capability, signal, command, current.snapshot)
  return validateTourPreview(result, command, scope.runId, scope.branchId)
}
export async function executeFork(scope: NativeScope, capability: string, current: NativePosition, review: TourPreview, signal: AbortSignal) {
  const receipt = await request(path(scope) + '/execute', capability, signal, {
    command: review.command, expected_preview_fingerprint: review.preview_fingerprint, explicit_confirmation: true
  }, current.snapshot)
  if (receipt.command_id !== review.command.command_id || receipt.action !== review.command.action)
    throw Error('Unexpected native Execute receipt')
  const next = await inspectFork(scope, capability, signal)
  if (next.inspection.saved || next.inspection.saved_head_revision_id !== current.inspection.saved_head_revision_id
    || next.saved_root !== current.saved_root || next.inspection.draft_version !== current.inspection.draft_version + 1
    || next.snapshot === current.snapshot || next.draft_link === current.draft_link)
    throw Error('Unexpected native Working Draft; inspect again')
  return next
}
export async function saveFork(scope: NativeScope, capability: string, current: NativePosition, signal: AbortSignal) {
  if (current.inspection.saved) throw Error('Nothing to Save')
  const receipt = await request(path(scope) + '/save', capability, signal, {
    expected_draft_version: current.inspection.draft_version,
    expected_calendar_tour_fingerprint: current.inspection.tour_fingerprint
  }, current.snapshot)
  if (receipt.schema_version !== 'gen2_native_fork_save_receipt.v1' || !scopeMatches(receipt, scope)
    || !digest.test(receipt.snapshot) || !receipt.report?.saved
    || receipt.report.saved_head === current.inspection.saved_head_revision_id
    || receipt.report.saved_root === current.saved_root) throw Error('Unexpected native Save receipt')
  const next = await inspectFork(scope, capability, signal)
  if (!next.inspection.saved || next.snapshot !== receipt.snapshot
    || next.inspection.saved_head_revision_id !== receipt.report.saved_head || next.saved_root !== receipt.report.saved_root
    || next.inspection.draft_version !== receipt.report.draft_version || next.draft_link !== receipt.report.draft_link
    || next.inspection.checkpoint_fingerprint !== receipt.report.checkpoint_fingerprint
    || next.inspection.tour_fingerprint !== receipt.report.tour_fingerprint
    || next.snapshot === current.snapshot || next.inspection.draft_version !== current.inspection.draft_version + 1)
    throw Error('Unexpected native Saved position; inspect again')
  return next
}
export async function readForkCareer(scope: NativeScope, capability: string, current: NativePosition, playerId: string, signal: AbortSignal) {
  if (!playerId) throw Error('Select a player')
  const career: SavedPlayerCareer = await request(path(scope) + '/players/' + encodeURIComponent(playerId) + '/career', capability, signal)
  if (!validSavedPlayerCareer(career, {...scope, savedHead: current.inspection.saved_head_revision_id, playerId}))
    throw Error('Saved career does not belong to this position')
  return career
}
