import type {TourEdition} from './calendarTour'
import {denseATPId} from './gen2ATPDense'
import {digest, managedBranchApi, managedRequestWithHeaders, record} from './gen2Managed'
import {inspectManagedTour, type ManagedTour} from './gen2ManagedTour'

export const openingSite = 'synthetic-centre'
export type Answer = 'available' | 'declined' | 'unavailable'
type Occupant = {player_id:string;physical_slot_index:number;section_id:string|null;seed_number:number|null}
type Candidate = {
  player_id:string;priority_ordinal:number;qualification_round_reached:number;tournament_ranking:number
  elimination_match_id:string;elimination_result_fingerprint:string
}
export type LLField = {
  field_fingerprint:string;order_fingerprint:string;occupants:Occupant[];candidates:Candidate[]
}
export type LLAnswers = {player_id:string;status:Answer}[]
type Offers = {
  schema_version:'managed_atp_ll_offers.v1';event_id:string;expected_saved_head:string
  field_fingerprint:string;order_fingerprint:string;withdrawals:string[];responses:LLAnswers
}
type Seat = {
  placeholder_id:string;withdrawn_player_id:string;physical_slot_index:number;vacated_seed_number:number|null
  replacement_player_id:string;priority_ordinal:number;skipped:string[]
}
export type LLReview = {offers:Offers;seats:Seat[];command_id:string;preview_fingerprint:string;effective_draw:string}

const invalid = () => Error('Lucky Loser review does not match the saved draw and confirmed offers')
const positive = (n: unknown):n is number => typeof n === 'number' && Number.isSafeInteger(n) && n > 0
const present = (id: unknown):id is string => typeof id === 'string' && id.length > 0
const path = ({view}:ManagedTour) => managedBranchApi(view.run_id,view.branch_id) + '/calendar-tour/atp-lucky-losers'

// The second joint slot completes this site. The other site can still have a third slot.
export function offerWindow(current: ManagedTour): TourEdition | undefined {
  const {view} = current
  const state = view.state
  if (current.templateProfile?.id !== denseATPId || current.importedW52 !== 'ready' || !view.saved ||
      current.pendingPortfolioEntry || current.pendingAutoEntry || current.draftRecovery ||
      !state || state.week.season_index !== 0 || state.week.week !== 1 ||
      !('slot_cursor' in state) || (state.slot_cursor !== 2 && state.slot_cursor !== 3)) return
  const site = state.editions.find(row => row.edition.edition_id === openingSite)
  const binding:unknown = site?.canonical_binding
  if (site && site.draw && !site.result_confirmed && record(binding) && !binding.main_repair &&
      record(binding.draw_input) && binding.draw_input.schema_version === 'tournament_draw_input_authority.v14' &&
      binding.draw_input.event_id === openingSite) return site
}

function verifiedOwner(tour: ManagedTour, value: unknown, schema: string) {
  const {view} = tour
  if (!record(value) || value.schema_version !== schema || value.event_id !== openingSite ||
      value.run_id !== view.run_id || value.branch_id !== view.branch_id ||
      value.sporting_run_id !== ('sporting_run_id' in view ? view.sporting_run_id : undefined) ||
      value.saved_head_revision_id !== view.saved_head_revision_id ||
      !digest(value.field_fingerprint) || !digest(value.order_fingerprint)) throw invalid()
  return value
}

function qualification(site:TourEdition) {
  const draw:unknown = site.draw
  if (!record(draw) || !Array.isArray(draw.qualification_sections) || draw.qualification_sections.length !== 4)
    throw invalid()
  const byPlayer = new Map<string,{section:string;first:string}>()
  const byMatch = new Map<string,{section:string;round:number}>()
  draw.qualification_sections.forEach((section:unknown,i:number) => {
    const id = 'Q' + (i+1)
    if (!record(section) || section.section_id !== id || !Array.isArray(section.slots) ||
        !Array.isArray(section.nodes) || section.slots.length !== 4 || section.nodes.length !== 3) throw invalid()
    const first:string[] = []
    for (const [j,node] of section.nodes.entries()) {
      if (!record(node) || !present(node.node_id) || !positive(node.round_number) || byMatch.has(node.node_id))
        throw invalid()
      if (j < 2) {
        // Round sequence spans the four sections. Slot references are local.
        if (node.round_number !== 1 || node.round_sequence !== 2*i+j+1 || node.source_top !== 'slot:'+(2*j+1) ||
            node.source_bottom !== 'slot:'+(2*j+2)) throw invalid()
        first.push(node.node_id)
      } else if (node.round_number !== 2 || node.round_sequence !== i+1 ||
          node.source_top !== 'winner:'+first[0] || node.source_bottom !== 'winner:'+first[1]) throw invalid()
      byMatch.set(node.node_id,{section:id,round:node.round_number})
    }
    for (const [j,slot] of section.slots.entries()) {
      if (!record(slot) || slot.slot_index !== j+1 || !present(slot.player_id) || byPlayer.has(slot.player_id))
        throw invalid()
      byPlayer.set(slot.player_id,{section:id,first:first[Math.floor(j/2)]})
    }
  })
  return {byPlayer,byMatch}
}

