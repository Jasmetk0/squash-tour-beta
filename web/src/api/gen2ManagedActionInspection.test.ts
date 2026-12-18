import {describe, expect, it} from 'vitest'
import {decodeManagedActionInspection} from './gen2ManagedActionInspection'
import {readManagedActionAux} from './gen2ManagedTour'

const token = '1'.repeat(64)
const checkpoint = '2'.repeat(64)
const tour = '3'.repeat(64)
const scope = {run: 'run-id', branch: 'branch-id'}
const calendar = {schema_version: 'run_calendar.v1', weeks_per_year: 52, season_start_year_week: 1,
  start_year: 2026, season_count: 3}
const date = {season_index: 1, week: 18}

function fixture() {
  return {
    schema_version: 'gen2_calendar_tour_action_inspection.v1',
    run_id: scope.run, branch_id: scope.branch, saved_head_revision_id: 'saved-head',
    draft_version: 3, saved: false, can_initialize: false, run_calendar: calendar,
    checkpoint_fingerprint: checkpoint, tour_fingerprint: tour, players: [],
    transition_blockers: ['draft'], season_transition_blockers: ['draft', 'outside-boundary'],
    saved_completed_seasons: [0], edition_evidence: {},
    action_state: {run_id: scope.run, branch_id: scope.branch, week: {...date, calendar},
      checkpoint_fingerprint: checkpoint, editions: []},
    current_ranking: {schema_version: 'calendar_official_ranking_candidate.v1',
      run_id: scope.run, branch_id: scope.branch, run_calendar: calendar, week: date,
      input_fingerprint: '4'.repeat(64), previous_fingerprint: '5'.repeat(64),
      policy: {policy_id: 'official', best_n: 15, tie_break_version: 'result_profile_age_previous_token.v1'},
      rows: [{rank: 1, player_id: 'player-1', points: 0, counted_results: [], disciplinary_zeros: []}]},
  }
}

function reject(payload: unknown, snapshot: unknown = token, requested = scope) {
  expect(() => decodeManagedActionInspection(payload, snapshot, requested)).toThrow('Invalid Managed Tour action inspection')
}

