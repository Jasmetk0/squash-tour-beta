import {describe,expect,it} from 'vitest'

import type {TourPreview,TourView} from './calendarTour'
import {readWithdrawalOptions,validateWithdrawalReview} from './gen2ManagedWithdrawal'

const week = {season_index:0,week:6,calendar:{schema_version:'native',weeks_per_year:52,
  season_start_year_week:1,start_year:2030,season_count:2}}
const edition = 'synthetic-automatic-entry'
const view = {saved:true,saved_head_revision_id:'head',players:['a','b','c'].map(player_id => ({player_id})),
  state:{week}} as TourView
const preflight = {schema_version:'native_pre_draw_withdrawal_options.v1',edition_id:edition,
  command_id:`native-entry:${edition}:pre-draw-withdrawal`,saved_revision_id:'head',week,
  candidates:[{player_id:'a',field:'main'},{player_id:'b',field:'qualification'},{player_id:'c',field:'reserve'}]}
const field = (direct_main_player_ids:string[],qualification_player_ids:string[],below_qualification_cut_player_ids:string[]) =>
  ({event_id:edition,direct_main_player_ids,qualification_player_ids,below_qualification_cut_player_ids})

describe('Managed withdrawal authority', () => {
  it('only accepts real candidates from the exact selected Saved week and HEAD', () => {
    expect(readWithdrawalOptions(preflight,view)?.candidates).toEqual([
      {id:'a',lane:'main'},{id:'b',lane:'qualification'},{id:'c',lane:'reserve'},
    ])
    for (const bad of [
      {...preflight,saved_revision_id:'settled-elsewhere'},
      {...preflight,week:{...week,week:7}},
      {...preflight,week:{...week,calendar:{...week.calendar,season_count:3}}},
      {...preflight,candidates:[...preflight.candidates,preflight.candidates[0]]},
      {...preflight,candidates:[{player_id:'fabricated',field:'main'}]},
    ]) expect(() => readWithdrawalOptions(bad,view)).toThrow('Saved Draw week')
    expect(() => readWithdrawalOptions(preflight,{...view,saved:false})).toThrow('Saved Draw week')
  })

  it('reviews only the same field, stated reason and exact removed applicants; never invented entrants', () => {
    const options = readWithdrawalOptions(preflight,view)!
    const preview = (overrides:Record<string,unknown> = {}) => ({
      command:{expected_saved_head:'head'},
      impact:{withdrawal_fingerprint:'a'.repeat(64),withdrawal:{
        schema_version:'native_pre_draw_withdrawal.v1',edition_id:edition,source_saved_head:'head',
        withdrawals:[{player_id:'a',reason_category:'illness'}],
        base_field:field(['a'],['b'],['c']),repaired_field:field(['b'],['c'],[]),...overrides,
      }},
    } as unknown as TourPreview)
    expect(validateWithdrawalReview(preview(),options,['a'],'illness').after).toEqual({main:['b'],qualification:['c'],reserve:[]})
    for (const bad of [
      {withdrawals:[{player_id:'a',reason_category:'personal'}]},
      {base_field:field(['b'],['a'],['c'])},
      {repaired_field:field(['b'],['fabricated'],[])},
      {repaired_field:field(['a'],['b'],[])},
    ]) expect(() => validateWithdrawalReview(preview(bad),options,['a'],'illness')).toThrow('eligible players')
  })
})
