import {readFileSync} from 'fs'
import {expect, it} from 'vitest'
import {record} from './gen2Managed'
import {readManagedActionEvidence} from './gen2ManagedActionEvidence'

const capturePath = process.env.SQUASH_SYNTHETIC_ACTION_WIRE_CAPTURE

it.skipIf(capturePath === undefined)('decodes genuinely published Q/Main match and point evidence', () => {
  if (!capturePath) throw new Error('Supply the capture from the signed published profile witness')
  const capture: unknown = JSON.parse(readFileSync(capturePath, 'utf8'))
  if (!record(capture) || typeof capture.edition !== 'string' || typeof capture.full !== 'string'
    || typeof capture.action !== 'string') throw new Error('Malformed generated published witness')
  const full: unknown = JSON.parse(capture.full)
  const action: unknown = JSON.parse(capture.action)
  if (!record(full) || !record(action)) throw new Error('Missing signed published data')
  expect(action.edition_evidence).toEqual(full.edition_evidence)
  const visible = readManagedActionEvidence(action.edition_evidence).get(capture.edition)
  if (!visible) throw new Error('Published evidence absent')
  expect(visible.matches).toHaveLength(6)
  expect(visible.results).toHaveLength(7)
  expect(visible.matches.every(match => match.rally_count > 0 && match.slot !== null)).toBe(true)
  expect(visible.results.some(row => row.main_points + row.qualification_points > 0)).toBe(true)
})
