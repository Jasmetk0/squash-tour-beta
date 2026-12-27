import type { TourCommand, TourPreview, TourSaveReceipt, TourView, TourWeek } from '../../api/calendarTour'

export type Scope = { runId: string; branchId: string; rankingOnly?: boolean }
export type Identity = {
  run_id: string
  branch_id: string
  snapshot: string
  saved_head_revision_id: string
  draft_version: number
  checkpoint_fingerprint: string
  tour_fingerprint: string
}

type Envelope<T> = Identity & {
  schema_version: 'gen2_admin_read.v2'
  verification: string
  complete_edition_history: boolean
  full_replay_performed: false
  data: T
}

export type Edition = { edition_id: string; name: string; week: TourWeek }
type WindowData = Pick<TourView, 'saved' | 'next_slot' | 'transition_blockers' | 'season_transition_blockers'> & {
  history_mode: 'parallel' | 'serial'
  cooperative_history?: boolean
  current_best_n?: number
  players: Array<TourView['players'][number] & { age: number }>
  leaders: Array<{ player_id: string; points: number; rank: number }>
  week: TourWeek
  live_editions: Array<Edition & { confirmed: boolean; has_result: boolean }>
  closed_edition_count: number
  pending_opening_entry?: {
    command_id: string
    command_data?: Record<string, unknown>
    supported: boolean
    operations: Record<string, string[]>
  }
}
export type Active = Envelope<WindowData>
export type Action = 'resolve-live-entry' | 'adopt-saved-draw' | 'next-slot' |
  'next-match' | 'confirm-result' | 'transition' | 'season-transition' | 'policy'
export type Command = Omit<TourCommand, 'action'> & { action: Action }
type Participant = {
  player_id: string; race_rank: number; race_points: number
  qualification_source: 'direct_entry' | 'race'; direct_entry_event_ids: string[]
}
type Selection = {
  schema_version: string; run_id: string; branch_id: string; finals_event_id: string
  participant_capacity: number; participants: Participant[]; race_snapshot_fingerprint: string
}
type Entry = {schema_version: string; draws: string[]; race: string
  component: { finals_participant_snapshots: { payload_json: string }[] }}
export type Preview = Omit<TourPreview, 'command'> & {
  command: Command
  impact: {entry?: Entry; ranking_fingerprint?: string; amendment?: unknown}
}

export function selection(review: Preview) {
  const entry = review.impact.entry
  if (entry?.schema_version !== 'fax_finals_week.v1') return
  const rows = entry.component.finals_participant_snapshots
  if (rows.length !== 1) throw Error('Wrong Finals selection count')
  const field: Selection = JSON.parse(rows[0].payload_json)
  checkScope(field, {runId: review.run_id, branchId: review.branch_id})
  if (field.schema_version !== 'world_tour_finals_participant_selection_snapshot.v1' ||
    entry.draws.length !== 1 || field.finals_event_id !== entry.draws[0] ||
    field.race_snapshot_fingerprint !== entry.race ||
    field.participants.length !== field.participant_capacity ||
    !field.participants.every(p => p.player_id && Array.isArray(p.direct_entry_event_ids)))
    throw Error('Inconsistent Finals selection')
  return field
}

const digest = /^[a-f0-9]{64}$/

function branchPath(scope: Scope) {
  const valid = (value: string) => /^[a-zA-Z0-9._-]{1,128}$/.test(value) && !['.', '..'].includes(value)
  if (!valid(scope.runId) || !valid(scope.branchId)) throw Error('Invalid Gen II Run or Branch')
  return '/admin/runs/' + scope.runId + '/branches/' + scope.branchId
}
export function checkScope(view: Pick<Identity, 'run_id' | 'branch_id'>, expected: Scope) {
  if (view.run_id !== expected.runId || view.branch_id !== expected.branchId) throw Error('Foreign Gen II state')
}
export function requireCurrent(view: Identity, expected: Identity) {
  for (const key of ['snapshot','saved_head_revision_id','draft_version','checkpoint_fingerprint',
    'tour_fingerprint','run_id','branch_id'] as const) {
    if (view[key] !== expected[key]) throw Error('Stale Gen II state')
  }
}
export class ReadUnavailable extends Error {}

