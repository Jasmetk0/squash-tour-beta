import {readW52Review, type W52Review} from './gen2W52Review'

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
type CampaignMember = {edition_id:string; label:string; entry_count:number; adoption_schema:string; qualification_week:number; main_week:number}
type CampaignWindow = {template:string; review_week:number; season_index:number; editions:CampaignMember[]}
type PortfolioEdition = {edition_id:string; label:string}
export type TourProfile = { id: string; label: string; kind: 'tour'; edition_id: string; entry_count: number;
  adoption_schema: string; campaign?:CampaignWindow[]; auto_entry?:true; entryPortfolio?:PortfolioEdition[]; w52Review?:W52Review[] }

export type PortableArchivesCapability = {
  full_run: boolean
  custom_branches: boolean
  compact_snapshot: boolean
  independent_copy?: boolean
  streaming?: boolean
  jobs?: boolean
}
export type ManagedProfile = ManualProfile | TourProfile
export type ManagedCapability = {
  enabled: true
  profiles: ManagedProfile[]
  manual_history?: boolean
  calendar_authoring?: boolean
  tour_opening_status?: boolean
  portable_archives?: PortableArchivesCapability
}
export const IMPORTED_NATIVE_PROFILE_ID = 'imported-native-v1'
export const IMPORTED_MANUAL_PROFILE_ID = 'imported-manual-v1'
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

/** Editions of server-owned profiles: small synthetic fixtures or the reviewed FAX reference season. */
export const ownedEditionId = (value: unknown): value is string => typeof value === 'string'
  && /^(?:synthetic-[a-z0-9][a-z0-9-]{0,62}|FAX-V03-[A-Z0-9]{2,16})$/.test(value)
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
    const payload = record(details) ? details.detail : undefined
    const detail = (typeof payload === 'string' ? payload
      : record(payload) && typeof payload.message === 'string' ? payload.message : '').slice(0, 360)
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

export const atpSeasonId = 'synthetic-w52-atp-two-seasons-v1'
export const chronologicalSeasonId = 'synthetic-w52-atp-two-seasons-chronological-v1'
const chronologicalSource = '06338953e9ffcf1b40f263d6e1973e108953a22560e4224fcc9edf2e031696d4'
const atpSource = '6daba78f03543e241799c58c0058cf25df75461c30cabf286620c6213f667b77'
const atpEditions = [0, 1].flatMap(s => [
  `synthetic-large-${s}-1`, `synthetic-padded-${s}`, ...[2, 3, 4].map(n => `synthetic-large-${s}-${n}`),
])

export function isW52Season(id: unknown): boolean {
  return id === atpSeasonId || id === chronologicalSeasonId
}

function verifiedSeason(id: unknown, source: unknown): boolean {
  return (id === atpSeasonId && source === atpSource)
    || (id === chronologicalSeasonId && source === chronologicalSource)
}

export type ImportedW52 = {status: 'ready'; profileId: typeof chronologicalSeasonId} | 'ready' | 'saved_ancestry_required' | 'unreviewed_generation'

/** The live Admin has checked the original sporting owner and the Saved root.
 * The archive name, catalogue key and individual Edition IDs are insufficient. */
export function readImportedW52(value: unknown, calendar: unknown, members?: string[]): ImportedW52 | undefined {
  if (value === undefined) return
  if (!record(value) || value.schema_version !== 'managed_w52_binding.v1'
    || !verifiedSeason(value.profile_id, value.source_fingerprint)
    || (value.status !== 'ready' && value.status !== 'saved_ancestry_required' && value.status !== 'unreviewed_generation')
    || !record(calendar) || calendar.schema_version !== 'run_calendar.v1' || calendar.weeks_per_year !== 52
    || calendar.season_start_year_week !== 1 || calendar.start_year !== 2030 || calendar.season_count !== 3
    || !members || members.some(id => !atpEditions.includes(id))) {
    throw new Error('Imported W52 provenance differs from the reviewed portfolio')
  }
  if (value.status === 'ready' && value.profile_id === chronologicalSeasonId) {
    return {status: 'ready', profileId: chronologicalSeasonId}
  }
  return value.status
}

