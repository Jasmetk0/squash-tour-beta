import {readFileSync} from 'fs'
import {expect, it} from 'vitest'
import {record} from './gen2Managed'
import {decodeManagedActionInspection} from './gen2ManagedActionInspection'
import {readManagedActionAux} from './gen2ManagedTour'

const capturePath = process.env.SQUASH_SYNTHETIC_ACTION_WIRE_CAPTURE

it.skipIf(capturePath === undefined)('decodes the actual nonempty signed primary and inherited Fork', () => {
  if (!capturePath) throw Error('Supply a capture from the generated nonempty-Fork witness')
  const capture: unknown = JSON.parse(readFileSync(capturePath, 'utf8'))
  if (!record(capture)) throw Error('Invalid generated Fork wire capture')
  function compare(pair: unknown) {
    if (!record(pair) || !record(pair.scope) || typeof pair.scope.run !== 'string' || typeof pair.scope.branch !== 'string'
      || !record(pair.full) || !record(pair.action) || typeof pair.full.body !== 'string'
      || typeof pair.action.body !== 'string') throw Error('Incomplete generated Fork wire capture')
    const full: unknown = JSON.parse(pair.full.body)
    const action: unknown = JSON.parse(pair.action.body)
    if (!record(full) || !record(action) || !record(full.state) || !Array.isArray(full.state.editions)
      || !Array.isArray(full.players) || !Array.isArray(full.state.rankings)) throw Error('Missing Full evidence')
    const decoded = decodeManagedActionInspection(action, pair.action.snapshot, {
      run: pair.scope.run, branch: pair.scope.branch,
    })
    if (!decoded.ready) throw Error('Expected initialized signed career')
    const ranking = full.state.rankings[full.state.rankings.length - 1]
    const edition = full.state.editions[0]
    expect(full.state.editions).toHaveLength(1)
    if (!record(ranking) || !Array.isArray(ranking.rows) || !record(edition) || !record(edition.edition)
      || !record(edition.draw) || !record(edition.draw.main) || !Array.isArray(edition.draw.main.slots)) {
      throw Error('Nonempty signed roster, current ranking and physical Main Bracket required')
    }
    expect(decoded.savedHead).toBe(full.saved_head_revision_id)
    expect(decoded.draftVersion).toBe(full.draft_version)
    expect(decoded.snapshot).toBe(pair.full.snapshot)
    expect(decoded.week).toEqual(full.state.week)
    expect(decoded.checkpointFingerprint).toBe(full.checkpoint_fingerprint)
    expect(decoded.tourFingerprint).toBe(full.tour_fingerprint)
    expect(decoded.authority.players).toEqual(full.players.map(({player_id, name, status}) => ({player_id, name, status})))
    expect(decoded.currentRanking.rows).toEqual(ranking.rows.map(({player_id, rank, points}) => ({player_id, rank, points})))
    expect(decoded.authority.state.editions).toHaveLength(1)
    const [projected] = decoded.authority.state.editions
    expect(projected.edition).toEqual({edition_id: edition.edition.edition_id, name: edition.edition.name})
    expect(projected.draw).toEqual({kind:'knockout', main:{slots:edition.draw.main.slots.map(
      ({slot_index, entrant_kind, player_id, placeholder_id}) => ({slot_index, entrant_kind, player_id, placeholder_id}),
    )}})
    expect(action.edition_evidence).toEqual(full.edition_evidence)
    expect(action.next_slot).toEqual(full.next_slot)
    const aux = readManagedActionAux(action, decoded.authority)
    expect(aux).toEqual(readManagedActionAux(full, decoded.authority))
    return decoded
  }
  const primary = compare(capture.primary)
  const fork = compare(capture.fork)
  expect(primary.branch).toBe(primary.sportingBranch)
  expect(fork.branch).not.toBe(primary.branch)
  expect(fork.sportingBranch).toBe(primary.sportingBranch)
  expect(fork.savedHead).not.toBe(primary.savedHead)
  expect(fork.snapshot).not.toBe(primary.snapshot)
})