async function request(path: string, signal: AbortSignal, payload?: unknown, token?: string) {
  const failed = (reason: unknown): never => {
    if (payload === undefined && reason instanceof TypeError) throw new ReadUnavailable(String(reason))
    throw reason
  }
  const response = await fetch(path, {
    signal: typeof AbortSignal.any === 'function' ? AbortSignal.any([signal, AbortSignal.timeout(120000)]) : signal,
    mode: 'same-origin', cache: 'no-store', credentials: 'omit', redirect: 'error',
    method: payload === undefined ? 'GET' : 'POST',
    headers: payload === undefined ? {} : { 'Content-Type': 'application/json', 'X-Gen2-Snapshot': token! },
    body: JSON.stringify(payload)
  }).catch(failed)
  if (!response.ok) {
    if (payload === undefined && response.status >= 500) throw new ReadUnavailable('HTTP ' + response.status)
    const body = await response.json().catch(() => null)
    throw Error('Gen II HTTP ' + response.status + ' ' + (body?.detail?.message ?? ''))
  }
  return response.json().catch(failed)
}
export function checkRead<T>(view: Envelope<T>, scope: Scope, verification: string) {
  checkScope(view, scope)
  if (view.schema_version !== 'gen2_admin_read.v2' || view.verification !== verification ||
    view.complete_edition_history !== (verification === 'all_edition_evidence') ||
    view.full_replay_performed !== false || !view.saved_head_revision_id ||
    !Number.isSafeInteger(view.draft_version) || view.draft_version < 0 ||
    ![view.snapshot, view.checkpoint_fingerprint, view.tour_fingerprint].every(s => digest.test(s))) {
    throw Error('Invalid Gen II verification')
  }
  return view.data
}
export async function active(scope: Scope, signal: AbortSignal): Promise<Active> {
  const path = scope.rankingOnly ? '/calendar-tour/ranking-policy/window' : '/calendar-tour/v2/active'
  const view: Active = await request(branchPath(scope) + path, signal)
  const data = checkRead(view, scope, 'active_window_only')
  if (!['serial','parallel'].includes(data.history_mode) || typeof data.saved !== 'boolean' ||
    !data.week || !Number.isInteger(data.closed_edition_count) || data.closed_edition_count < 0 ||
    ![data.leaders, data.players, data.live_editions, data.transition_blockers,
      data.season_transition_blockers].every(Array.isArray)) throw Error('Invalid active window')
  return view
}
export async function read<T>(scope: Scope, current: Active, path: string, verification: string,
  signal: AbortSignal, params: Record<string, string> = {}) {
  const query = new URLSearchParams({ ...params, snapshot: current.snapshot })
  const view: Envelope<T> = await request(branchPath(scope) + '/calendar-tour/v2/' + path + '?' + query, signal)
  requireCurrent(view, current)
  return checkRead(view, scope, verification)
}
export async function adoption(scope: Scope, current: Active, eventId: string, signal: AbortSignal) {
  const query = new URLSearchParams({expected_revision_id: current.saved_head_revision_id})
  const path = branchPath(scope) + '/packages/fax-opening/adoptions?' + query
  const items: Record<string, unknown>[] = await request(path, signal)
  const candidates = items.filter(item => item.event_id === eventId)
  if (candidates.length !== 1) throw Error('Missing or ambiguous Saved Draw')
  return candidates[0]
}
export function post(scope: Scope, current: Active, action: string, payload: unknown, signal: AbortSignal) {
  return request(branchPath(scope) + '/calendar-tour/' + action, signal, payload, current.snapshot)
}
function jsonObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

// Compare decoded protocol values. JSON object order has no meaning, but list order does.
export function sameJson(left: unknown, right: unknown): boolean {
  if (left === right) return true
  if (Array.isArray(left)) {
    return Array.isArray(right) && left.length === right.length
      && left.every((item, index) => sameJson(item, right[index]))
  }
  if (!jsonObject(left) || !jsonObject(right)) return false
  const keys = Object.keys(left)
  return keys.length === Object.keys(right).length && keys.every(key =>
    Object.prototype.hasOwnProperty.call(right, key) && sameJson(left[key], right[key]))
}

export async function preview(scope: Scope, current: Active, command: Command, signal: AbortSignal) {
  const result: Preview = await post(scope, current, 'preview', command, signal)
  checkScope(result, scope)
  const same = (Object.keys(command) as (keyof Command)[]).every(key =>
    sameJson(result.command[key], command[key]))
  if (!same || result.schema_version !== 'calendar_tour_command_preview.v1' ||
    !digest.test(result.preview_fingerprint) || !result.impact) throw Error('Unexpected Preview')
  selection(result)
  return result
}
export async function execute(scope: Scope, current: Active, reviewed: Preview, signal: AbortSignal) {
  const result = await post(scope, current, 'execute', {
    command: reviewed.command, expected_preview_fingerprint: reviewed.preview_fingerprint,
    explicit_confirmation: true
  }, signal)
  if (result.command_id !== reviewed.command.command_id || result.action !== reviewed.command.action)
    throw Error('Unexpected Execute receipt')
  if (reviewed.command.action === 'policy' && (!jsonObject(reviewed.impact.amendment)
    || !sameJson(result.amendment, reviewed.impact.amendment))) {
    throw Error('Best N receipt differs from the confirmed amendment')
  }
  const next = await active(scope, signal)
  if (next.data.saved || next.saved_head_revision_id !== current.saved_head_revision_id ||
    next.draft_version !== current.draft_version + 1 || next.snapshot === current.snapshot)
    throw Error('Unexpected Working Draft')
  return next
}
export async function save(scope: Scope, current: Active, signal: AbortSignal) {
  const receipt: TourSaveReceipt = await post(scope, current, 'save', {
    expected_draft_version: current.draft_version, expected_calendar_tour_fingerprint: current.tour_fingerprint
  }, signal)
  checkScope(receipt, scope)
  checkScope(receipt.saved_revision, scope)
  const next = await active(scope, signal)
  const draft = receipt.working_draft
  if (receipt.schema_version !== 'calendar_tour_save_receipt.v1' ||
    !next.data.saved || next.snapshot === current.snapshot ||
    next.saved_head_revision_id === current.saved_head_revision_id ||
    next.saved_head_revision_id !== receipt.saved_revision.revision_id ||
    draft?.base_saved_revision_id !== next.saved_head_revision_id ||
    draft.status !== 'clean' || draft.change_count !== 0 || draft.draft_version !== next.draft_version)
    throw Error('Unexpected Save receipt')
  return next
}
