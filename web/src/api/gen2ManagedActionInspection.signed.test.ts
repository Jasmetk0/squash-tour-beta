import {readFileSync} from 'fs'
import {expect, it} from 'vitest'
import {record} from './gen2Managed'
import {decodeManagedActionInspection} from './gen2ManagedActionInspection'

const capturePath = process.env.SQUASH_SYNTHETIC_ACTION_WIRE_CAPTURE

// No long-lived fixture, HTTP server or files are part of ordinary Vitest.
// The opt-in producer is the signed Managed SQLite Python contract test.
it.skipIf(capturePath === undefined)('decodes the exact signed Managed HTTP clean and dirty bodies', () => {
  if (!capturePath) throw Error('Supply the capture produced by the signed Managed HTTP witness')
  const captured: unknown = JSON.parse(readFileSync(capturePath, 'utf8'))
  if (!record(captured) || !record(captured.scope) || typeof captured.scope.run !== 'string'
    || typeof captured.scope.branch !== 'string') throw Error('Malformed signed wire capture')
  const expected = {run: captured.scope.run, branch: captured.scope.branch}
  function decode(response: unknown) {
    if (!record(response) || typeof response.body !== 'string') throw Error('Missing signed HTTP response text')
    const payload: unknown = JSON.parse(response.body)
    const decoded = decodeManagedActionInspection(payload, response.snapshot, expected)
    if (!decoded.ready) throw Error('The signed fixture must contain initialized Tour state')
    expect(decoded.snapshot).toBe(response.snapshot)
    expect(decoded.payload).toBe(payload)
    return decoded
  }
  const clean = decode(captured.clean)
  const dirty = decode(captured.dirty)

  expect(clean.saved).toBe(true)
  expect(clean.week.week).toBe(1)
  expect(dirty.saved).toBe(false)
  expect(dirty.week.week).toBe(2)
  expect(dirty.draftVersion).toBe(clean.draftVersion + 1)
  expect(dirty.branch).toBe(clean.branch)
  expect(dirty.savedHead).toBe(clean.savedHead)
  expect(dirty.snapshot).not.toBe(clean.snapshot)
  expect(clean.authority.players.length).toBeGreaterThan(0)
  expect(dirty.authority.players).toEqual(clean.authority.players)
  expect(clean.authority.state.editions).toEqual([])
  expect(dirty.authority.state.editions).toEqual([])
  expect(clean.currentRanking.week).toEqual({season_index: clean.week.season_index, week: clean.week.week})
  expect(dirty.currentRanking.week).toEqual({season_index: dirty.week.season_index, week: dirty.week.week})
})
