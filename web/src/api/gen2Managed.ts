/** The opt-in managed Admin talks only to its own loopback origin.
 * Do not use the stock API base (or fall back to stock when this surface fails).
 */
const root = '/admin/gen2'
export const managedPage = root
export const managedBranchPage = (run: string, branch: string) =>
  `${managedPage}/${encodeURIComponent(run)}/${encodeURIComponent(branch)}`
export const managedBranchApi = (run: string, branch: string) =>
  `${root}/runs/${encodeURIComponent(run)}/branches/${encodeURIComponent(branch)}`

export type ManualProfile = { id: string; label: string; kind: 'manual' }
export type TourProfile = { id: string; label: string; kind: 'tour'; edition_id: string; entry_count: number; adoption_schema: string }
export type ManagedProfile = ManualProfile | TourProfile
export type ManagedCapability = { enabled: true; profiles: ManagedProfile[] }
export type ManagedRun = {
  run_id: string; branch_id: string | null; display_name: string; profile_id: string; status: 'ready' | 'creating'
}
export type CreateIntent = { display_name: string; profile_id: string }
export type CreateReview = CreateIntent & { preview_fingerprint: string }
export type CreateConfirm = CreateReview & { command_id: string }

class ManagedResponseError extends Error {
  constructor(readonly status: number, message: string) { super(message) }
}

