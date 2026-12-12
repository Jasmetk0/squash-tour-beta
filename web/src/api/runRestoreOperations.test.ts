import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest'
import {
  prepareRunRestore, reviewRunRestore, confirmRunRestore, previewRunRestoreReturn, returnRunRestoreBackup,
  RunRestoreOperationError, RunRestoreResponseError, RUN_RESTORE_API_SCOPE, RUN_RESTORE_TIMEOUT_MS,
  newRunRestoreCommandId, runRestoreOperationId
} from './runRestoreOperations'
import {
  restoreBindingFixture, restoreConfirmRequest, restoreFile, restorePreparation, restorePrepareRequest,
  restoreReceipt, restoreReturnPreview, restoreReturnPreviewRequest, restoreReturnRequest,
  restoreOperationId, restorePreviewFingerprint, restoreUnicodeFingerprint, restoreReview
} from '../test/runRestoreFixtures'
import {copySourceDigest} from '../test/archiveCopyFixtures'

const fetchMock = vi.fn()
const hashes = new Map([
  ['abc', copySourceDigest],
  ["{\"prepare_request_id\":\"restore-test-01\",\"schema_version\":\"run_restore_operation_request.v1\"}", restoreOperationId],
  ["{\"archive_digest\":\"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad\",\"backup_sha256\":\"2222222222222222222222222222222222222222222222222222222222222222\",\"candidate_fingerprint\":\"4444444444444444444444444444444444444444444444444444444444444444\",\"preparation_fingerprint\":\"1111111111111111111111111111111111111111111111111111111111111111\",\"profile\":\"metadata_existing_run_restore.v1\",\"return_fingerprint\":\"5555555555555555555555555555555555555555555555555555555555555555\",\"reviewed_at\":\"2026-12-11 12:00:00\",\"run_id\":\"run\",\"schema_version\":\"run_existing_restore_review.v1\",\"target_fingerprint\":\"3333333333333333333333333333333333333333333333333333333333333333\"}", restorePreviewFingerprint],
  ["{\"archive_digest\":\"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad\",\"backup_sha256\":\"2222222222222222222222222222222222222222222222222222222222222222\",\"candidate_fingerprint\":\"4444444444444444444444444444444444444444444444444444444444444444\",\"preparation_fingerprint\":\"1111111111111111111111111111111111111111111111111111111111111111\",\"profile\":\"metadata_existing_run_restore.v1\",\"return_fingerprint\":\"5555555555555555555555555555555555555555555555555555555555555555\",\"reviewed_at\":\"2026-12-11 12:00:00\",\"run_id\":\"Run \\u017d\\u010f\\u00e1r \\u007f \\ud83c\\udfbe\",\"schema_version\":\"run_existing_restore_review.v1\",\"target_fingerprint\":\"3333333333333333333333333333333333333333333333333333333333333333\"}", restoreUnicodeFingerprint]
])
/** WebCrypto is mocked at this unit boundary; input vectors are independent literal Python-canonical bytes. */
const digestMock = vi.fn(async (_algorithm: string, input: BufferSource) => {
  const digest = hashes.get(new TextDecoder().decode(input)) ?? '00'.repeat(32)
  return Uint8Array.from(digest.match(/../g)!.map(byte => Number.parseInt(byte, 16))).buffer
})
const randomMock = vi.fn((bytes: Uint8Array) => bytes.fill(0xa6))
const response = (value: unknown, status = 200) =>
  new Response(JSON.stringify(value), {status, headers: {'Content-Type': 'application/json'}})

function waitingReply(init: RequestInit, phase: 'fetch' | 'body'): Promise<Response> {
  const signal = init.signal!
  const aborted = () => new DOMException('Cancelled', 'AbortError')
  if (phase === 'fetch') {
    return new Promise((_resolve, reject) => signal.addEventListener('abort', () => reject(aborted()), {once: true}))
  }
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      signal.addEventListener('abort', () => controller.error(aborted()), {once: true})
    }
  })
  return Promise.resolve(new Response(body, {headers: {'Content-Type': 'application/json'}}))
}

