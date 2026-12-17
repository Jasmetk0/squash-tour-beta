import type {TourView, TourWeek} from './calendarTour'
import {digest, managedBranchApi, managedRequestWithHeaders, record} from './gen2Managed'
import type {PostDrawSelector} from './gen2ManagedPostDrawReview'
import type {EntryCommitmentNotice} from './gen2ManagedTour'

export type Position = [number, number]
type Side = {selector:PostDrawSelector;firstSlot:number;schedule:{qualification:number[];main:number[]}}
export type SavedCommitmentCandidate = EntryCommitmentNotice & {
  warningPosition:Position;applicationPosition:Position;ordinal:number;source:Side;target:Side
}
export type SavedCommitmentFact = {kind:'same';position:Position}
  | {kind:'different';source:Position;target:Position}
  | {kind:'unknown'}

const identity = (value:unknown):value is string => typeof value === 'string' && /^[A-Za-z0-9._-]{1,128}$/.test(value)
const int = (value:unknown,min:number):value is number => typeof value === 'number' && Number.isSafeInteger(value) && value >= min
const position = (value:unknown):value is Position => Array.isArray(value) && value.length === 2 && int(value[0],0) && int(value[1],1)
const same = (left:Position,right:Position) => left[0] === right[0] && left[1] === right[1]

function sameWeek(left:TourWeek, right:TourWeek):boolean {
  const a = left.calendar, b = right.calendar
  return left.season_index === right.season_index && left.week === right.week
    && a.schema_version === b.schema_version && a.weeks_per_year === b.weeks_per_year
    && a.season_start_year_week === b.season_start_year_week && a.start_year === b.start_year
    && a.season_count === b.season_count
}

function side(view:TourView, eid:string, player:string, root:string, selectors:PostDrawSelector[]):Side|undefined {
  const state = view.state
  const selector = selectors.find(row => row.editionId === eid && row.savedRoot === root)
  const edition = state?.editions.find(row => row.edition.edition_id === eid)
  const inputs = edition?.canonical_binding?.draw_input
  const schedule:unknown = edition?.canonical_binding?.schedule
  if (!state || !selector || !edition?.draw || !inputs || !record(schedule)
      || schedule.schema_version !== 'native_canonical_round_schedule.v1'
      || !sameWeek(edition.edition.week,state.week)
      || !Array.isArray(inputs.qualification_player_ids) || !Array.isArray(edition.draw.main?.slots)
      || !(inputs.qualification_player_ids.includes(player) || edition.draw.main.slots.some(row => row.player_id === player))
      || !Array.isArray(schedule.qualification) || !schedule.qualification.length
      || !Array.isArray(schedule.main) || !schedule.main.length) return
  const slots = [...schedule.qualification,...schedule.main]
  if (slots.some((slot,i) => !int(slot,1) || (i > 0 && slot <= slots[i-1]))) return
  return {selector,firstSlot:slots[0],schedule:{qualification:[...schedule.qualification],main:[...schedule.main]}}
}

