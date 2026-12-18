import {readFileSync} from 'fs'
import {afterEach, expect, it, vi} from 'vitest'
import {record} from './gen2Managed'
import {inspectManagedAction} from './gen2ManagedActionRead'

const capturePath = process.env.SQUASH_SYNTHETIC_ACTION_WIRE_CAPTURE
afterEach(() => vi.unstubAllGlobals())

it.skipIf(capturePath === undefined)('reads the actual signed Fork wire through the scoped optional transport', async () => {
  if (!capturePath) throw new Error('Supply the copied generated Q/Main Fork capture')
  const capture: unknown = JSON.parse(readFileSync(capturePath, 'utf8'))
  if (!record(capture) || !record(capture.fork) || !record(capture.fork.scope)
    || typeof capture.fork.scope.run !== 'string' || typeof capture.fork.scope.branch !== 'string'
    || !record(capture.fork.action) || typeof capture.fork.action.body !== 'string'
    || typeof capture.fork.action.snapshot !== 'string') throw new Error('Missing owned Fork wire')
  const {run, branch} = capture.fork.scope
  const {body, snapshot} = capture.fork.action
  const fetch = vi.fn(async (_path: string) => new Response(body,
    {headers: {'Content-Type': 'application/json', 'X-Gen2-Managed-Snapshot': snapshot}}))
  vi.stubGlobal('fetch', fetch)
  const result = await inspectManagedAction({run, branch, snapshot})
  if (!result.inspection.ready || !('nextSlot' in result)) throw new Error('Signed Fork not initialized')
  expect(result.inspection.branch).toBe(branch)
  expect(result.inspection.sportingBranch).not.toBe(branch)
  expect(result.inspection.saved).toBe(true)
  expect(result.nextSlot?.number).toBe(3)
  expect(result.editionEvidence.size).toBe(0)
  expect(fetch).toHaveBeenCalledTimes(1)
  expect(fetch.mock.calls[0]?.[0]).toBe(`/admin/gen2/runs/${run}/branches/${branch}/calendar-tour/action-inspection`)
  await expect(inspectManagedAction({run, branch, snapshot: '0'.repeat(64)})).rejects.toThrow('Invalid Managed Tour action inspection')
  expect(fetch).toHaveBeenCalledTimes(2)
})
