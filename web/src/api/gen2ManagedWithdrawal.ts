import type {TourPreview, TourView, TourWeek} from './calendarTour'
import {digest, record} from './gen2Managed'

export const withdrawalStage = 'pre-draw-withdrawal'
export const withdrawalReasons = ['injury','illness','personal','travel','ineligible','other'] as const
export type WithdrawalReason = typeof withdrawalReasons[number]
type Lane = 'main'|'qualification'|'reserve'
export type WithdrawalOptions = {
  editionId:string; commandId:string; candidates:{id:string; lane:Lane}[]
}
type Field = Record<Lane,string[]>
export type WithdrawalReview = {before:Field; after:Field; removed:string[]; reason:WithdrawalReason}

export type WithdrawalPosition = Pick<TourView, 'saved' | 'saved_head_revision_id'> & {
  state: {week: TourWeek} | null
  players: readonly Pick<TourView['players'][number], 'player_id'>[]
}

export function readWithdrawalOptions(value:unknown, view:WithdrawalPosition):WithdrawalOptions|undefined {
  if (value === undefined) return
  const fail = () => Error('Withdrawal options do not match the Saved Draw week')
  if (!view.saved || !view.state || !record(value) || value.schema_version !== 'native_pre_draw_withdrawal_options.v1'
    || typeof value.edition_id !== 'string' || !/^synthetic-[a-z0-9][a-z0-9-]{0,62}$/.test(value.edition_id)
    || value.command_id !== `native-entry:${value.edition_id}:${withdrawalStage}`
    || value.saved_revision_id !== view.saved_head_revision_id || !record(value.week)
    || value.week.week !== view.state.week.week || value.week.season_index !== view.state.week.season_index
    || !record(value.week.calendar)
    || !Object.entries(view.state.week.calendar).every(([key,expected]) => record(value.week)
      && record(value.week.calendar) && value.week.calendar[key] === expected)
    || !Array.isArray(value.candidates) || !value.candidates.length) throw fail()
  const owned = new Set(view.players.map(p => p.player_id))
  const seen = new Set<string>()
  const candidates = value.candidates.map((row):WithdrawalOptions['candidates'][number] => {
    if (!record(row) || typeof row.player_id !== 'string' || !owned.has(row.player_id) || seen.has(row.player_id)
      || (row.field !== 'main' && row.field !== 'qualification' && row.field !== 'reserve')) throw fail()
    seen.add(row.player_id)
    return {id:row.player_id,lane:row.field}
  })
  return {editionId:value.edition_id,commandId:value.command_id,candidates}
}

export function validateWithdrawalReview(
  preview:TourPreview, options:WithdrawalOptions, ids:string[], reason:WithdrawalReason,
):WithdrawalReview {
  const fail = () => Error('Withdrawal review did not return the exact eligible players and repaired field')
  if (!record(preview.impact)) throw fail()
  const raw:Record<string,unknown> = preview.impact
  const proof = raw.withdrawal
  if (!digest(raw.withdrawal_fingerprint) || !record(proof) || proof.schema_version !== 'native_pre_draw_withdrawal.v1'
     || proof.edition_id !== options.editionId || proof.source_saved_head !== preview.command.expected_saved_head
     || !Array.isArray(proof.withdrawals) || proof.withdrawals.length !== ids.length
     || !proof.withdrawals.every((row,i) => record(row) && row.player_id === ids[i] && row.reason_category === reason)) throw fail()
  const allowed = new Set(options.candidates.map(row => row.id))
  function readField(value:unknown):Field {
    if (!record(value) || value.event_id !== options.editionId) throw fail()
    const seen = new Set<string>()
    function readRows(rows:unknown):string[] {
      if (!Array.isArray(rows)) throw fail()
      for (const id of rows) {
        if (typeof id !== 'string' || !allowed.has(id) || seen.has(id)) throw fail()
        seen.add(id)
      }
      return rows
    }
    return {main:readRows(value.direct_main_player_ids), qualification:readRows(value.qualification_player_ids),
      reserve:readRows(value.below_qualification_cut_player_ids)}
  }
  const before = readField(proof.base_field)
  const after = readField(proof.repaired_field)
  const lanes = Object.keys(before) as Lane[]
  for (const lane of lanes) {
    if (JSON.stringify(before[lane]) !== JSON.stringify(options.candidates.filter(row => row.lane === lane).map(row => row.id))) throw fail()
  }
  if (JSON.stringify(lanes.flatMap(lane => before[lane]).filter(id => !lanes.some(lane => after[lane].includes(id))).sort())
    !== JSON.stringify(ids)) throw fail()
  return {before,after,removed:ids,reason}
}
