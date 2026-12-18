import {readFileSync} from 'fs'
import {expect, it} from 'vitest'
import {record} from './gen2Managed'
import {readManagedActionEvidence} from './gen2ManagedActionEvidence'
import {readManagedActionSlot} from './gen2ManagedActionSlot'

const capturePath = process.env.SQUASH_SYNTHETIC_ACTION_WIRE_CAPTURE

// Run this file alone with the optional signed *nonempty* Fork capture.
it.skipIf(capturePath === undefined)('reproduces proven signed match, points and next-slot display in both branches', () => {
  if (!capturePath) throw new Error('Supply the owned generated Q/Main Fork capture')
  const capture: unknown = JSON.parse(readFileSync(capturePath, 'utf8'))
  if (!record(capture)) throw new Error('Missing signed wire branches')
  function compare(raw: unknown) {
    if (!record(raw) || !record(raw.full) || !record(raw.action)
      || typeof raw.full.body !== 'string' || typeof raw.action.body !== 'string'
      || raw.full.snapshot !== raw.action.snapshot) throw new Error('Missing exact matching signed read')
    const full: unknown = JSON.parse(raw.full.body)
    const compact: unknown = JSON.parse(raw.action.body)
    if (!record(full) || !record(compact) || !record(full.state) || !Array.isArray(full.state.editions)) {
      throw new Error('Missing nominal live Edition authority')
    }
    expect(compact.edition_evidence).toEqual(full.edition_evidence)
    expect(compact.next_slot).toEqual(full.next_slot)
    const editionIds = new Set<string>(full.state.editions.map((entry: unknown) => {
      if (!record(entry) || !record(entry.edition) || typeof entry.edition.edition_id !== 'string') {
        throw new Error('Missing nominal Edition identity')
      }
      return entry.edition.edition_id
    }))
    const slot = readManagedActionSlot(compact.next_slot, editionIds)
    expect(slot).toEqual(full.next_slot)
    const visible = readManagedActionEvidence(compact.edition_evidence).get('synthetic-neutral-w52')
    return {visible, slot}
  }
  const primary = compare(capture.primary)
  const fork = compare(capture.fork)
  expect(primary.visible).toBeUndefined()
  expect(fork.visible).toBeUndefined()
  expect(primary.slot?.number).toBe(2)
  expect(fork.slot?.number).toBe(3)
})