export function readField(tour:ManagedTour, value:unknown):LLField {
  const site = offerWindow(tour)
  const data = verifiedOwner(tour,value,'managed_atp_ll_options.v1')
  const slots = site?.draw?.main?.slots.filter(s => s.entrant_kind !== 'bye')
  if (!site || data.main_window !== 3 || data.qualification_windows !== 2 ||
      !slots || slots.length !== 28 || !Array.isArray(data.occupants) || data.occupants.length !== 28 ||
      !Array.isArray(data.candidates) || !data.candidates.length || data.candidates.length > 12) throw invalid()
  const {byPlayer,byMatch} = qualification(site)
  const seen = new Set<string>()
  const finalists = new Set<string>()
  data.occupants.forEach((row:unknown,i:number) => {
    const original:unknown = slots[i]
    if (!record(original) || !record(row) || !present(row.player_id) || seen.has(row.player_id) ||
        row.physical_slot_index !== original.slot_index || row.seed_number !== original.seed_number ||
        row.section_id !== original.placeholder_id) throw invalid()
    const member = byPlayer.get(row.player_id)
    if (row.section_id === null) {
      if (row.player_id !== original.player_id || member) throw invalid()
    } else {
      if (!member || member.section !== row.section_id || finalists.has(member.first)) throw invalid()
      finalists.add(member.first)
    }
    seen.add(row.player_id)
  })
  if (finalists.size !== 4) throw invalid()
  const losses = new Set<string>()
  const ranks = new Set<number>()
  let round = 2, rank = 0
  data.candidates.forEach((row:unknown,i:number) => {
    if (!record(row) || !present(row.player_id) || seen.has(row.player_id) || row.priority_ordinal !== i+1 ||
        !present(row.elimination_match_id) || losses.has(row.elimination_match_id) ||
        !digest(row.elimination_result_fingerprint) || !positive(row.tournament_ranking)) throw invalid()
    const match = byMatch.get(row.elimination_match_id)
    const member = byPlayer.get(row.player_id)
    if (!match || !member || match.section !== member.section || match.round !== row.qualification_round_reached ||
        ranks.has(row.tournament_ranking) ||
        match.round > round || (match.round === round && row.tournament_ranking <= rank)) throw invalid()
    if (match.round === 1) {
      if (member.first !== row.elimination_match_id) throw invalid()
    } else {
      if (finalists.has(member.first)) throw invalid()
      finalists.add(member.first)
    }
    ranks.add(row.tournament_ranking)
    losses.add(row.elimination_match_id)
    seen.add(row.player_id)
    round = match.round
    rank = row.tournament_ranking
  })
  return data as unknown as LLField
}

export async function inspectLLOffers(current:ManagedTour,signal:AbortSignal) {
  if (!offerWindow(current)) throw invalid()
  const query = new URLSearchParams({expected_revision_id:current.view.saved_head_revision_id})
  const response = await managedRequestWithHeaders(path(current)+'?'+query,undefined,signal)
  if (response.snapshot !== current.snapshot) throw invalid()
  return readField(current,response.value)
}

function sameList(values:unknown,expected:string[]) {
  return Array.isArray(values) && values.length === expected.length && values.every((v,i)=>v===expected[i])
}

function sameOffers(value:unknown, offers:Offers) {
  return record(value) && value.schema_version === offers.schema_version && value.event_id === offers.event_id &&
    value.expected_saved_head === offers.expected_saved_head && value.field_fingerprint === offers.field_fingerprint &&
    value.order_fingerprint === offers.order_fingerprint && sameList(value.withdrawals,offers.withdrawals) &&
    Array.isArray(value.responses) && value.responses.length === offers.responses.length &&
    value.responses.every((row:unknown,i:number)=>record(row) && row.player_id === offers.responses[i].player_id &&
      row.status === offers.responses[i].status)
}

