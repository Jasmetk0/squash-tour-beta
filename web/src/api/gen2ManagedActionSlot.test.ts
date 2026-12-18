import {describe, expect, it} from 'vitest'
import {readManagedActionSlot} from './gen2ManagedActionSlot'

const editions = new Set(['ordinary', 'cross-week'])
const schema = 'calendar_global_slot_inspection.v1'
const match = (match_id: string, player_a_id: string | null, player_b_id: string | null, edition_id = 'ordinary') =>
  ({match_id, edition_id, player_a_id, player_b_id, completed: false})
const wire = {
  schema_version: schema, number: 2, completed: 0, remaining: 4, snapshot_fingerprint: null,
  matches: [
    match('a', 'one', 'two'),
    match('b', 'one', 'three', 'cross-week'),
    {...match('c', 'two', 'four'), completion: 'walkover'},
    match('d', null, null, 'cross-week'),
  ],
  blockers: ['group_tie_resolution_required:cross-week'],
  conflicts: [{player_id: 'one', match_ids: ['a', 'b']}],
}

describe('compact Managed shared-slot display', () => {
  it('retains the real conflict without mistaking a walkover or unfilled matchup for another conflict', () => {
    expect(readManagedActionSlot(wire, editions)).toEqual(wire)
    expect(readManagedActionSlot(null, editions)).toBeNull()
  })
  it('keeps signed completed slots and ignores a genuine explicit empty slot', () => {
    const completed = {
      ...wire, remaining: 0, completed: 1, blockers: [], conflicts: [], snapshot_fingerprint: 'a'.repeat(64),
      matches: [{...wire.matches[0], completed: true, winner_player_id: 'two'}],
    }
    expect(readManagedActionSlot(completed, editions)).toEqual(completed)
    expect(readManagedActionSlot({...wire, remaining: 0, matches: [], blockers: [], conflicts: []}, editions)?.matches).toEqual([])
  })
  it('rejects absent/mixed wire fields, impossible matches and any missing or invented conflicts', () => {
    const cases = [
      undefined,
      {...wire, schema_version: 'calendar_tour_inspection.v1'},
      {...wire, blockers: undefined},
      {...wire, conflicts: []},
      {...wire, conflicts: [{player_id: 'two', match_ids: ['a', 'c']}]},
      {...wire, conflicts: [{player_id: 'one', match_ids: ['a', 'a']}]},
      {...wire, conflicts: [{player_id: 'one', match_ids: ['a', 'd']}]},
      {...wire, remaining: 3},
      {...wire, completed: 1, remaining: 3},
      {...wire, matches: [wire.matches[0], ...wire.matches.slice(0, 3)]},
      {...wire, matches: [match('a', 'one', 'two', 'accepted-elsewhere'), ...wire.matches.slice(1)]},
      {...wire, matches: [match('a', 'one', null), ...wire.matches.slice(1)]},
      {...wire, matches: [match('a', 'two', 'two'), ...wire.matches.slice(1)]},
      {...wire, matches: [{...wire.matches[0], winner_player_id: 'two'}, ...wire.matches.slice(1)]},
      {...wire, completed: 1, remaining: 3,
        matches: [{...wire.matches[0], completed: true, winner_player_id: 'unrelated'}, ...wire.matches.slice(1)]},
    ]
    for (const candidate of cases) expect(() => readManagedActionSlot(candidate, editions)).toThrow('inconsistent')
  })
})