export function readW52Season(value: unknown): TourProfile {
  if (!record(value) || !verifiedSeason(value.id, value.source_fingerprint)) {
    throw new Error('Unrecognized synthetic W52 revision')
  }
  const profile = readManagedProfile(value)
  if (profile.kind !== 'tour' || profile.entryPortfolio?.length !== atpEditions.length
    || profile.entryPortfolio.some((item, index) => item.edition_id !== atpEditions[index])) {
    throw new Error('Inconsistent synthetic W52 calendar')
  }
  if (!Array.isArray(value.edition_portfolio)) throw new Error('Missing W52 portfolio')
  const rows = readW52Review(value.edition_portfolio, profile.entryPortfolio.map(item => item.label))
  return rows ? {...profile, w52Review: rows} : profile
}

async function optionalW52Season(id: string, signal?: AbortSignal): Promise<TourProfile | undefined> {
  try {
    const profile = readW52Season(await managedRequest(root + '/profiles/' + id, undefined, signal))
    return profile.id === id ? profile : undefined
  } catch (error) {
    // A missing or unverified optional recipe must not lock users out of
    // unrelated careers. Preserve request cancellation for the caller.
    if (signal?.aborted) throw error
    return undefined
  }
}

async function creationProfiles(catalogue: unknown[], chronological: unknown, signal?: AbortSignal): Promise<ManagedProfile[]> {
  // W52 is opt-in and must only be read from its pinned endpoint. Quarantine
  // a misplaced catalogue entry without hiding unrelated careers or imports.
  const misplaced = catalogue.flatMap(item => record(item) && isW52Season(item.id) ? [item.id] : [])
  if (new Set(misplaced).size !== misplaced.length) return []
  const ordinary = catalogue.filter(item => !record(item) || !isW52Season(item.id))
  const profiles = ordinary.map(readManagedProfile)
  if (!profiles.length || ordinary.length !== catalogue.length) return profiles
  // Probe only servers that already expose automatic multi-edition Entry.
  if (!profiles.some(item => item.kind === 'tour' && item.entryPortfolio)) return profiles
  const keys = chronological === chronologicalSeasonId ? [atpSeasonId, chronologicalSeasonId] : [atpSeasonId]
  const seasons = await Promise.all(keys.map(id => optionalW52Season(id, signal)))
  return [...profiles, ...seasons.filter((season): season is TourProfile => Boolean(season))]
}

