import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest'
import {
  MAX_RESTORE_PENDING_CHARACTERS, RESTORE_PENDING_KEY, parseRestorePending,
  readRestorePending, readRetainedRestores, restoreSnapshotLocksSource,
  saveRestorePending, selectRetainedRestore, type RestoreStoredData
} from './SavedRunArchiveRestorePending'
import {stubRestoreStorageLocks} from '../test/runRestoreStorageLocks'
import {
  restoreBindingFixture, restoreConfirmRequest, restorePrepareRequest,
  restoreReceipt, restoreReturnRequest
} from '../test/runRestoreFixtures'

beforeEach(() => {
  vi.restoreAllMocks()
  localStorage.clear()
  stubRestoreStorageLocks()
})
afterEach(() => vi.unstubAllGlobals())

function replacement() {
  const request = restoreConfirmRequest()
  return {request, receipt: restoreReceipt(request)}
}
function stored(data: RestoreStoredData) {
  return saveRestorePending(readRestorePending(), data)
}
function differentOperation() {
  // Structurally bound storage fixture; no mocked record is used as server authority.
  const binding = restoreBindingFixture()
  const changed = {...binding, operation_id: '98'.repeat(32), prepare_request_id: 'restore-test-02',
    review: {...binding.review, run_id: 'second-run'}}
  const request = {...restoreConfirmRequest(), command_id: changed.operation_id + '.' + '03'.repeat(16)}
  return {stage: 'restored' as const, binding: changed,
    replacement: {request, receipt: restoreReceipt(request, changed)}}
}

