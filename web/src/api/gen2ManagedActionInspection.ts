import type {TourRanking, TourWeek} from './calendarTour'
import {digest, identity, record} from './gen2Managed'
import {tourWeekOffset} from './nativeTourCalendar'

const schema = 'gen2_calendar_tour_action_inspection.v1' as const
const fullOnly = ['rankings', 'receipts', 'transitions'] as const
const owns = (value: object, key: PropertyKey) => Object.prototype.hasOwnProperty.call(value, key)
const nonblank = (value: unknown): value is string => typeof value === 'string' && value.trim().length > 0
const integer = (value: unknown): value is number => typeof value === 'number' && Number.isSafeInteger(value)
const strings = (value: unknown): value is string[] =>
  Array.isArray(value) && value.every(item => typeof item === 'string' && item.length > 0)
const invalid = () => new Error('Invalid Managed Tour action inspection')

type Calendar = TourWeek['calendar']
// Only the validated current-ranking display fields. Counted contributions
// remain in raw evidence and are not treated as verified history by this decoder.
type CurrentRanking = Pick<TourRanking, 'week' | 'policy'> & {
  rows: Pick<TourRanking['rows'][number], 'rank' | 'player_id' | 'points'>[]
}

type RosterPlayer = {player_id: string; name: string; status: 'active' | 'retired'}
type SlotKind = 'player' | 'qualifier_placeholder' | 'lucky_loser_placeholder' | 'bye'
type MainSlot = {slot_index: number; entrant_kind: SlotKind; player_id: string | null; placeholder_id: string | null}
type EditionSchedule =
  | {kind: 'same-week'; qualification: readonly number[]; main: readonly number[]}
  | {kind: 'run-positions'; qualification: readonly RoundPosition[]; main: readonly RoundPosition[]}
type RoundPosition = {week: TourWeek; slot: number}
type EditionPosition = {
  edition: {edition_id: string; name: string}
  draw: null | {kind: 'group'; main?: never} | {kind: 'knockout'; main: {slots: readonly MainSlot[]}}
  schedule: EditionSchedule | null
}

type ActionSource = {
  schema: typeof schema
  run: string
  branch: string
  sportingBranch: string
  savedHead: string
  draftVersion: number
  snapshot: string
  transitionBlockers: readonly string[]
  seasonTransitionBlockers: readonly string[]
  // Unconsumed fields are opaque; added consumers still need their own checks.
  payload: Readonly<Record<string, unknown>>
}

export type ManagedActionInspection = ActionSource & (
  | {ready: false; saved: false; canInitialize: boolean; checkpointFingerprint: string | null}
  | {ready: true; saved: boolean; canInitialize: false; checkpointFingerprint: string; tourFingerprint: string;
      week: TourWeek; currentRanking: CurrentRanking; authority: {
        run_id: string; branch_id: string; saved_head_revision_id: string; saved: boolean
        players: readonly RosterPlayer[]; state: {week: TourWeek; editions: readonly EditionPosition[]}
      }}
)

function readCalendar(value: unknown): Calendar {
  if (!record(value) || value.schema_version !== 'run_calendar.v1' || !integer(value.weeks_per_year)
    || !integer(value.season_start_year_week) || !integer(value.start_year) || !integer(value.season_count)) {
    throw invalid()
  }
  const calendar = {schema_version: value.schema_version, weeks_per_year: value.weeks_per_year,
    season_start_year_week: value.season_start_year_week, start_year: value.start_year, season_count: value.season_count}
  if (!tourWeekOffset({calendar, season_index: 0, week: 1}, 0)) throw invalid()
  return calendar
}

function sameClockBasis(a: Calendar, b: Calendar) {
  return a.weeks_per_year === b.weeks_per_year && a.season_start_year_week === b.season_start_year_week
    && a.start_year === b.start_year
}

function readWeek(value: unknown): TourWeek {
  if (!record(value) || !integer(value.season_index) || !integer(value.week)) throw invalid()
  const week = {calendar: readCalendar(value.calendar), season_index: value.season_index, week: value.week}
  if (!tourWeekOffset(week, 0)) throw invalid()
  return week
}