function readManagedProfile(profile: unknown): ManagedProfile {
  if (!record(profile) || !identity(profile.id) || !text(profile.label)
    || (profile.kind !== 'manual' && profile.kind !== 'tour')) throw new Error('Invalid Gen II configuration')
  if (profile.kind === 'manual') return { id: profile.id, label: profile.label, kind: 'manual' }
  if (profile.auto_entry !== undefined) {
    if (profile.auto_entry !== true || !identity(profile.edition_id) || profile.campaign !== undefined
      || !digest(profile.source_fingerprint)) throw new Error('Invalid Gen II automatic Entry configuration')
    let entryPortfolio: PortfolioEdition[] | undefined
    if (profile.entry_portfolio !== undefined || profile.edition_portfolio !== undefined) {
      if (profile.entry_portfolio !== true || profile.edition_id !== 'entry-portfolio'
        || !Array.isArray(profile.edition_portfolio) || profile.edition_portfolio.length < 2) {
        throw new Error('Invalid Gen II Entry portfolio')
      }
      const ids = new Set<string>()
      entryPortfolio = profile.edition_portfolio.map((member:unknown) => {
        if (!record(member) || !ownedEditionId(member.edition_id)
          || ids.has(member.edition_id) || !text(member.label)) throw new Error('Invalid owned Entry portfolio Edition')
        ids.add(member.edition_id)
        return {edition_id:member.edition_id,label:member.label}
      })
    }
    // No browser-defined eligibility or manual entrant selection.
    return {id: profile.id, label: profile.label, kind: 'tour', edition_id: profile.edition_id,
      entry_count: 0, adoption_schema: 'native_qmain_auto_entry.v1', auto_entry: true,
      ...(entryPortfolio ? {entryPortfolio} : {})}
  }
  if (profile.campaign !== undefined) {
    if (!Array.isArray(profile.campaign) || profile.campaign.length < 2 || profile.campaign.length > 12
      || !digest(profile.source_fingerprint)) throw new Error('Invalid Gen II campaign')
    const editionIds = new Set<string>()
    const campaign:CampaignWindow[] = profile.campaign.map((window:unknown) => {
      if (!record(window) || !identity(window.template) || !integer(window.review_week)
        || window.review_week < 1 || window.review_week > 50 || !integer(window.season_index)
        || window.season_index < 0 || !Array.isArray(window.editions) || window.editions.length !== 2) {
        throw new Error('Invalid Gen II campaign window')
      }
      const editions = window.editions.map((entry:unknown):CampaignMember => {
        if (!record(entry) || !identity(entry.edition_id) || editionIds.has(entry.edition_id)
          || !text(entry.label) || !identity(entry.adoption_schema)
          || !integer(entry.entry_count) || entry.entry_count < 2 || entry.entry_count > 21
          || !integer(entry.qualification_week) || !integer(entry.main_week)
          || entry.qualification_week !== Number(window.review_week) + 2
          || entry.main_week < entry.qualification_week || entry.main_week > 52
          || entry.main_week > entry.qualification_week + 1) throw new Error('Invalid Gen II campaign Edition')
        editionIds.add(entry.edition_id)
        return {edition_id:entry.edition_id,label:entry.label,entry_count:entry.entry_count,
          adoption_schema:entry.adoption_schema, qualification_week:entry.qualification_week,main_week:entry.main_week}
      })
      return {template:window.template,review_week:window.review_week,season_index:window.season_index,editions}
    })
    const first = campaign[0].editions[0]
    return {id:profile.id,label:profile.label,kind:'tour',edition_id:first.edition_id,
      entry_count:first.entry_count,adoption_schema:first.adoption_schema,campaign}
  }
  if (!identity(profile.edition_id) || !integer(profile.entry_count) || profile.entry_count < 2
    || !identity(profile.adoption_schema)) throw new Error('Invalid Gen II tournament configuration')
  return { id: profile.id, label: profile.label, kind: 'tour', edition_id: profile.edition_id,
    entry_count: profile.entry_count, adoption_schema: profile.adoption_schema }
}

function readPortableArchivesCapability(raw: unknown): PortableArchivesCapability | undefined {
  if (!record(raw)) return undefined
  if (typeof raw.full_run !== 'boolean' || typeof raw.custom_branches !== 'boolean'
    || typeof raw.compact_snapshot !== 'boolean') return undefined
  return {
    full_run: raw.full_run,
    custom_branches: raw.custom_branches,
    compact_snapshot: raw.compact_snapshot,
    ...(raw.independent_copy === true ? {independent_copy: true} : {}),
    ...(raw.streaming === true ? {streaming: true} : {}),
    ...(raw.jobs === true ? {jobs: true} : {}),
  }
}

export function importedProfileFor(profileId: string): ManagedProfile | undefined {
  if (profileId === IMPORTED_MANUAL_PROFILE_ID) {
    return {id: IMPORTED_MANUAL_PROFILE_ID, label: 'Imported manual career', kind: 'manual'}
  }
  if (profileId === IMPORTED_NATIVE_PROFILE_ID) {
    return {
      id: IMPORTED_NATIVE_PROFILE_ID,
      label: 'Imported native Gen II career',
      kind: 'tour',
      edition_id: 'imported-native-tour',
      entry_count: 0,
      adoption_schema: 'imported_native.v1',
    }
  }
  return undefined
}