function verifiedSeats(rows:unknown,field:LLField,offers:Offers) {
  const available = field.candidates.filter((_,i)=>offers.responses[i].status === 'available')
  if (!Array.isArray(rows) || rows.length !== offers.withdrawals.length) throw invalid()
  rows.forEach((s:unknown,i:number)=>{
    const occupant = field.occupants.find(r=>r.player_id===offers.withdrawals[i])
    const selected = available[i]
    if (!occupant || !selected || !record(s) || s.placeholder_id !== 'LL'+(i+1) ||
        s.withdrawn_player_id !== occupant.player_id || s.physical_slot_index !== occupant.physical_slot_index ||
        s.vacated_seed_number !== occupant.seed_number || s.replacement_player_id !== selected.player_id ||
        s.priority_ordinal !== selected.priority_ordinal ||
        !sameList(s.skipped,field.candidates.slice(0,selected.priority_ordinal-1).map(r=>r.player_id))) throw invalid()
  })
  return rows as Seat[]
}

function readReview(tour:ManagedTour,field:LLField,offers:Offers,value:unknown,receipt=false):LLReview {
  const data = verifiedOwner(tour,value,receipt?'managed_atp_ll_receipt.v1':'managed_atp_ll_preview.v1')
  if (data.field_fingerprint !== field.field_fingerprint || data.order_fingerprint !== field.order_fingerprint ||
      !digest(data.effective_draw) || !digest(data.preview_fingerprint) ||
      !present(data.command_id) || !/^atp-ll-[0-9a-f]{64}$/.test(data.command_id) ||
      !sameOffers(data.offers,offers) || (receipt && data.manual_save_required !== true)) throw invalid()
  return {offers,seats:verifiedSeats(data.seats,field,offers),command_id:data.command_id,
    effective_draw:data.effective_draw,preview_fingerprint:data.preview_fingerprint}
}

export async function previewLLOffers(current:ManagedTour,field:LLField,withdrawals:string[],responses:LLAnswers,
  signal:AbortSignal) {
  if (!offerWindow(current) || !withdrawals.length || new Set(withdrawals).size !== withdrawals.length ||
      withdrawals.some(id=>!field.occupants.some(p=>p.player_id === id)) ||
      responses.length !== field.candidates.length ||
      responses.some((r,i)=>r.player_id !== field.candidates[i].player_id ||
        !['available','declined','unavailable'].includes(r.status)) ||
      responses.filter(row=>row.status === 'available').length < withdrawals.length) throw invalid()
  const offers:Offers = {schema_version:'managed_atp_ll_offers.v1',event_id:openingSite,
    expected_saved_head:current.view.saved_head_revision_id,field_fingerprint:field.field_fingerprint,
    order_fingerprint:field.order_fingerprint,withdrawals,responses}
  const response = await managedRequestWithHeaders(path(current)+'/preview',offers,signal,current.snapshot)
  if (response.snapshot !== current.snapshot) throw invalid()
  return readReview(current,field,offers,response.value)
}

export async function confirmLLOffers(current:ManagedTour,field:LLField,review:LLReview,signal:AbortSignal) {
  if (!offerWindow(current) || current.view.saved_head_revision_id !== review.offers.expected_saved_head ||
      field.field_fingerprint !== review.offers.field_fingerprint ||
      field.order_fingerprint !== review.offers.order_fingerprint) throw invalid()
  const response = await managedRequestWithHeaders(path(current)+'/execute',{
    offers:review.offers,expected_preview_fingerprint:review.preview_fingerprint,explicit_confirmation:true,
  },signal,current.snapshot)
  const receipt = readReview(current,field,review.offers,response.value,true)
  if (!response.snapshot || response.snapshot === current.snapshot || receipt.command_id !== review.command_id ||
      receipt.preview_fingerprint !== review.preview_fingerprint || receipt.effective_draw !== review.effective_draw)
    throw invalid()
  const draft = await inspectManagedTour(current.view.run_id,current.view.branch_id,signal)
  const rows = draft.templateReplacements?.filter(r=>r.editionId===openingSite)
  const draw:unknown = draft.view.state?.editions.find(e=>e.edition.edition_id===openingSite)?.draw
  if (draft.snapshot !== response.snapshot || draft.view.saved || !record(draw) ||
      draw.generated_by_command_id !== review.command_id ||
      draft.view.saved_head_revision_id !== current.view.saved_head_revision_id ||
      !rows || rows.length !== review.seats.length || rows.some((r,i)=>r.label !== review.seats[i].placeholder_id ||
        r.slot !== review.seats[i].physical_slot_index || r.withdrawn !== review.seats[i].withdrawn_player_id ||
        r.replacement !== review.seats[i].replacement_player_id)) throw invalid()
  return draft
}