function sameCalendar(a: Calendar, b: Calendar) {
  return sameClockBasis(a, b) && a.season_count === b.season_count
}

function readRoster(value: unknown): readonly RosterPlayer[] {
  if (!Array.isArray(value)) throw invalid()
  const seen = new Set<string>()
  return value.map((row: unknown) => {
    if (!record(row) || !nonblank(row.player_id) || !nonblank(row.name)
      || (row.status !== 'active' && row.status !== 'retired') || seen.has(row.player_id)) throw invalid()
    seen.add(row.player_id)
    return {player_id: row.player_id, name: row.name, status: row.status}
  })
}

function readMainSlot(raw: unknown, index: number): MainSlot {
  if (!record(raw) || raw.slot_index !== index + 1) throw invalid()
  const {entrant_kind, player_id, placeholder_id} = raw
  switch (entrant_kind) {
    case 'player':
      if (!nonblank(player_id) || placeholder_id !== null) throw invalid()
      return {slot_index: index + 1, entrant_kind, player_id, placeholder_id}
    case 'qualifier_placeholder':
    case 'lucky_loser_placeholder':
      // Native authority uses Q/LL prefixes; do not infer reserve policy or
      // assign a player to a currently unfilled placeholder.
      if (player_id !== null || !nonblank(placeholder_id)
        || !placeholder_id.startsWith(entrant_kind === 'qualifier_placeholder' ? 'Q' : 'LL')) throw invalid()
      return {slot_index: index + 1, entrant_kind, player_id, placeholder_id}
    case 'bye':
      if (player_id !== null || placeholder_id !== null) throw invalid()
      return {slot_index: index + 1, entrant_kind, player_id, placeholder_id}
    default: throw invalid()
  }
}

function ownedEdition(value: Record<string, unknown>, source: ActionSource, edition: string) {
  return value.run_id === source.run && value.branch_id === source.sportingBranch && value.event_id === edition
}

function readDraw(value: unknown, source: ActionSource, edition: string): EditionPosition['draw'] {
  if (value === null) return null
  if (!record(value)) throw invalid()
  if (value.schema_version === 'native_group_draw.v1') {
    // Group topology is not a physical Main bracket for Post-Draw review.
    if (owns(value, 'main') || !record(value.format) || value.format.schema_version !== 'tournament_format_authority.v1'
      || !ownedEdition(value.format, source, edition) || !record(value.topology)
      || value.topology.schema_version !== 'tournament_topology_authority.v1'
      || !ownedEdition(value.topology, source, edition) || !record(value.schedule)
      || value.schedule.schema_version !== 'tournament_group_match_schedule_authority.v1'
      || !ownedEdition(value.schedule, source, edition)) throw invalid()
    return {kind: 'group'}
  }
  if ((value.schema_version !== 'tournament_draw_authority.v1' && value.schema_version !== 'tournament_draw_authority.v2')
    || !ownedEdition(value, source, edition) || !record(value.main) || value.main.draw_type !== 'main'
    || !Array.isArray(value.main.slots) || !integer(value.main.bracket_size)
    || value.main.bracket_size < 2 || value.main.slots.length !== value.main.bracket_size) throw invalid()
  const slots = value.main.slots.map(readMainSlot)
  const occupants = new Set<string>()
  const placeholders = new Set<string>()
  for (const slot of slots) {
    for (const [id, seen] of [[slot.player_id, occupants], [slot.placeholder_id, placeholders]] as const) {
      if (id === null) continue
      if (seen.has(id)) throw invalid()
      seen.add(id)
    }
  }
  return {kind: 'knockout', main: {slots}}
}