export async function managedCapability(signal?: AbortSignal): Promise<ManagedCapability | null> {
  try {
    signal?.throwIfAborted()
    const value = await managedRequest(root + '/capabilities', undefined, signal)
    signal?.throwIfAborted()
    if (!record(value) || value.enabled !== true || !Array.isArray(value.profiles)) return null
    const profiles = await creationProfiles(value.profiles, value.w52_chronological_profile, signal)
    signal?.throwIfAborted()
    if (!profiles.length || new Set(profiles.map(item => item.id)).size !== profiles.length) return null
    const portableArchives = readPortableArchivesCapability(value.portable_archives)
    return { enabled: true, profiles, ...(value.manual_history === true ? {manual_history:true} : {}),
      ...(value.calendar_authoring === true ? {calendar_authoring:true} : {}),
      ...(value.tour_opening_status === true ? {tour_opening_status:true} : {}),
      ...(portableArchives ? {portable_archives: portableArchives} : {}) }
  } catch (error) {
    signal?.throwIfAborted()
    if (error instanceof ManagedResponseError && error.status === 404) return null
    throw error
  }
}

/** The reviewed FAX season is reference data, not one of the small synthetic fixtures. */
export const isFaxReference = (profile: ManagedProfile | undefined): boolean => profile?.kind === 'tour'
  && Boolean(profile.entryPortfolio?.length) && profile.entryPortfolio!.every(row => row.edition_id.startsWith('FAX-V03-'))
export const managedPortfolioProfileId = 'synthetic-w52-entry-portfolio-v1'
export async function managedExistingPortfolioProfile(signal?: AbortSignal): Promise<TourProfile> {
  const profile = readManagedProfile(await managedRequest(root + '/profiles/' + managedPortfolioProfileId, undefined, signal))
  if (profile.kind !== 'tour' || profile.id !== managedPortfolioProfileId || !profile.entryPortfolio) {
    throw new Error('Reviewed Entry portfolio differs from the stored configuration')
  }
  return profile
}

export const isManagedPlanKey = (key?: string) =>
  typeof key === 'string' && (/^synthetic-w52-plan-v1-[sx][0-9]{2}-[sx][0-9]{2}$/.test(key)
    || /^synthetic-w52-plan-v2-[sx][0-9]{2}(?:-[sx][0-9]{2}){2,7}$/.test(key))

