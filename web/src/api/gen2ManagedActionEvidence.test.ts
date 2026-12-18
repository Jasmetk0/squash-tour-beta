import {describe, expect, it} from 'vitest'
import {readManagedActionEvidence} from './gen2ManagedActionEvidence'

const played = {match_id: 'old-match', slot: 3, player_a_id: 'retired-one', player_b_id: 'retired-two',
  winner_player_id: 'retired-two', rally_count: 20}
const award = {edition_id: 'closed-other-season', player_id: 'retired-two',
  main_points: 8, qualification_points: 2, stage: 'winner'}
const wire = { 'closed-other-season': {matches: [played], results: [award]} }

describe('compact Edition evidence display', () => {
  it('keeps owned sporting rows even for a closed Edition and reports an unknown slot as null', () => {
    const visible = readManagedActionEvidence(wire).get('closed-other-season')
    expect(visible?.matches).toEqual([played])
    expect(visible?.results).toEqual([{player_id: 'retired-two', main_points: 8, qualification_points: 2, stage: 'winner'}])
    expect(readManagedActionEvidence({'closed-other-season': {
      matches: [{...played, slot: null, rally_count: 0, week: {week: 52}}],
      results: [{...award, qualification_points: 0, schema_version: 'calendar_terminal_edition_result.v1'}],
    }}).get('closed-other-season')?.matches[0]?.slot).toBeNull()
  })
  it('distinguishes missing evidence and true emptiness; never uses inherited object keys', () => {
    const empty = readManagedActionEvidence({})
    expect(empty.size).toBe(0)
    expect(empty.get('constructor')).toBeUndefined()
    expect(empty.get('__proto__')).toBeUndefined()
    expect(() => readManagedActionEvidence(undefined)).toThrow('inconsistent')
    expect(() => readManagedActionEvidence({'closed-other-season': {matches: []}})).toThrow('inconsistent')
  })
  it('rejects duplicate matches or awards, illegal winners, foreign Editions and invented point totals', () => {
    for (const edition of [
      {matches: [played, played], results: [award]},
      {matches: [{...played, winner_player_id: 'not-in-match'}], results: [award]},
      {matches: [{...played, slot: 0}], results: [award]},
      {matches: [{...played, rally_count: -1}], results: [award]},
      {matches: [played], results: [award, award]},
      {matches: [played], results: [{...award, edition_id: 'different-edition'}]},
      {matches: [played], results: [{...award, main_points: Number.MAX_SAFE_INTEGER}]},
      {matches: [played], results: [{...award, qualification_points: -2}]},
    ]) expect(() => readManagedActionEvidence({'closed-other-season': edition})).toThrow('inconsistent')
  })
})