export function record(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

const text = (value: unknown): value is string => typeof value === 'string' && value.trim().length > 0
const identity = (value: unknown): value is string =>
  typeof value === 'string' && /^[a-zA-Z0-9._-]{1,128}$/.test(value) && value !== '.' && value !== '..'
const integer = (value: unknown): value is number => Number.isSafeInteger(value)
export const digest = (value: unknown): value is string => typeof value === 'string' && /^[0-9a-f]{64}$/.test(value)

export async function managedRequestWithHeaders(path: string, body?: unknown, signal?: AbortSignal, snapshot?: string):
Promise<{ value: unknown; snapshot: string | null }> {
  const relative = new URL(path, window.location.origin)
  if (relative.origin !== window.location.origin || !relative.pathname.startsWith(root + '/')) {
    throw new Error('Invalid Gen II request scope')
  }
  const response = await fetch(relative.pathname + relative.search, {
    method: body === undefined ? 'GET' : 'POST',
    headers: body === undefined ? { Accept: 'application/json' } :
      { Accept: 'application/json', 'Content-Type': 'application/json', 'X-Squash-Gen2-Intent': 'managed-v1',
        ...(snapshot ? { 'X-Gen2-Managed-Snapshot': snapshot } : {}) },
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: 'no-store', credentials: 'same-origin', redirect: 'error', signal,
  })
  if (!response.ok) {
    let details: unknown
    try { details = await response.json() } catch { /* do not display a non-API document */ }
    const detail = record(details) && typeof details.detail === 'string' ? details.detail.slice(0, 360) : ''
    throw new ManagedResponseError(response.status, detail || `Gen II request failed (${response.status})`)
  }
  if (!response.headers.get('Content-Type')?.toLowerCase().includes('application/json')) {
    throw new Error('Invalid Gen II response type')
  }
  return { value: await response.json(), snapshot: response.headers.get('X-Gen2-Managed-Snapshot') }
}

export async function managedRequest(path: string, body?: unknown, signal?: AbortSignal): Promise<unknown> {
  return (await managedRequestWithHeaders(path, body, signal)).value
}

export const managedCapabilityKey = ['managed-gen2-capability'] as const
export const managedRunsKey = ['managed-gen2-runs'] as const
export const managedPendingKey = ['managed-gen2-pending-creation'] as const

export async function managedCapability(signal?: AbortSignal): Promise<ManagedCapability | null> {
  try {
    const value = await managedRequest(root + '/capabilities', undefined, signal)
    if (!record(value) || value.enabled !== true || !Array.isArray(value.profiles)) return null
    const profiles: ManagedProfile[] = value.profiles.map((profile: unknown) => {
      if (!record(profile) || !identity(profile.id) || !text(profile.label)
        || (profile.kind !== 'manual' && profile.kind !== 'tour')) throw new Error('Invalid Gen II configuration')
      if (profile.kind === 'manual') return { id: profile.id, label: profile.label, kind: 'manual' }
      if (!identity(profile.edition_id) || !integer(profile.entry_count) || profile.entry_count < 2
        || !identity(profile.adoption_schema)) throw new Error('Invalid Gen II tournament configuration')
      return { id: profile.id, label: profile.label, kind: 'tour', edition_id: profile.edition_id,
        entry_count: profile.entry_count, adoption_schema: profile.adoption_schema }
    })
    if (!profiles.length || new Set(profiles.map(item => item.id)).size !== profiles.length) return null
    return { enabled: true, profiles }
  } catch (error) {
    if (error instanceof ManagedResponseError && error.status === 404) return null
    throw error
  }
}

function managedRun(value: unknown): ManagedRun {
  if (!record(value) || !identity(value.run_id) || !text(value.display_name) || !identity(value.profile_id)
    || !(value.status === undefined || value.status === 'ready' || value.status === 'creating')
    || !(value.status === 'creating' ? value.branch_id === null : identity(value.branch_id))) {
    throw new Error('Invalid Gen II career identity')
  }
  return { run_id: value.run_id, branch_id: value.branch_id as string | null, display_name: value.display_name,
    profile_id: value.profile_id, status: value.status === 'creating' ? 'creating' : 'ready' }
}

export async function listManagedRuns(signal?: AbortSignal): Promise<ManagedRun[]> {
  const value = await managedRequest(root + '/runs', undefined, signal)
  if (!record(value) || !Array.isArray(value.runs)) throw new Error('Invalid Gen II career list')
  const runs = value.runs.map(managedRun)
  if (new Set(runs.map(run => run.run_id)).size !== runs.length) throw new Error('Duplicate Gen II career identity')
  return runs
}

const reservationId = (value: unknown): value is string =>
  typeof value === 'string' && /^[A-Za-z0-9_-]{1,128}$/.test(value)

export function readManagedCreateConfirmation(value: unknown): CreateConfirm {
  if (!record(value) || Object.keys(value).length !== 4
    || !text(value.display_name) || value.display_name.trim() !== value.display_name || value.display_name.length > 256
    || !identity(value.profile_id) || value.profile_id.length > 64
    || !reservationId(value.command_id) || !digest(value.preview_fingerprint)) {
    throw new Error('Invalid Gen II creation reservation')
  }
  return {display_name:value.display_name, profile_id:value.profile_id,
    command_id:value.command_id, preview_fingerprint:value.preview_fingerprint}
}

export async function listManagedPending(signal?: AbortSignal): Promise<CreateConfirm[]> {
  const value = await managedRequest(root + '/runs/pending', undefined, signal)
  if (!record(value) || !Array.isArray(value.pending)) throw new Error('Invalid Gen II pending creation list')
  const rows = value.pending.map(readManagedCreateConfirmation)
  if (new Set(rows.map(item => item.command_id)).size !== rows.length
    || new Set(rows.map(item => item.display_name)).size !== rows.length) throw new Error('Duplicate Gen II creation reservation')
  return rows
}

export async function previewManagedRun(intent: CreateIntent, signal?: AbortSignal): Promise<CreateReview> {
  const value = await managedRequest(root + '/runs/preview', intent, signal)
  if (!record(value) || value.display_name !== intent.display_name || value.profile_id !== intent.profile_id
    || !digest(value.preview_fingerprint)) throw new Error('Gen II creation preview differs from the requested career')
  return { ...intent, preview_fingerprint: value.preview_fingerprint }
}

export async function confirmManagedRun(confirm: CreateConfirm, signal?: AbortSignal): Promise<ManagedRun> {
  const run = managedRun(await managedRequest(root + '/runs/confirm', confirm, signal))
  if (run.display_name !== confirm.display_name || run.profile_id !== confirm.profile_id
    || run.status !== 'ready' || !run.branch_id) throw new Error('Gen II creation response differs from the reviewed career')
  return run
}

export async function cancelManagedRunReservation(commandId: string, signal?: AbortSignal): Promise<void> {
  if (!reservationId(commandId)) throw new Error('Invalid Gen II creation command identity')
  const value = await managedRequest(root + '/runs/reservations/' + encodeURIComponent(commandId) + '/cancel', {}, signal)
  if (!record(value) || value.status !== 'cancelled') throw new Error('Gen II cancellation was not confirmed')
}

export type ManualPlayer = { player_id: string; name: string; country_code: string }
type ManualRally = { rally_index: number; set_number: number; winner_player_id: string | null;
  official_resolution: string; elapsed_seconds: number; score_after: { points_a: number; points_b: number } }
type ManualGame = { set_number: number; winner_player_id: string; loser_player_id: string; winner_games: number; loser_games: number }
export type ManualResult = { match_id: string; player_a_id: string; player_b_id: string;
  winner_player_id: string; loser_player_id: string; sets_won: Record<string, number>;
  sets: ManualGame[]; rally_log: { events: ManualRally[] } }
type ManualState = { players: ManualPlayer[]; match: { result: ManualResult } | null }
export type ManualView = {
  run_id: string; branch_id: string; display_name: string; saved_head_revision_id: string; saved_head_root: string;
  draft_version: number; draft_fingerprint: string; saved: ManualState; draft: ManualState
}
type ManualPosition = { expected_saved_head: string; expected_draft_version: number; expected_draft_fingerprint: string }
type ManualAction = 'add-player' | 'simulate'
export type ManualCommand = ManualPosition & { action: ManualAction; command_id: string; data: Record<string, unknown> }
export type ManualReview = { command: ManualCommand; preview_fingerprint: string; proposed_draft_fingerprint: string }

function validManualResult(value: unknown, players: ManualPlayer[]): value is ManualResult {
  const ids = new Set(players.map(player => player.player_id))
  const participant = (id: unknown): id is string => typeof id === 'string' && ids.has(id)
  const quantity = (n: unknown) => integer(n) && n >= 0
  return record(value) && text(value.match_id) && ids.size === 2
    && participant(value.player_a_id) && participant(value.player_b_id) && value.player_a_id !== value.player_b_id
    && participant(value.winner_player_id) && participant(value.loser_player_id) && value.winner_player_id !== value.loser_player_id
    && record(value.sets_won) && quantity(value.sets_won[value.player_a_id]) && quantity(value.sets_won[value.player_b_id])
    && Array.isArray(value.sets) && value.sets.length > 0 && value.sets.every(game =>
      record(game) && integer(game.set_number) && game.set_number > 0
      && participant(game.winner_player_id) && participant(game.loser_player_id) && game.winner_player_id !== game.loser_player_id
      && quantity(game.winner_games) && quantity(game.loser_games))
    && record(value.rally_log) && Array.isArray(value.rally_log.events) && value.rally_log.events.length > 0
    && value.rally_log.events.every((event, index) => record(event) && event.rally_index === index + 1
      && integer(event.set_number) && event.set_number > 0 && (event.winner_player_id === null || participant(event.winner_player_id))
      && text(event.official_resolution) && typeof event.elapsed_seconds === 'number' && Number.isFinite(event.elapsed_seconds)
      && event.elapsed_seconds > 0 && record(event.score_after) && quantity(event.score_after.points_a) && quantity(event.score_after.points_b))
}

function validManualState(value: unknown): value is ManualState {
  return record(value) && Array.isArray(value.players) && value.players.length <= 2
    && value.players.every(player => record(player) && identity(player.player_id) && text(player.name) && text(player.country_code))
    && new Set(value.players.map(player => player.player_id)).size === value.players.length
    && (value.match === null || (record(value.match) && validManualResult(value.match.result, value.players)))
}

function manualView(value: unknown, run: string, branch: string): ManualView {
  if (!record(value) || value.run_id !== run || value.branch_id !== branch || !text(value.display_name)
    || !identity(value.saved_head_revision_id) || !digest(value.saved_head_root) || !digest(value.draft_fingerprint)
    || !integer(value.draft_version) || value.draft_version < 0 || !validManualState(value.saved) || !validManualState(value.draft)) {
    throw new Error('Gen II manual view is invalid or belongs to a different career')
  }
  return value as ManualView
}

const manualPath = (run: string, branch: string) => managedBranchApi(run, branch) + '/standalone-match'
function manualPosition(view: ManualView): ManualPosition {
  return { expected_saved_head: view.saved_head_revision_id, expected_draft_version: view.draft_version,
    expected_draft_fingerprint: view.draft_fingerprint }
}

export async function inspectManagedManual(run: string, branch: string, signal?: AbortSignal): Promise<ManualView> {
  return manualView(await managedRequest(manualPath(run, branch), undefined, signal), run, branch)
}
export async function previewManagedManual(view: ManualView, action: ManualAction, commandId: string,
  data: Record<string, unknown>, signal?: AbortSignal): Promise<ManualReview> {
  const command: ManualCommand = { ...manualPosition(view), command_id: commandId, action, data }
  const value = await managedRequest(manualPath(view.run_id, view.branch_id) + '/preview', command, signal)
  if (!record(value) || !digest(value.preview_fingerprint) || !digest(value.proposed_draft_fingerprint)) {
    throw new Error('Gen II manual review lacks a matching proof')
  }
  return { command, preview_fingerprint: value.preview_fingerprint, proposed_draft_fingerprint: value.proposed_draft_fingerprint }
}
export async function executeManagedManual(view: ManualView, review: ManualReview, signal?: AbortSignal): Promise<ManualView> {
  const { command, preview_fingerprint, proposed_draft_fingerprint } = review
  const receipt = await managedRequest(manualPath(view.run_id, view.branch_id) + '/execute',
    { command, preview_fingerprint, explicit_confirmation: true }, signal)
  if (!record(receipt) || receipt.action !== command.action || receipt.command_id !== command.command_id
    || receipt.saved_head_revision_id !== command.expected_saved_head
    || receipt.draft_version !== command.expected_draft_version + 1
    || receipt.preview_fingerprint !== preview_fingerprint || receipt.draft_fingerprint !== proposed_draft_fingerprint) {
    throw new Error('Gen II manual execution could not be verified; reload before continuing')
  }
  const latest = await inspectManagedManual(view.run_id, view.branch_id, signal)
  if (latest.saved_head_revision_id !== command.expected_saved_head || latest.draft_version !== receipt.draft_version
    || latest.draft_fingerprint !== proposed_draft_fingerprint) {
    throw new Error('The active Gen II view changed after execution; reload before continuing')
  }
  return latest
}
export async function saveManagedManual(view: ManualView, signal?: AbortSignal): Promise<ManualView> {
  const saved = manualView(await managedRequest(manualPath(view.run_id, view.branch_id) + '/save', manualPosition(view), signal),
    view.run_id, view.branch_id)
  if (saved.saved_head_revision_id === view.saved_head_revision_id || saved.draft_version !== 0
    || saved.draft_fingerprint !== view.draft_fingerprint) throw new Error('Gen II Save could not be verified; reload')
  return saved
}