function readEditionSchedule(value: unknown, calendar: Calendar): EditionSchedule | null {
  if (value === undefined || value === null) return null
  if (!record(value) || !identity(value.saved_revision_id) || !record(value.schedule)) throw invalid()
  const {schema_version, schedule} = value
  if (schema_version !== 'native_canonical_draw_binding.v1' && schema_version !== 'native_canonical_draw_binding.v2'
    && schema_version !== 'native_canonical_draw_binding.v3' && schema_version !== 'native_canonical_draw_binding.v4'
    && schema_version !== 'native_canonical_draw_binding.v5') throw invalid()
  const bindingCalendar = readCalendar(value.calendar)
  if (!sameClockBasis(bindingCalendar, calendar) || bindingCalendar.season_count > calendar.season_count
    || !Array.isArray(schedule.qualification) || !Array.isArray(schedule.main) || !schedule.main.length) throw invalid()
  if (schema_version === 'native_canonical_draw_binding.v4') {
    if (schedule.schema_version !== 'knockout_run_round_schedule.v1'
      || !sameCalendar(readCalendar(schedule.calendar), bindingCalendar)) throw invalid()
    let previous: RoundPosition | undefined
    const positions = (rows: unknown[]): RoundPosition[] => rows.map(raw => {
      if (!record(raw) || !integer(raw.slot) || raw.slot < 1) throw invalid()
      const week = readWeek(raw.week)
      if (!sameCalendar(week.calendar, bindingCalendar)
        || (previous && (week.season_index !== previous.week.season_index || week.week < previous.week.week
          || (week.week === previous.week.week && raw.slot <= previous.slot)))) throw invalid()
      previous = {week, slot: raw.slot}
      return previous
    })
    return {kind: 'run-positions', qualification: positions(schedule.qualification), main: positions(schedule.main)}
  }
  const mainOnly = schedule.schema_version === 'native_canonical_round_schedule.v2'
  if ((!mainOnly && schedule.schema_version !== 'native_canonical_round_schedule.v1')
    || (mainOnly && schema_version !== 'native_canonical_draw_binding.v1')
    || mainOnly !== (schedule.qualification.length === 0)) throw invalid()
  let previousSlot = 0
  const slots = (rows: unknown[]): number[] => rows.map(slot => {
    if (!integer(slot) || slot <= previousSlot) throw invalid()
    previousSlot = slot
    return slot
  })
  return {kind: 'same-week', qualification: slots(schedule.qualification), main: slots(schedule.main)}
}

function readEditions(value: unknown, source: ActionSource, calendar: Calendar): readonly EditionPosition[] {
  if (!Array.isArray(value)) throw invalid()
  const seen = new Set<string>()
  return value.map((row: unknown) => {
    if (!record(row) || !record(row.edition) || !nonblank(row.edition.edition_id)
      || row.edition.edition_id.length < 3 || row.edition.edition_id.length > 80
      || !nonblank(row.edition.name) || seen.has(row.edition.edition_id)
      || (row.edition.schema_version !== 'calendar_tournament_edition.v1'
        && row.edition.schema_version !== 'calendar_tournament_edition.v2'
        && row.edition.schema_version !== 'calendar_tournament_edition.v3'
        && row.edition.schema_version !== 'calendar_tournament_edition.v4')) throw invalid()
    const edition_id = row.edition.edition_id
    seen.add(edition_id)
    return {edition: {edition_id, name: row.edition.name}, draw: readDraw(row.draw, source, edition_id),
      schedule: readEditionSchedule(row.canonical_binding, calendar)}
  })
}

function readCurrentRanking(value: unknown, source: ActionSource, week: TourWeek): CurrentRanking {
  if (!record(value) || value.schema_version !== 'calendar_official_ranking_candidate.v1'
    || value.run_id !== source.run || value.branch_id !== source.sportingBranch
    || !record(value.week) || value.week.season_index !== week.season_index || value.week.week !== week.week
    || !digest(value.input_fingerprint) || !(value.previous_fingerprint === null || digest(value.previous_fingerprint))
    || !record(value.policy) || typeof value.policy.policy_id !== 'string' || !value.policy.policy_id
    || !integer(value.policy.best_n) || value.policy.best_n < 1
    || value.policy.tie_break_version !== 'result_profile_age_previous_token.v1' || !Array.isArray(value.rows)) {
    throw invalid()
  }
  const rankingCalendar = readCalendar(value.run_calendar)
  // Signed older publications keep the original, possibly shorter horizon.
  if (!sameClockBasis(rankingCalendar, week.calendar) || rankingCalendar.season_count > week.calendar.season_count
    || !tourWeekOffset({...week, calendar: rankingCalendar}, 0)) throw invalid()
  const ids = new Set<string>()
  let previousPoints = Number.POSITIVE_INFINITY
  const rows = value.rows.map((row: unknown, index) => {
    if (!record(row) || typeof row.player_id !== 'string' || !row.player_id || ids.has(row.player_id)
      || row.rank !== index + 1 || !integer(row.points) || row.points < 0 || row.points > previousPoints
      || !Array.isArray(row.counted_results) || !Array.isArray(row.disciplinary_zeros)) throw invalid()
    ids.add(row.player_id)
    previousPoints = row.points
    return {rank: row.rank, player_id: row.player_id, points: row.points}
  })
  return {week: {season_index: week.season_index, week: week.week},
    policy: {best_n: value.policy.best_n, policy_id: value.policy.policy_id}, rows}
}