export async function managedPlanProfile(key: string, signal?: AbortSignal): Promise<TourProfile> {
  if (!isManagedPlanKey(key)) throw new Error('Invalid reviewed calendar identity')
  const profile = readManagedProfile(await managedRequest(root + '/profiles/' + encodeURIComponent(key), undefined, signal))
  if (profile.kind !== 'tour' || profile.id !== key || !profile.campaign) {
    throw new Error('Reviewed calendar differs from the stored configuration')
  }
  return profile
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

export type ManualPlayer = { player_id: string; name: string; country_code: string; attributes?: Record<string, unknown> }
type ManualRally = { rally_index: number; set_number: number; winner_player_id: string | null;
  official_resolution: string; elapsed_seconds: number; score_after: { points_a: number; points_b: number } }
type ManualGame = { set_number: number; winner_player_id: string; loser_player_id: string; winner_games: number; loser_games: number }
export type ManualResult = { match_id: string; player_a_id: string; player_b_id: string;
  winner_player_id: string; loser_player_id: string; sets_won: Record<string, number>;
  sets: ManualGame[]; rally_log: { events: ManualRally[] } }
export type ManualMatchSummary = {
  match_id: string; player_a_id: string; player_b_id: string; player_a_name: string; player_b_name: string;
  winner_player_id: string; sets_won: Record<string,number>; rally_count: number;
}
type ManualState = { players: ManualPlayer[]; match: { result: ManualResult } | null; matches: ManualMatchSummary[];
  history_kind: 'single-match' | 'roster-v2'; }
export type ManualView = {
  run_id: string; branch_id: string; display_name: string; saved_head_revision_id: string; saved_head_root: string;
  draft_version: number; draft_fingerprint: string; saved: ManualState; draft: ManualState
}
type ManualPosition = { expected_saved_head: string; expected_draft_version: number; expected_draft_fingerprint: string }
type ManualAction = 'add-roster-player' | 'update-roster-player' | 'play-exhibition'
export type ManualCommand = ManualPosition & { action: ManualAction; command_id: string; data: Record<string, unknown> }
export type ManualReview = { command: ManualCommand; preview_fingerprint: string; proposed_draft_fingerprint: string }
const rosterSchema = 'gen2.manual_roster_state.v2'
const quantity = (n: unknown) => integer(n) && n >= 0
const pairIdentity = (value: Record<string, unknown>, playerIds: Set<string>) =>
  identity(value.player_a_id) && identity(value.player_b_id) && value.player_a_id !== value.player_b_id
  && playerIds.has(value.player_a_id) && playerIds.has(value.player_b_id)

function validManualResult(value: unknown, playerIds: Set<string>): value is ManualResult {
  if (!record(value) || !identity(value.match_id) || !pairIdentity(value, playerIds)
    || typeof value.player_a_id !== 'string' || typeof value.player_b_id !== 'string') return false
  const participant = (id: unknown): id is string => id === value.player_a_id || id === value.player_b_id
  return participant(value.winner_player_id) && participant(value.loser_player_id) && value.winner_player_id !== value.loser_player_id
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

function validManualSummary(value: unknown, playerIds: Set<string>): value is ManualMatchSummary {
  return record(value) && identity(value.match_id) && pairIdentity(value, playerIds)
    && text(value.player_a_name) && text(value.player_b_name)
    && typeof value.player_a_id === 'string' && typeof value.player_b_id === 'string'
    && (value.winner_player_id === value.player_a_id || value.winner_player_id === value.player_b_id)
    && record(value.sets_won) && quantity(value.sets_won[value.player_a_id]) && quantity(value.sets_won[value.player_b_id])
    && integer(value.rally_count) && value.rally_count > 0
}

function summaryMatchesResult(row: ManualMatchSummary, result: ManualResult): boolean {
  return row.match_id === result.match_id && row.player_a_id === result.player_a_id && row.player_b_id === result.player_b_id
    && row.winner_player_id === result.winner_player_id && row.rally_count === result.rally_log.events.length
    && row.sets_won[row.player_a_id] === result.sets_won[row.player_a_id] && row.sets_won[row.player_b_id] === result.sets_won[row.player_b_id]
}

function sameSummary(a: ManualMatchSummary, b: ManualMatchSummary): boolean {
  return a.match_id === b.match_id && a.player_a_id === b.player_a_id && a.player_b_id === b.player_b_id
    && a.player_a_name === b.player_a_name && a.player_b_name === b.player_b_name
    && a.winner_player_id === b.winner_player_id && a.rally_count === b.rally_count
    && a.sets_won[a.player_a_id] === b.sets_won[b.player_a_id] && a.sets_won[a.player_b_id] === b.sets_won[b.player_b_id]
}

function readManualState(value: unknown): ManualState | undefined {
  if (!record(value) || !Array.isArray(value.players)
    || !value.players.every(player => record(player) && identity(player.player_id) && text(player.name) && text(player.country_code))) return
  const players = value.players as ManualPlayer[]
  const roster = new Map(players.map(player => [player.player_id, player.name]))
  if (roster.size !== players.length) return
  const ids = new Set(roster.keys())
  const match = value.match
  if (match !== null && (!record(match) || !validManualResult(match.result, ids))) return
  const latest = match as ManualState['match']
  if (value.schema_version === rosterSchema) {
    if (!Array.isArray(value.matches) || !value.matches.every(row => validManualSummary(row, ids))) return
    const matches = value.matches as ManualMatchSummary[]
    const last = matches[matches.length - 1]
    if (new Set(matches.map(row => row.match_id)).size !== matches.length
      || (latest ? !last || !summaryMatchesResult(last, latest.result) : Boolean(last))) return
    return {players, match:latest, matches, history_kind:'roster-v2'}
  }
  if (value.schema_version !== undefined || value.matches !== undefined || players.length > 2 || (latest && players.length !== 2)) return
  // V1 never amended its roster after playing. Its exact old match and its
  // two original authored names are enough to render the single saved row.
  const matches = latest ? [{match_id:latest.result.match_id,
    player_a_id:latest.result.player_a_id, player_b_id:latest.result.player_b_id,
    player_a_name:roster.get(latest.result.player_a_id)!, player_b_name:roster.get(latest.result.player_b_id)!,
    winner_player_id:latest.result.winner_player_id, sets_won:latest.result.sets_won,
    rally_count:latest.result.rally_log.events.length}] : []
  return {players, match:latest, matches, history_kind:'single-match'}
}

function manualView(value: unknown, run: string, branch: string): ManualView {
  if (!record(value) || value.run_id !== run || value.branch_id !== branch || !text(value.display_name)
    || !identity(value.saved_head_revision_id) || !digest(value.saved_head_root) || !digest(value.draft_fingerprint)
    || !integer(value.draft_version) || value.draft_version < 0) {
    throw new Error('Gen II manual view is invalid or belongs to a different career')
  }
  const saved = readManualState(value.saved), draft = readManualState(value.draft)
  if (!saved || !draft || saved.matches.length > draft.matches.length
    || saved.matches.some((row, i) => !sameSummary(row, draft.matches[i]))) {
    throw new Error('Gen II manual history differs from its verified Saved prefix')
  }
  return {...value, run_id:run, branch_id:branch, display_name:value.display_name,
    saved_head_revision_id:value.saved_head_revision_id, saved_head_root:value.saved_head_root,
    draft_version:value.draft_version, draft_fingerprint:value.draft_fingerprint, saved, draft}
}

function matchContextPlayer(value: unknown): {player_id: string; name: string} | undefined {
  if (!record(value) || !record(value.player) || !identity(value.player.player_id) || !text(value.player.name)) return
  return {player_id:value.player.player_id, name:value.player.name}
}

const manualPath = (run: string, branch: string) => managedBranchApi(run, branch) + '/standalone-match'
function manualPosition(view: ManualView): ManualPosition {
  return { expected_saved_head: view.saved_head_revision_id, expected_draft_version: view.draft_version,
    expected_draft_fingerprint: view.draft_fingerprint }
}

export async function inspectManagedManual(run: string, branch: string, signal?: AbortSignal): Promise<ManualView> {
  return manualView(await managedRequest(manualPath(run, branch), undefined, signal), run, branch)
}
export async function inspectManagedManualMatch(view: ManualView, row: ManualMatchSummary, signal?: AbortSignal): Promise<ManualResult> {
  const saved = view.saved.matches.some(item => item.match_id === row.match_id)
  if (!identity(row.match_id) || !view.draft.matches.some(item => sameSummary(item, row))) throw new Error('Unknown Gen II match')
  const value = await managedRequest(manualPath(view.run_id, view.branch_id) + '/matches/' + encodeURIComponent(row.match_id), undefined, signal)
  if (!record(value) || value.run_id !== view.run_id || value.branch_id !== view.branch_id || value.saved !== saved
    || !record(value.match) || value.match.match_id !== row.match_id || !record(value.match.input_context)
    || !validManualResult(value.match.result, new Set([row.player_a_id,row.player_b_id]))
    || !summaryMatchesResult(row, value.match.result)) throw new Error('Gen II match detail differs from the selected history')
  const a = matchContextPlayer(value.match.input_context.player_a), b = matchContextPlayer(value.match.input_context.player_b)
  if (a?.player_id !== row.player_a_id || b?.player_id !== row.player_b_id
    || a.name !== row.player_a_name || b.name !== row.player_b_name) throw new Error('Gen II match has different historical players')
  return value.match.result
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
  if (command.expected_saved_head !== view.saved_head_revision_id || command.expected_draft_version !== view.draft_version
    || command.expected_draft_fingerprint !== view.draft_fingerprint) throw new Error('Gen II review is stale; reload before continuing')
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