describe('private Managed Tour action inspection wire', () => {
  it('retains exact live scope, token, position and current ranking without inventing history', () => {
    const dto = fixture()
    const decoded = decodeManagedActionInspection(dto, token, {...scope, snapshot: token})
    expect(decoded).toMatchObject({ready: true, saved: false, run: scope.run, branch: scope.branch,
      sportingBranch: scope.branch, snapshot: token, savedHead: 'saved-head', draftVersion: 3,
      checkpointFingerprint: checkpoint, tourFingerprint: tour, week: dto.action_state.week,
      transitionBlockers: ['draft'], seasonTransitionBlockers: ['draft', 'outside-boundary'],
      currentRanking: {week: date, policy: {policy_id:'official', best_n:15},
        rows: [{rank: 1, player_id:'player-1', points:0}]}})
    expect(decoded).not.toHaveProperty('state')
    expect(decoded).not.toHaveProperty('history')
  })

  it('accepts authentic inherited sporting scope and a publication with its original shorter horizon', () => {
    const dto = fixture()
    const owner = 'signed-sporting-branch'
    dto.action_state.branch_id = owner
    dto.current_ranking.branch_id = owner
    dto.current_ranking.run_calendar = {...calendar, season_count: 2}
    expect(decodeManagedActionInspection({...dto, sporting_branch_id: owner}, token, scope)).toMatchObject({
      branch: scope.branch, sportingBranch: owner, ready: true,
    })
    // An omitted pointer/sporting alias must not allow an unrelated branch.
    reject(dto)
    reject({...dto, sporting_branch_id: 'different-sporting-branch'})
  })

  it('refuses a wrong or mixed envelope, including full-authority history fields', () => {
    const dto = fixture()
    reject({...dto, schema_version: 'calendar_tour_inspection.v1'})
    reject({...dto, state: null})
    for (const key of ['rankings', 'receipts', 'transitions']) {
      reject({...dto, [key]: []})
      reject({...dto, action_state: {...dto.action_state, [key]: []}})
    }
    reject({...dto, action_state: {...dto.action_state, schema_version: 'calendar_tour_authority.v2'}})
  })

  it('requires a single exact token and matching requested and duplicated scope/positions', () => {
    const dto = fixture()
    reject(dto, null)
    reject(dto, token + ', ' + token)
    expect(() => decodeManagedActionInspection(dto, token, {...scope, snapshot: tour})).toThrow()
    reject(dto, token, {...scope, branch: 'other'})
    reject({...dto, saved_head_revision_id: '..'})
    reject({...dto, draft_version: -1})
    reject({...dto, action_state: {...dto.action_state, run_id: 'different-run'}})
    reject({...dto, action_state: {...dto.action_state, checkpoint_fingerprint: tour}})
    reject({...dto, action_state: {...dto.action_state, week: {...date, calendar: {...calendar, start_year: 2000}}}})
  })

  it('rejects absent, shifted, malformed or foreign current ranking', () => {
    const dto = fixture()
    reject({...dto, current_ranking: undefined})
    reject({...dto, current_ranking: null})
    const ranking = dto.current_ranking
    for (const changes of [
      {schema_version: 'official_ranking_snapshot.v1'}, {branch_id: 'foreign'}, {run_id: 'foreign'},
      {week: {...date, week: 17}}, {run_calendar: {...calendar, season_count: 1}},
      {run_calendar: {...calendar, season_count: 4}}, {run_calendar: {...calendar, start_year: 2000}},
      {rows: [{...ranking.rows[0], rank: 2}]},
      {rows: [...ranking.rows, {...ranking.rows[0], rank: 2}]},
    ]) reject({...dto, current_ranking: {...ranking, ...changes}})
  })

  it('recognizes explicit nulls only as a non-ready Tour position', () => {
    const dto = {...fixture(), action_state: null, current_ranking: null, tour_fingerprint: null}
    expect(decodeManagedActionInspection(dto, token, scope)).toMatchObject({ready: false, canInitialize: false})
    expect(decodeManagedActionInspection({...dto, can_initialize: true}, token, scope)).toMatchObject({
      ready:false, canInitialize:true, checkpointFingerprint: checkpoint,
    })
    expect(decodeManagedActionInspection({...dto, checkpoint_fingerprint:null}, token, scope)).toMatchObject({
      ready:false, checkpointFingerprint:null,
    })
    reject({...dto, checkpoint_fingerprint:null, can_initialize:true})
    reject({...dto, current_ranking:undefined})
    reject({...dto, current_ranking:fixture().current_ranking})
    reject({...dto, saved:true})
  })
})