/** Optional authenticated read capability. Invalid/unknown evidence never hides the ordinary Admin. */
export function readSavedCommitmentCandidates(value:unknown, view:TourView, selectors:PostDrawSelector[],
  applicationPosition:Position|null|undefined):SavedCommitmentCandidate[] {
  const week = view.state?.week
  if (!view.saved || !week || week.calendar.weeks_per_year !== 52
      || !int(week.season_index,0) || !int(week.week,1) || week.week > 52
      || !position(applicationPosition) || applicationPosition[1] > 8
      || !record(value) || value.schema_version !== 'gen2_saved_commitment_review_capability.v1'
      || value.saved_revision_id !== view.saved_head_revision_id
      || !digest(value.saved_root) || !Array.isArray(value.rows)) return []
  const root = value.saved_root
  const ordinal = week.season_index * 52 + week.week - 1
  if (!int(ordinal,0) || applicationPosition[0] >= ordinal) return []
  const seen = new Set<string>()
  const rows:SavedCommitmentCandidate[] = []
  for (const raw of value.rows) {
    if (!record(raw) || !identity(raw.player_id) || !Array.isArray(raw.editions) || raw.editions.length !== 2
        || !identity(raw.editions[0]) || !identity(raw.editions[1]) || raw.editions[0] >= raw.editions[1]
        || (raw.reason !== 'potential_schedule_overlap' && raw.reason !== 'travel_unresolved')
        || (raw.timing !== 'main_close' && raw.timing !== 'final_commitment')
        || !position(raw.warning_position) || raw.warning_position[0] >= ordinal || raw.warning_position[1] > 8
        || raw.warning_position[0] > applicationPosition[0]
        || (raw.warning_position[0] === applicationPosition[0] && raw.warning_position[1] > applicationPosition[1])) return []
    const [a,b] = raw.editions
    const left = side(view,a,raw.player_id,root,selectors)
    const right = side(view,b,raw.player_id,root,selectors)
    const key = JSON.stringify([a,b,raw.player_id,raw.timing])
    if (!left || !right || left.firstSlot === right.firstSlot || seen.has(key)) return []
    seen.add(key)
    const [source,target] = left.firstSlot < right.firstSlot ? [left,right] : [right,left]
    rows.push({player_id:raw.player_id,editions:[a,b],reason:raw.reason,timing:raw.timing,
      warningPosition:raw.warning_position,applicationPosition,ordinal,source,target})
  }
  return rows
}

export async function inspectSavedCommitment(view:TourView, snapshot:string, candidate:SavedCommitmentCandidate,
  signal?:AbortSignal):Promise<SavedCommitmentFact> {
  const {source,target,ordinal,player_id:player,applicationPosition} = candidate
  const a = source.selector, b = target.selector
  const invalid = () => Error('Saved commitment evidence does not match the reviewed position')
  if (!view.saved || a.savedRoot !== b.savedRoot || source.firstSlot >= target.firstSlot) throw invalid()
  const query = new URLSearchParams({expected_revision_id:view.saved_head_revision_id,player_id:player,
    source_edition_id:a.editionId,target_edition_id:b.editionId,expected_source_draw:a.draw,expected_target_draw:b.draw})
  const result = await managedRequestWithHeaders(managedBranchApi(view.run_id,view.branch_id)
    + '/calendar-tour/saved-commitment-review?' + query,undefined,signal)
  const value = result.value
  if (result.snapshot !== snapshot || !record(value) || value.schema_version !== 'gen2_saved_commitment_review.v1'
      || value.run_id !== view.run_id || value.branch_id !== view.branch_id
      || value.saved_revision_id !== view.saved_head_revision_id || value.saved_root !== a.savedRoot || value.player_id !== player
      || !position(value.saved_application_position) || !same(value.saved_application_position,applicationPosition)
      || !digest(value.review_fingerprint) || value.conditional_declaration_verified !== false || value.travel_evaluated !== false
      || value.can_withdraw !== false || value.can_assign_sanction !== false) throw invalid()
  const known = (raw:unknown, expected:Side):Position|null => {
    if (!record(raw) || raw.edition_id !== expected.selector.editionId || raw.draw_fingerprint !== expected.selector.draw
        || !digest(raw.edition_authority_fingerprint) || !position(raw.scheduled_start_position)
        || !same(raw.scheduled_start_position,[ordinal,expected.firstSlot])) throw invalid()
    const match = raw.known_unplayed_match
    if (match === null) return null
    if (!record(match) || !identity(match.match_id) || (match.draw_type !== 'main' && match.draw_type !== 'qualification')
        || !int(match.round,1) || !position(match.position) || match.position[0] !== ordinal
        || match.position[1] !== expected.schedule[match.draw_type][match.round-1]) throw invalid()
    return match.position
  }
  const left = known(value.source,source)
  const right = known(value.target,target)
  if (left === null || right === null) {
    if (value.same_known_match_slot !== null || value.collision_position !== null) throw invalid()
    return {kind:'unknown'}
  }
  if (same(left,right)) {
    if (value.same_known_match_slot !== true || !position(value.collision_position) || !same(value.collision_position,left)) throw invalid()
    return {kind:'same',position:left}
  }
  if (value.same_known_match_slot !== false || value.collision_position !== null) throw invalid()
  return {kind:'different',source:left,target:right}
}
