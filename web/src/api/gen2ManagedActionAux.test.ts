import {expect, it} from 'vitest'
import {readManagedActionAux} from './gen2ManagedTour'

const edition = 'synthetic-managed-draw'
const digest = 'a'.repeat(64)
const week = {season_index: 0, week: 5, calendar: {schema_version: 'run_calendar.v1',
  weeks_per_year: 52, season_start_year_week: 1, start_year: 2026, season_count: 2}}
const authority = {
  run_id: 'run', branch_id: 'branch', saved_head_revision_id: 'head', saved: true,
  players: [{player_id: 'a'}],
  state: {week, editions: [{edition: {edition_id: edition}, draw: {main: {slots: [
    {slot_index: 1, player_id: 'a', entrant_kind: 'player', placeholder_id: null},
  ]}}}]},
}
const withdrawal = {schema_version: 'native_pre_draw_withdrawal_options.v1', edition_id: edition,
  command_id: `native-entry:${edition}:pre-draw-withdrawal`, saved_revision_id: 'head', week,
  candidates: [{player_id: 'a', field: 'main'}]}
const draw = {edition_id: edition, stage: 'draw', command_id: `native-entry:${edition}:draw`}

it('reads operation evidence from a verified position without a full Tour history', () => {
  const proof = {pending_auto_entry: draw, pre_draw_withdrawal_options: withdrawal,
    draft_promotion: {edition_id: edition, state: 'ready_for_entry'},
    post_draw_withdrawal_review: {saved_root: digest,
      editions: {[edition]: {draw_fingerprint: digest, physical_main_slots: [1]}}}}
  expect(readManagedActionAux(proof, authority)).toEqual({
    pendingAutoEntry: draw, withdrawalOptions: {editionId: edition, commandId: withdrawal.command_id,
      candidates: [{id: 'a', lane: 'main'}]},
    postDrawSelectors: [{editionId: edition, savedRoot: digest, draw: digest, slots: [1]}],
  })
  expect(readManagedActionAux({}, authority)).toEqual({})
  expect(() => readManagedActionAux({...proof, pending_auto_entry: undefined}, authority)).toThrow('owned pending Draw')
  expect(() => readManagedActionAux({...proof, draft_promotion: {}}, authority)).toThrow('Edition Draft status')
  expect(() => readManagedActionAux(proof, {...authority, players: []})).toThrow('Saved Draw week')
  expect(() => readManagedActionAux(proof, {...authority, state: {...authority.state, editions: []}}))
    .toThrow('loaded Saved Tour')
})

it('binds portfolio ordinal and Draft recovery to the same current authority', () => {
  const portfolio = {edition_id: 'entry-portfolio', stage: 'decide', command_id: 'native-portfolio:decide:4:2',
    data: {schema_version: 'native_entry_portfolio_slot.v1', stage: 'decide', ordinal: 2, edition_id: null}}
  const recovery = {schema_version: 'gen2_admin_draft_recovery.v1', status: 'verified_working_draft',
    entries: 1, saved_head_revision_id: 'head'}
  const proof = {pending_auto_entry: portfolio, draft_recovery: recovery}
  const draft = {...authority, saved: false}
  expect(readManagedActionAux(proof, draft)).toEqual({
    pendingPortfolioEntry: {command_id: portfolio.command_id, data: portfolio.data},
    draftRecovery: {status: 'verified_working_draft', entries: 1},
  })
  expect(() => readManagedActionAux(proof, {...draft, state: {...draft.state, week: {...week, week: 6}}}))
    .toThrow('exact Run position')
  expect(() => readManagedActionAux(proof, {...draft, saved_head_revision_id: 'other'})).toThrow('Saved position')
})
