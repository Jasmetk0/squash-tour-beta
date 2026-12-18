import type {TourDrawSlot, TourView} from './calendarTour'
import {digest, managedBranchApi, managedRequestWithHeaders, record} from './gen2Managed'

export type PostDrawSelector = {editionId: string; savedRoot: string; draw: string; slots: number[]}

const dispositions = ['slot_not_occupied', 'edition_complete', 'walkover_required', 'already_eliminated',
  'availability_and_policy_required', 'replacement_review_blocked'] as const
const qualificationStates = ['qualification_not_started', 'qualification_in_progress', 'qualification_loss_evidence_unsupported',
  'qualification_loser_not_ranked', 'qualification_order_bound', 'not_requested_for_closed_or_unoccupied_slot'] as const

type Disposition = typeof dispositions[number]
type QualificationState = typeof qualificationStates[number]
type Candidate = {id: string; round: number; rank: number}
export type PostDrawReview = {playerId: string | null; disposition: Disposition; qualification: QualificationState; candidates: Candidate[]}

const nonempty = (value: unknown): value is string => typeof value === 'string' && value.trim().length > 0
const integer = (value: unknown, min: number): value is number =>
  typeof value === 'number' && Number.isSafeInteger(value) && value >= min
const validEnum = <T extends string>(choices: readonly T[], value: unknown): value is T =>
  typeof value === 'string' && (choices as readonly string[]).includes(value)

type PhysicalMainSlot = Pick<TourDrawSlot, 'slot_index' | 'entrant_kind' | 'placeholder_id' | 'player_id'>
export type PostDrawSelectionPosition = Pick<TourView, 'saved'> & {
  state: {editions: readonly {
    edition: {edition_id: string}
    draw: {main?: {slots: readonly PhysicalMainSlot[]}} | null
  }[]} | null
}

type PostDrawPosition = PostDrawSelectionPosition & Pick<TourView, 'run_id' | 'branch_id' | 'saved_head_revision_id'>

export function readPostDrawSelectors(value: unknown, view: PostDrawSelectionPosition): PostDrawSelector[] {
  if (value === undefined) return []
  const invalid = () => Error('Withdrawal review selectors do not match the loaded Saved Tour')
  if (!view.saved || !record(value) || !digest(value.saved_root) || !record(value.editions)) throw invalid()
  return Object.entries(value.editions).map(([editionId, selector]) => {
    const slots = view.state?.editions.find(row => row.edition.edition_id === editionId)?.draw?.main?.slots
    if (!slots || !record(selector) || !digest(selector.draw_fingerprint) || !Array.isArray(selector.physical_main_slots)
      || selector.physical_main_slots.length !== slots.length || !slots.length
      || selector.physical_main_slots.some((item, index) => !integer(item, 1) || item !== slots[index].slot_index)
      || new Set(selector.physical_main_slots).size !== slots.length) throw invalid()
    return {editionId, savedRoot:value.saved_root as string, draw:selector.draw_fingerprint, slots:selector.physical_main_slots}
  })
}

export async function inspectPostDrawReview(view: PostDrawPosition, position: string, selector: PostDrawSelector, slot: number,
  signal?: AbortSignal): Promise<PostDrawReview> {
  const pattern = view.state?.editions.find(row => row.edition.edition_id === selector.editionId)
    ?.draw?.main?.slots.find(row => row.slot_index === slot)
  if (!view.saved || !selector.slots.includes(slot) || !pattern) throw Error('Select a slot from the current Saved Draw')
  const query = new URLSearchParams({expected_revision_id:view.saved_head_revision_id, edition_id:selector.editionId,
    expected_draw_fingerprint:selector.draw, physical_slot_index:String(slot)})
  const {value, snapshot} = await managedRequestWithHeaders(
    managedBranchApi(view.run_id, view.branch_id) + '/calendar-tour/post-draw-withdrawal-review?' + query, undefined, signal)
  const invalid = () => Error('Withdrawal review changed or is incomplete. Reload the tournament state.')
  if (snapshot !== position || !record(value) || value.schema_version !== 'gen2_post_draw_withdrawal_review.v1'
    || value.run_id !== view.run_id || value.branch_id !== view.branch_id || value.saved_revision_id !== view.saved_head_revision_id
    || value.saved_root !== selector.savedRoot || value.edition_id !== selector.editionId || value.draw_fingerprint !== selector.draw
    || !digest(value.edition_authority_fingerprint) || !digest(value.review_fingerprint) || value.can_execute !== false
    || value.draw_freeze_inferred !== false || value.availability_evaluated !== false
    || !validEnum(dispositions,value.disposition) || !validEnum(qualificationStates,value.qualification_status)
    || !record(value.physical_main_slot) || value.physical_main_slot.index !== slot
    || value.physical_main_slot.entrant_kind !== pattern.entrant_kind
    || value.physical_main_slot.placeholder_id !== (pattern.placeholder_id ?? null)) throw invalid()
  const playerId = value.physical_main_slot.player_id
  if (!(playerId === null || nonempty(playerId)) || (nonempty(pattern.player_id) && playerId !== pattern.player_id)
    || ((playerId === null) !== (value.disposition === 'slot_not_occupied'))) throw invalid()

  const cutoff = value.replacement_cutoff
  if (playerId === null ? cutoff !== null : (
    !record(cutoff) || cutoff.schema_version !== 'tournament_player_replacement_cutoff.v2'
    || cutoff.run_id !== view.run_id || cutoff.branch_id !== view.branch_id
    || cutoff.event_id !== selector.editionId || cutoff.player_id !== playerId || cutoff.draw_type !== 'main'
    || !Array.isArray(cutoff.played_matches)
    || (value.disposition === 'walkover_required' || value.disposition === 'already_eliminated'
      ? cutoff.status !== value.disposition || !cutoff.played_matches.length
      : value.disposition !== 'edition_complete' && (cutoff.status !== 'replacement_open' || cutoff.played_matches.length !== 0))
  )) throw invalid()

  const candidates: Candidate[] = []
  if (value.disposition === 'availability_and_policy_required') {
    const order = value.lucky_loser_order
    if (value.qualification_status !== 'qualification_order_bound' || !record(order)
      || !validEnum(['tournament_lucky_loser_order.v1','tournament_lucky_loser_order.v2'],order.schema_version)
      || order.run_id !== view.run_id || order.branch_id !== view.branch_id || order.event_id !== selector.editionId
      || order.draw_authority_fingerprint !== selector.draw || !Array.isArray(order.candidates)) throw invalid()
    const ids = new Set<string>()
    for (const [index, row] of order.candidates.entries()) {
      if (!record(row) || !nonempty(row.player_id) || row.player_id === playerId || ids.has(row.player_id)
        || row.priority_ordinal !== index + 1 || !integer(row.qualification_round_reached, 1)
        || !integer(row.tournament_ranking, 1)) throw invalid()
      ids.add(row.player_id)
      candidates.push({id:row.player_id, round:row.qualification_round_reached, rank:row.tournament_ranking})
    }
  } else if (value.lucky_loser_order !== null || value.qualification_status === 'qualification_order_bound') throw invalid()

  return {playerId, disposition:value.disposition, qualification:value.qualification_status, candidates}
}