describe('durable compact recovery controls', () => {
  it('distinguishes no record from unreadable recovery evidence', async () => {
    expect(readRestorePending()).toEqual({record: null, serialized: null, error: null})
    localStorage.setItem(RESTORE_PENDING_KEY, '{broken')
    const snapshot = readRestorePending()
    expect(snapshot.serialized).toBe('{broken')
    expect(snapshot.error).toBeTruthy()
    expect(restoreSnapshotLocksSource(snapshot)).toBe(true)
  })

  it('round trips every supported stage without a File, comparison or consent state', async () => {
    const binding = restoreBindingFixture()
    const original = replacement()
    const request = restoreReturnRequest()
    const values: RestoreStoredData[] = [
      {stage: 'prepare', request: restorePrepareRequest()},
      {stage: 'rejected', request: restorePrepareRequest(), code: 'operation_incomplete',
        operation_id: binding.operation_id, published: true},
      {stage: 'review', binding},
      {stage: 'confirm', binding, request: original.request},
      {stage: 'restored', binding, replacement: original},
      {stage: 'return', binding, replacement: original, request},
      {stage: 'returned', binding, replacement: original, request, receipt: restoreReceipt(request)}
    ]
    for (const data of values) {
      const snapshot = await stored(data)
      expect(parseRestorePending(snapshot.serialized!)).toEqual(snapshot.record)
      expect(snapshot.serialized).not.toContain('same_run_comparison')
      expect(snapshot.serialized).not.toContain('can_replace')
      expect(snapshot.serialized).not.toContain('"consent"')
      expect(Object.isFrozen(snapshot.record)).toBe(true)
    }
  })

  it('clones and deeply freezes the accepted request before the caller can change it', async () => {
    const request = {...restoreConfirmRequest()}
    const snapshot = await stored({stage: 'confirm', binding: restoreBindingFixture(), request})
    request.audit_reason = 'changed after storage'
    expect(snapshot.record?.stage).toBe('confirm')
    if (snapshot.record?.stage !== 'confirm') throw new Error('Expected pending confirm')
    expect(snapshot.record.request.audit_reason).toBe(restoreConfirmRequest().audit_reason)
    expect(Object.isFrozen(snapshot.record.request)).toBe(true)
    expect(Object.isFrozen(snapshot.record.binding.review)).toBe(true)
  })

  it.each([
    ['unknown stage', (value: Record<string, unknown>) => {value.stage = 'toString'}],
    ['extra field', (value: Record<string, unknown>) => {value.path = '/tmp/foreign'}],
    ['wrong version', (value: Record<string, unknown>) => {value.schema_version = 'admin_run_restore_pending.v2'}],
    ['different API', (value: Record<string, unknown>) => {value.api_scope = 'http://other.invalid/admin/run-archives/restore'}],
    ['missing binding', (value: Record<string, unknown>) => {delete value.binding}]
  ] as const)('rejects %s instead of silently clearing controls', async (_, mutate) => {
    const snapshot = await stored({stage: 'review', binding: restoreBindingFixture()})
    const value = JSON.parse(snapshot.serialized!) as Record<string, unknown>
    mutate(value)
    localStorage.setItem(RESTORE_PENDING_KEY, JSON.stringify(value))
    expect(readRestorePending().error).toBeTruthy()
    expect(restoreSnapshotLocksSource(readRestorePending())).toBe(true)
  })

  it('rejects a foreign command and a return disconnected from its retained replacement', async () => {
    const binding = restoreBindingFixture()
    await expect(stored({stage: 'confirm', binding,
      request: {...restoreConfirmRequest(), command_id: '99'.repeat(32) + '.' + '01'.repeat(16)}
    })).rejects.toThrow()
    expect(readRestorePending().record).toBeNull()
    await expect(stored({stage: 'return', binding, replacement: replacement(),
      request: {...restoreReturnRequest(), replacement_command_id: binding.operation_id + '.' + '09'.repeat(16)}
    })).rejects.toThrow()
    expect(readRestorePending().record).toBeNull()
  })

  it('rejects oversized records and inaccessible storage explicitly', async () => {
    expect(() => parseRestorePending(' '.repeat(MAX_RESTORE_PENDING_CHARACTERS + 1))).toThrow('too large')
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {throw new Error('Storage disabled')})
    expect(readRestorePending().error).toContain('Storage disabled')
    expect(restoreSnapshotLocksSource(readRestorePending())).toBe(true)
  })

  it('does not replace the exact pending request when storing its receipt fails', async () => {
    const binding = restoreBindingFixture()
    const original = replacement()
    const pending = await stored({stage: 'confirm', binding, request: original.request})
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {throw new Error('Quota exhausted')})
    await expect(saveRestorePending(pending, {stage: 'restored', binding, replacement: original})).rejects.toThrow('Quota')
    expect(readRestorePending()).toEqual(pending)
  })

  it('refuses to overwrite a record changed by another page', async () => {
    const old = await stored({stage: 'review', binding: restoreBindingFixture()})
    await stored({stage: 'confirm', binding: restoreBindingFixture(), request: restoreConfirmRequest()})
    const pending = localStorage.getItem(RESTORE_PENDING_KEY)
    await expect(saveRestorePending(old, {stage: 'prepare', request: restorePrepareRequest()})).rejects.toThrow('another page')
    expect(localStorage.getItem(RESTORE_PENDING_KEY)).toBe(pending)
  })

  it('retains both completed operations while switching the active return controls', async () => {
    const first = {stage: 'restored' as const, binding: restoreBindingFixture(), replacement: replacement()}
    await stored(first)
    await stored({stage: 'prepare', request: {...restorePrepareRequest(), prepare_request_id: 'restore-test-02'}})
    const second = await stored(differentOperation())
    const choices = readRetainedRestores().choices
    expect(choices).toHaveLength(1)
    const active = await selectRetainedRestore(second, choices[0].key)
    expect(active.record).toMatchObject(first)
    const all = readRetainedRestores()
    expect(all.error).toBeNull()
    expect(all.choices).toHaveLength(2)
    expect(all.choices.some(item => item.record.stage === 'restored' &&
      item.record.binding.review.run_id === 'second-run')).toBe(true)
  })

  it('cannot switch away from any unresolved write or accept a foreign retained key', async () => {
    await stored({stage: 'restored', binding: restoreBindingFixture(), replacement: replacement()})
    const pending = await stored({stage: 'prepare', request: {...restorePrepareRequest(), prepare_request_id: 'next'}})
    const choice = readRetainedRestores().choices[0]
    await expect(selectRetainedRestore(pending, choice.key)).rejects.toThrow('pending')
    expect(readRestorePending()).toEqual(pending)
    localStorage.setItem(RESTORE_PENDING_KEY + ':completed:foreign-key', choice.serialized)
    expect(readRetainedRestores().error).toContain('different storage identity')
  })
  it('serializes competing writes from the same reviewed snapshot and retains the winner', async () => {
    const binding = restoreBindingFixture()
    const reviewed = await stored({stage: 'review', binding})
    const first = restoreConfirmRequest()
    const second = {...first, command_id: binding.operation_id + '.' + '09'.repeat(16)}
    const writes = await Promise.allSettled([
      saveRestorePending(reviewed, {stage: 'confirm', binding, request: first}),
      saveRestorePending(reviewed, {stage: 'confirm', binding, request: second})
    ])
    expect(writes[0].status).toBe('fulfilled')
    expect(writes[1].status).toBe('rejected')
    const winner = readRestorePending()
    expect(winner.record).toMatchObject({stage: 'confirm', request: first})
    await saveRestorePending(winner, {stage: 'restored', binding,
      replacement: {request: first, receipt: restoreReceipt(first)}})
    expect(readRestorePending().record).toMatchObject({stage: 'restored',
      replacement: {request: first, receipt: restoreReceipt(first)}})
  })

  it('fails closed without cross-page Web Locks instead of using a get/set fallback', async () => {
    vi.stubGlobal('navigator', {locks: undefined})
    await expect(stored({stage: 'prepare', request: restorePrepareRequest()})).rejects.toThrow('Web Locks')
    expect(localStorage.getItem(RESTORE_PENDING_KEY)).toBeNull()
  })

})