describe('compact roster and physical Edition authority', () => {
  const tournament = 'synthetic-qmain'
  const owner = {run_id: scope.run, branch_id: scope.branch, event_id: tournament}
  const slots = [
    {slot_index: 1, entrant_kind: 'player', player_id: 'a', placeholder_id: null},
    {slot_index: 2, entrant_kind: 'qualifier_placeholder', player_id: null, placeholder_id: 'Q1'},
    {slot_index: 3, entrant_kind: 'lucky_loser_placeholder', player_id: null, placeholder_id: 'LL1'},
    {slot_index: 4, entrant_kind: 'bye', player_id: null, placeholder_id: null},
  ]
  const draw = {schema_version: 'tournament_draw_authority.v2', ...owner,
    main: {draw_type: 'main', bracket_size: 4, slots}}
  const roster = [{player_id: 'a', name: 'A', status: 'active'}, {player_id: 'r', name: 'R', status: 'retired'}]
  const edition = {edition_id: tournament, name: 'Fixture Q/Main', schema_version: 'calendar_tournament_edition.v4'}
  const rounds = (week: number) => ({week: {calendar, season_index: 1, week}, slot: 3})
  const cross = {schema_version: 'native_canonical_draw_binding.v4', saved_revision_id: 'older-head', calendar,
    schedule: {schema_version: 'knockout_run_round_schedule.v1', calendar, qualification: [rounds(18)], main: [rounds(19)]}}
  const group = {schema_version: 'native_group_draw.v1',
    format: {schema_version: 'tournament_format_authority.v1', ...owner},
    topology: {schema_version: 'tournament_topology_authority.v1', ...owner},
    schedule: {schema_version: 'tournament_group_match_schedule_authority.v1', ...owner}}
  function wire(editions: unknown[], players: unknown = roster) {
    const dto = fixture()
    return {...dto, players, saved: true, action_state: {...dto.action_state, editions}}
  }

  it('feeds exact physical slots and roster into shared aux, keeping repeated cross-week slots distinct', () => {
    const dto = wire([{edition, draw, canonical_binding: cross}])
    const position = decodeManagedActionInspection(dto, token, scope)
    if (!position.ready) throw Error('Expected verified live position')
    expect(position.authority.players).toEqual(roster)
    expect(position.authority.state.editions[0]).toEqual({edition: {edition_id: tournament, name: edition.name},
      draw: {kind: 'knockout', main: {slots}}, schedule: {kind: 'run-positions',
        qualification: [rounds(18)], main: [rounds(19)]}})
    expect(readManagedActionAux({post_draw_withdrawal_review: {saved_root: checkpoint, editions: {
      [tournament]: {draw_fingerprint: tour, physical_main_slots: [1, 2, 3, 4]},
    }}}, position.authority).postDrawSelectors).toEqual([
      {editionId: tournament, savedRoot: checkpoint, draw: tour, slots: [1, 2, 3, 4]},
    ])
  })

  it('retains explicit no-draw and group cases without inventing Main slots; accepts same-week schedule', () => {
    const same = {...cross, schema_version: 'native_canonical_draw_binding.v3', schedule: {
      schema_version: 'native_canonical_round_schedule.v1', qualification: [1, 2], main: [3, 4],
    }}
    const position = decodeManagedActionInspection(wire([{edition, draw: null, canonical_binding: null}]), token, scope)
    if (!position.ready) throw Error('Expected live no-draw position')
    expect(position.authority.state.editions[0]).toMatchObject({draw: null, schedule: null})
    const grouped = decodeManagedActionInspection(wire([{edition: {...edition, schema_version: 'calendar_tournament_edition.v3'}, draw: group}]), token, scope)
    if (!grouped.ready) throw Error('Expected live group position')
    expect(grouped.authority.state.editions[0].draw).toEqual({kind: 'group'})
    const singleWeek = decodeManagedActionInspection(wire([{edition, draw, canonical_binding: same}]), token, scope)
    if (!singleWeek.ready) throw Error('Expected live same-week position')
    expect(singleWeek.authority.state.editions[0].schedule).toEqual({kind: 'same-week', qualification: [1, 2], main: [3, 4]})
  })

  it('rejects ambiguous roster, missing draw, foreign scope, invented slot semantics and bad cadence', () => {
    const row = {edition, draw, canonical_binding: cross}
    reject(wire([row], [...roster, roster[0]]))
    reject(wire([row], [{...roster[0], player_id: ' '}]))
    reject(wire([row], [{...roster[0], status: 'invented'}]))
    reject(wire([row], [{...roster[0], name: ' '}]))
    reject(wire([row, row]))
    reject(wire([{edition:{...edition, schema_version:'calendar_tournament_edition.v0'}, draw}]))
    reject(wire([{edition}]))
    reject(wire([{edition, draw: {...draw, branch_id: 'foreign'}}]))
    reject(wire([{edition, draw: {...group, topology: {...group.topology, event_id: 'different'}}}]))
    reject(wire([{edition, draw: {...group, main: draw.main}}]))
    for (const wrong of [
      {...slots[0], slot_index: 0}, {...slots[0], entrant_kind: 'reserve'},
      {...slots[0], player_id: null}, {...slots[0], placeholder_id:'Q1'},
    ]) reject(wire([{edition, draw: {...draw, main: {...draw.main, slots: [wrong, ...slots.slice(1)]}}}]))
    reject(wire([{...row, canonical_binding: {...cross, schedule: {...cross.schedule, main: [rounds(18)]}}}]))
    reject(wire([{...row, canonical_binding: {...cross, schedule: {...cross.schedule, main: [
      {week: {calendar, season_index: 2, week: 1}, slot: 3},
    ]}}}]))
  })
})