/** Pure decoder for the private Managed action GET. No request, fallback, or command.
 * The token remains opaque; optional equality lets a caller demand the exact
 * already-reviewed position, not reconstruct the backend's token from JSON.
 */
export function decodeManagedActionInspection(payload: unknown, snapshot: unknown,
  expected: {run: string; branch: string; snapshot?: string}): ManagedActionInspection {
  if (!identity(expected.run) || !identity(expected.branch) || !digest(snapshot)
    || (expected.snapshot !== undefined && snapshot !== expected.snapshot)
    || !record(payload) || payload.schema_version !== schema || payload.run_id !== expected.run
    || payload.branch_id !== expected.branch || owns(payload, 'state') || fullOnly.some(key => owns(payload, key))
    || !identity(payload.saved_head_revision_id) || !integer(payload.draft_version) || payload.draft_version < 0
    || typeof payload.saved !== 'boolean' || typeof payload.can_initialize !== 'boolean'
    || !strings(payload.transition_blockers) || !strings(payload.season_transition_blockers)
    || !Array.isArray(payload.players) || !Array.isArray(payload.saved_completed_seasons)
    || !record(payload.edition_evidence)) throw invalid()

  const inherited = owns(payload, 'sporting_branch_id')
  const sportingBranch = inherited ? payload.sporting_branch_id : expected.branch
  if (!identity(sportingBranch) || (inherited && sportingBranch === expected.branch)) throw invalid()
  const source: ActionSource = {schema, run: expected.run, branch: expected.branch, sportingBranch,
    savedHead: payload.saved_head_revision_id, draftVersion: payload.draft_version, snapshot,
    transitionBlockers: payload.transition_blockers, seasonTransitionBlockers: payload.season_transition_blockers,
    payload}
  const calendar = readCalendar(payload.run_calendar)
  const players = readRoster(payload.players)
  const state = payload.action_state
  const checkpointFingerprint = payload.checkpoint_fingerprint
  if (state === null && payload.current_ranking === null && payload.tour_fingerprint === null && !payload.saved
    && (checkpointFingerprint === null || digest(checkpointFingerprint))
    && (!payload.can_initialize || checkpointFingerprint !== null)) {
    // Valid on an uninitialized Tour surface, not a Manual route fallback.
    return {...source, ready: false, saved: false, canInitialize: payload.can_initialize, checkpointFingerprint}
  }
  if (!record(state) || owns(state, 'schema_version') || fullOnly.some(key => owns(state, key))
    || state.run_id !== source.run || state.branch_id !== source.sportingBranch
    || !digest(checkpointFingerprint) || state.checkpoint_fingerprint !== checkpointFingerprint
    || !digest(payload.tour_fingerprint) || payload.can_initialize) throw invalid()
  const week = readWeek(state.week)
  if (!sameCalendar(week.calendar, calendar)) throw invalid()
  return {...source, ready: true, saved: payload.saved, canInitialize: false, checkpointFingerprint,
    tourFingerprint: payload.tour_fingerprint, week, currentRanking: readCurrentRanking(payload.current_ranking, source, week),
    authority: {run_id: source.run, branch_id: source.branch, saved_head_revision_id: source.savedHead, saved: payload.saved,
      players, state: {week, editions: readEditions(state.editions, source, calendar)}}}
}
