import type {TourRanking, TourWeek} from './calendarTour'
import {digest, identity, record} from './gen2Managed'
import {tourWeekOffset} from './nativeTourCalendar'

const schema = 'gen2_calendar_tour_action_inspection.v1' as const
const fullOnly = ['rankings', 'receipts', 'transitions'] as const
const owns = (value: object, key: PropertyKey) => Object.prototype.hasOwnProperty.call(value, key)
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
      week: TourWeek; currentRanking: CurrentRanking}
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
    || !digest(payload.tour_fingerprint) || payload.can_initialize || !Array.isArray(state.editions)) throw invalid()
  const week = readWeek(state.week)
  if (!sameClockBasis(week.calendar, calendar) || week.calendar.season_count !== calendar.season_count) throw invalid()
  return {...source, ready: true, saved: payload.saved, canInitialize: false, checkpointFingerprint,
    tourFingerprint: payload.tour_fingerprint, week, currentRanking: readCurrentRanking(payload.current_ranking, source, week)}
}