describe('existing Run recovery transport', () => {
  beforeEach(() => {
    fetchMock.mockReset()
    digestMock.mockClear()
    randomMock.mockClear()
    vi.stubGlobal('fetch', fetchMock)
    vi.stubGlobal('crypto', {subtle: {digest: digestMock}, getRandomValues: randomMock})
  })
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  it('uses all five exact server endpoints and keeps upload metadata out of control bodies', async () => {
    const binding = restoreBindingFixture()
    const file = restoreFile()
    fetchMock.mockResolvedValueOnce(response(restorePreparation(), 201))
    fetchMock.mockResolvedValueOnce(response(restorePreparation()))
    fetchMock.mockResolvedValueOnce(response(restoreReceipt(), 201))
    fetchMock.mockResolvedValueOnce(response(restoreReturnPreview()))
    fetchMock.mockResolvedValueOnce(response(restoreReceipt(restoreReturnRequest()), 201))
    expect(await prepareRunRestore(file, restorePrepareRequest())).toEqual(restorePreparation())
    expect(await reviewRunRestore(binding)).toEqual(restorePreparation())
    expect(await confirmRunRestore(binding, restoreConfirmRequest())).toEqual(restoreReceipt())
    expect(await previewRunRestoreReturn(binding, restoreReturnPreviewRequest())).toEqual(restoreReturnPreview())
    expect(await returnRunRestoreBackup(binding, restoreReturnRequest())).toEqual(restoreReceipt(restoreReturnRequest()))
    const calls = fetchMock.mock.calls as [string, RequestInit][]
    expect(calls.map(([url]) => new URL(url).pathname)).toEqual([
      '/admin/run-archives/restore/prepare',
      ...['review', 'confirm', 'return-preview', 'return'].map(action =>
        '/admin/run-archives/restore/operations/' + binding.operation_id + '/' + action)
    ])
    expect(Object.fromEntries(new URL(calls[0][0]).searchParams)).toEqual({
      target_run_id: 'run', prepare_request_id: restorePrepareRequest().prepare_request_id
    })
    expect(calls[0][1]).toMatchObject({method: 'POST', body: file,
      headers: {'Content-Type': 'application/octet-stream'}})
    expect(calls.slice(1).map(([, init]) => JSON.parse(init.body as string))).toEqual([
      {preparation_fingerprint: binding.review.preparation_fingerprint,
        expected_preview_fingerprint: binding.preview_fingerprint},
      restoreConfirmRequest(), restoreReturnPreviewRequest(), restoreReturnRequest()
    ])
    expect(calls.slice(1).every(([url, init]) =>
      new URL(url).search === '' && (init.headers as Record<string, string>)['Content-Type'] === 'application/json')).toBe(true)
    expect(randomMock).not.toHaveBeenCalled()
  })

  it('checks original source bytes/size and cancellation before any preparation upload', async () => {
    await expect(prepareRunRestore(restoreFile(), {...restorePrepareRequest(),
      source_archive_digest: 'ee'.repeat(32)})).rejects.toThrow(/source archive changed/)
    await expect(prepareRunRestore(restoreFile(), {...restorePrepareRequest(),
      source_archive_size_bytes: 4})).rejects.toThrow(/source archive changed/)
    const controller = new AbortController()
    controller.abort()
    await expect(prepareRunRestore(restoreFile(), restorePrepareRequest(), controller.signal))
      .rejects.toMatchObject({name: 'AbortError'})
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('does not trust a preparation with foreign nonce/Run/source or an unreproducible review digest', async () => {
    const valid = restorePreparation()
    const replies = [
      {...valid, prepare_request_id: 'other-request'},
      {...valid, operation_id: 'ee'.repeat(32)},
      {...valid, preview: {...valid.preview, run_id: 'other-run'}},
      {...valid, preview: {...valid.preview, archive_digest: 'ee'.repeat(32)}},
      {...valid, preview: {...valid.preview, candidate_fingerprint: 'ee'.repeat(32)}}
    ]
    for (const reply of replies) {
      fetchMock.mockResolvedValueOnce(response(reply, 201))
      await expect(prepareRunRestore(restoreFile(), restorePrepareRequest())).rejects.toBeInstanceOf(RunRestoreResponseError)
    }
    expect(fetchMock).toHaveBeenCalledTimes(replies.length)
  })

  it('accepts fresh live blockers without changing the externally pinned review', async () => {
    const valid = restorePreparation()
    const blocked = {...valid, preview: {...valid.preview, can_replace: false,
      blockers: [{code: 'target_busy', table: 'full_simulation_execution_leases', detail: 'Writer lease held.'}]}}
    fetchMock.mockResolvedValueOnce(response(blocked))
    expect(await reviewRunRestore(restoreBindingFixture())).toEqual(blocked)
    expect(fetchMock).toHaveBeenCalledOnce()
  })

  it('replays the exact persisted confirmation after a lost reply without File or review discovery', async () => {
    const request = {...restoreConfirmRequest(), operator_label: '  Alice  ', audit_reason: '\nSpecific audit\n'}
    const saved = JSON.stringify(request)
    fetchMock.mockRejectedValueOnce(new Error('Connection lost after commit'))
    fetchMock.mockResolvedValueOnce(response(restoreReceipt(request), 201))
    await expect(confirmRunRestore(restoreBindingFixture(), request)).rejects.toThrow(/Connection lost/)
    expect(await confirmRunRestore(JSON.parse(JSON.stringify(restoreBindingFixture())), JSON.parse(saved)))
      .toEqual(restoreReceipt(request))
    const [first, second] = fetchMock.mock.calls as [string, RequestInit][]
    expect(second[0]).toBe(first[0])
    expect(first[1].body).toBe(saved)
    expect(second[1].body).toBe(saved)
    expect(new URL(second[0]).pathname.endsWith('/confirm')).toBe(true)
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it('freezes the values sent before await even when the caller edits its objects during transport', async () => {
    const request = {...restoreConfirmRequest()}
    const binding = {...restoreBindingFixture(), review: {...restoreReview()}}
    const originalBody = JSON.stringify(request)
    fetchMock.mockImplementationOnce(() => {
      request.command_id = restoreReturnRequest().command_id
      binding.review.reviewed_at = '2026-12-12 12:00:00'
      return Promise.resolve(response(restoreReceipt(), 201))
    })
    expect(await confirmRunRestore(binding, request)).toEqual(restoreReceipt())
    expect(fetchMock.mock.calls[0][1].body).toBe(originalBody)
  })

  it('retries the exact return against its original parent/current pin, without re-reading the bundle', async () => {
    const request = restoreReturnRequest()
    const saved = JSON.stringify(request)
    fetchMock.mockRejectedValueOnce(new Error('Reply lost'))
    fetchMock.mockResolvedValueOnce(response(restoreReceipt(request), 201))
    await expect(returnRunRestoreBackup(restoreBindingFixture(), request)).rejects.toThrow(/Reply lost/)
    expect(await returnRunRestoreBackup(restoreBindingFixture(), JSON.parse(saved))).toEqual(restoreReceipt(request))
    const calls = fetchMock.mock.calls as [string, RequestInit][]
    expect(calls.map(([, init]) => init.body)).toEqual([saved, saved])
    expect(calls.every(([url]) => new URL(url).pathname.endsWith('/return'))).toBe(true)
  })

  it('refuses altered persisted pins or return current-state substitution before fetching', async () => {
    const binding = restoreBindingFixture()
    await expect(confirmRunRestore({...binding, preview_fingerprint: 'ee'.repeat(32)},
      {...restoreConfirmRequest(), expected_preview_fingerprint: 'ee'.repeat(32)})).rejects.toThrow(/pins/)
    await expect(returnRunRestoreBackup(binding, {...restoreReturnRequest(),
      expected_current_fingerprint: 'ee'.repeat(32)})).rejects.toThrow()
    expect(fetchMock).not.toHaveBeenCalled()
  })

  const unverifiedReplies: [string, () => Response][] = [
    ['wrong success status', () => response(restoreReceipt(), 200)],
    ['foreign receipt', () => response({...restoreReceipt(), operation_id: 'ee'.repeat(32)}, 201)],
    ['HTML success', () => new Response('<html>proxy</html>', {status: 201, headers: {'Content-Type': 'text/html'}})],
    ['broken JSON', () => new Response('{"result":', {status: 201, headers: {'Content-Type': 'application/json'}})],
    ['non-JSON server error', () => new Response('Gateway timeout', {status: 503})],
    ['foreign structured error', () => response({detail: {code: 'target_busy', message: 'Busy',
      operation_id: 'ee'.repeat(32), published: false, blockers: []}}, 409)],
    ['oversized error', () => new Response('{}', {status: 503,
      headers: {'Content-Type': 'application/json', 'Content-Length': String(64 * 1024 + 1)}})]
  ]
  it.each(unverifiedReplies)('keeps %s uncertain instead of inventing a failed commit', async (_label, reply) => {
    fetchMock.mockResolvedValueOnce(reply())
    await expect(confirmRunRestore(restoreBindingFixture(), restoreConfirmRequest()))
      .rejects.toBeInstanceOf(RunRestoreResponseError)
    expect(fetchMock).toHaveBeenCalledOnce()
  })

  it('preserves strict structured operation errors and their evidence-publication flag', async () => {
    const detail = {code: 'operation_incomplete', message: 'Keep the original operation.',
      operation_id: restoreOperationId, published: true,
      blockers: [{code: 'coverage_unknown', table: 'future_table', detail: 'Ownership is unresolved.'}]}
    fetchMock.mockResolvedValueOnce(response({detail}, 409))
    await expect(prepareRunRestore(restoreFile(), restorePrepareRequest())).rejects.toMatchObject({
      name: 'RunRestoreOperationError', status: 409, ...detail
    })
    fetchMock.mockResolvedValueOnce(response({detail: {...detail, published: false}}, 503))
    await expect(confirmRunRestore(restoreBindingFixture(), restoreConfirmRequest()))
      .rejects.toBeInstanceOf(RunRestoreOperationError)
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it.each(['fetch', 'body'] as const)('retains the 120-second %s transport budget', async phase => {
    vi.useFakeTimers()
    fetchMock.mockImplementation((_url, init: RequestInit) => waitingReply(init, phase))
    const pending = reviewRunRestore(restoreBindingFixture())
    const rejected = expect(pending).rejects.toMatchObject({name: 'AbortError'})
    await vi.advanceTimersByTimeAsync(0)
    expect(fetchMock).toHaveBeenCalledOnce()
    const signal = (fetchMock.mock.calls[0][1] as RequestInit).signal!
    await vi.advanceTimersByTimeAsync(RUN_RESTORE_TIMEOUT_MS - 1)
    expect(signal.aborted).toBe(false)
    await vi.advanceTimersByTimeAsync(1)
    await rejected
    expect(signal.aborted).toBe(true)
  })

  it('forwards cancellation during a command and does not submit an automatic retry', async () => {
    const controller = new AbortController()
    fetchMock.mockImplementation((_url, init: RequestInit) => waitingReply(init, 'fetch'))
    const pending = confirmRunRestore(restoreBindingFixture(), restoreConfirmRequest(), controller.signal)
    const rejected = expect(pending).rejects.toMatchObject({name: 'AbortError'})
    await vi.waitFor(() => expect(fetchMock).toHaveBeenCalledOnce())
    controller.abort()
    await rejected
    expect(fetchMock).toHaveBeenCalledOnce()
  })

  it('uses canonical Unicode review bytes and creates command IDs only when explicitly requested', async () => {
    const binding = {...restoreBindingFixture(), preview_fingerprint: restoreUnicodeFingerprint,
      review: {...restoreReview(), run_id: 'Run Žďár \u007f 🎾'}}
    const request = {...restoreConfirmRequest(), expected_preview_fingerprint: restoreUnicodeFingerprint}
    fetchMock.mockResolvedValueOnce(response(restoreReceipt(request, binding), 201))
    expect(await confirmRunRestore(binding, request)).toEqual(restoreReceipt(request, binding))
    expect(await runRestoreOperationId(restorePrepareRequest().prepare_request_id)).toBe(restoreOperationId)
    expect(newRunRestoreCommandId(restoreOperationId)).toBe(restoreOperationId + '.' + 'a6'.repeat(16))
    expect(randomMock).toHaveBeenCalledOnce()
    expect(() => newRunRestoreCommandId(restoreOperationId + '\n')).toThrow()
    expect(RUN_RESTORE_API_SCOPE).toContain('/admin/run-archives/restore')
  })
})
