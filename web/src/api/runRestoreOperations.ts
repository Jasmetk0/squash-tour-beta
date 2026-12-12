/** Explicit recovery transport. Never retries, regenerates pins, or interprets a reply as fresh consent. */
import {boundedText, MAX_IMPORT_ARCHIVE_BYTES, savedArchiveFileDigest} from './runBranchArchiveImportPreview'
import {
  assertRunRestoreBinding, assertRunRestorePrepareRequest, assertRunRestorePreparation,
  assertRunRestoreConfirmRequest, assertRunRestoreReturnPreviewRequest, assertRunRestoreReturnRequest,
  assertRunRestoreReturnPreview, assertRunRestoreReceipt, assertRunRestoreError,
  canonicalRunRestoreNonce, canonicalRunRestoreReview, restoreBinding
} from './runRestoreOperationsContract'
import type {
  RunRestoreBinding, RunRestoreBlocker, RunRestoreConfirmRequest, RunRestoreErrorDetail,
  RunRestorePreparation, RunRestorePrepareRequest, RunRestoreReceipt, RunRestoreReturnPreview,
  RunRestoreReturnPreviewRequest, RunRestoreReturnRequest
} from './runRestoreOperationsContract'
export * from './runRestoreOperationsContract'

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000').replace(/\/+$/, '')
/** Namespace durable pending state by the actual configured API, not only the UI route. */
export const RUN_RESTORE_API_SCOPE = API_BASE + '/admin/run-archives/restore'
export const RUN_RESTORE_TIMEOUT_MS = 120_000
const MAX_CONTROL_BYTES = 16 * 1024
const MAX_ERROR_BYTES = 64 * 1024

/** Published describes recovery evidence on disk, never proof of a database commit. */
export class RunRestoreOperationError extends Error {
  readonly code: string
  readonly operation_id: string | null
  readonly published: boolean
  readonly blockers: readonly RunRestoreBlocker[]

  constructor(readonly status: number, detail: RunRestoreErrorDetail) {
    super(detail.message)
    this.name = 'RunRestoreOperationError'
    this.code = detail.code
    this.operation_id = detail.operation_id
    this.published = detail.published
    this.blockers = detail.blockers
  }
}
/** Keep the exact pending command: an unreadable or foreign success is not a known rejection. */
export class RunRestoreResponseError extends Error {
  readonly code = 'unverified_restore_response'
  constructor(readonly operation_id: string | null, readonly status: number) {
    super('The recovery reply could not be verified. Keep and retry the original request.')
    this.name = 'RunRestoreResponseError'
  }
}

/** Reuses the existing .sqbranch/128 MiB validation and hashes exact file bytes. */
export const restoreSourceDigest = savedArchiveFileDigest

function checkCancellation(signal?: AbortSignal): void {
  if (signal?.aborted) throw new DOMException('Cancelled', 'AbortError')
}
async function sha256Text(value: string): Promise<string> {
  if (!globalThis.crypto?.subtle) throw new Error('SHA-256 is unavailable in this browser.')
  const digest = await globalThis.crypto.subtle.digest('SHA-256', new TextEncoder().encode(value))
  return Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, '0')).join('')
}
export function runRestoreOperationId(prepareRequestId: string): Promise<string> {
  return sha256Text(canonicalRunRestoreNonce(prepareRequestId))
}
/** Only call for a newly confirmed intent. Retrying transports never call this helper. */
export function newRunRestoreCommandId(operationId: string): string {
  if (typeof operationId !== 'string' || operationId.length !== 64 || !/^[0-9a-f]{64}$/.test(operationId)) throw new Error('Invalid recovery operation ID.')
  if (!globalThis.crypto?.getRandomValues) throw new Error('Secure command identifiers are unavailable.')
  const bytes = globalThis.crypto.getRandomValues(new Uint8Array(16))
  return operationId + '.' + Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('')
}
async function verifyBinding(binding: RunRestoreBinding): Promise<void> {
  const [operationId, fingerprint] = await Promise.all([
    runRestoreOperationId(binding.prepare_request_id), sha256Text(canonicalRunRestoreReview(binding.review))
  ])
  if (operationId !== binding.operation_id || fingerprint !== binding.preview_fingerprint) {
    throw new Error('Recovery pins do not match the original operation and immutable review.')
  }
}
function copyBinding(value: RunRestoreBinding): RunRestoreBinding {
  const checked = assertRunRestoreBinding(value)
  return {...checked, review: {...checked.review}}
}
/** Keep every audit character and field exactly as the caller persisted it. */
function commandBody(value: object): string {
  const body = JSON.stringify(value)
  if (new TextEncoder().encode(body).byteLength > MAX_CONTROL_BYTES) {
    throw new Error('The recovery control request exceeds its size limit.')
  }
  return body
}

type TransportRequest = Readonly<{
  path: string
  body: BodyInit
  mediaType: 'application/json' | 'application/octet-stream'
  expectedStatus: 200 | 201
  operationId: string
}>
function requestControl(signal?: AbortSignal): {signal: AbortSignal; dispose: () => void} {
  const controller = new AbortController()
  const cancel = () => controller.abort()
  signal?.addEventListener('abort', cancel, {once: true})
  if (signal?.aborted) controller.abort()
  const timer = setTimeout(cancel, RUN_RESTORE_TIMEOUT_MS)
  return {
    signal: controller.signal,
    dispose: () => {
      clearTimeout(timer)
      signal?.removeEventListener('abort', cancel)
    }
  }
}
function requireJson(response: Response, operationId: string): void {
  const mediaType = response.headers.get('Content-Type')?.split(';', 1)[0].trim().toLowerCase()
  if (mediaType !== 'application/json') throw new RunRestoreResponseError(operationId, response.status)
}
async function readReplyValue(response: Response, operationId: string): Promise<unknown> {
  const limit = response.ok ? MAX_IMPORT_ARCHIVE_BYTES : MAX_ERROR_BYTES
  try {
    return JSON.parse(await boundedText(response, limit)) as unknown
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new RunRestoreResponseError(operationId, response.status)
  }
}
function rejectReply(response: Response, value: unknown, operationId: string): never {
  let detail: RunRestoreErrorDetail
  try {detail = assertRunRestoreError(value, operationId)}
  catch {throw new RunRestoreResponseError(operationId, response.status)}
  throw new RunRestoreOperationError(response.status, detail)
}
async function readReply(response: Response, request: TransportRequest): Promise<unknown> {
  requireJson(response, request.operationId)
  const value = await readReplyValue(response, request.operationId)
  if (!response.ok) rejectReply(response, value, request.operationId)
  if (response.status !== request.expectedStatus) {
    throw new RunRestoreResponseError(request.operationId, response.status)
  }
  return value
}
async function transport(request: TransportRequest, signal?: AbortSignal): Promise<unknown> {
  checkCancellation(signal)
  const control = requestControl(signal)
  try {
    const response = await fetch(RUN_RESTORE_API_SCOPE + request.path, {
      method: 'POST', headers: {'Content-Type': request.mediaType, Accept: 'application/json'},
      body: request.body, signal: control.signal
    })
    return await readReply(response, request)
  } finally {control.dispose()}
}
function controlRequest(operationId: string, suffix: string, body: string): TransportRequest {
  return {
    path: '/operations/' + operationId + '/' + suffix, operationId, body,
    mediaType: 'application/json', expectedStatus: suffix === 'review' || suffix === 'return-preview' ? 200 : 201
  }
}
async function checkedReply<T>(
  request: TransportRequest, validate: (value: unknown) => T, signal?: AbortSignal
): Promise<T> {
  const value = await transport(request, signal)
  checkCancellation(signal)
  try {return validate(value)}
  catch {throw new RunRestoreResponseError(request.operationId, request.expectedStatus)}
}
async function checkedPreparation(
  request: TransportRequest, expected: RunRestorePrepareRequest | RunRestoreBinding, signal?: AbortSignal
): Promise<RunRestorePreparation> {
  const result = await checkedReply(request, value => assertRunRestorePreparation(value, expected), signal)
  try {await verifyBinding(restoreBinding(result))}
  catch {throw new RunRestoreResponseError(request.operationId, request.expectedStatus)}
  if (result.operation_id !== request.operationId) {
    throw new RunRestoreResponseError(request.operationId, request.expectedStatus)
  }
  checkCancellation(signal)
  return result
}

/** Deliberately uploads only after the selected bytes match the already persisted source binding. */
export async function prepareRunRestore(
  file: File, original: RunRestorePrepareRequest, signal?: AbortSignal
): Promise<RunRestorePreparation> {
  checkCancellation(signal)
  const request = {...assertRunRestorePrepareRequest(original)}
  const digest = await restoreSourceDigest(file, signal)
  if (digest !== request.source_archive_digest || file.size !== request.source_archive_size_bytes) {
    throw new Error('The selected source archive changed. Use the original file for this preparation request.')
  }
  const operationId = await runRestoreOperationId(request.prepare_request_id)
  const query = new URLSearchParams({
    target_run_id: request.target_run_id, prepare_request_id: request.prepare_request_id
  })
  return checkedPreparation({
    path: '/prepare?' + query.toString(), operationId, body: file,
    mediaType: 'application/octet-stream', expectedStatus: 201
  }, request, signal)
}
/** Re-read the same immutable preparation; live blockers may change, its original pins may not. */
export async function reviewRunRestore(
  original: RunRestoreBinding, signal?: AbortSignal
): Promise<RunRestorePreparation> {
  const binding = copyBinding(original)
  await verifyBinding(binding)
  const body = commandBody({
    preparation_fingerprint: binding.review.preparation_fingerprint,
    expected_preview_fingerprint: binding.preview_fingerprint
  })
  return checkedPreparation(controlRequest(binding.operation_id, 'review', body), binding, signal)
}
type CommandContract<Command extends object, Result> = Readonly<{
  suffix: 'confirm' | 'return-preview' | 'return'
  request: (value: unknown, binding: RunRestoreBinding) => Command
  reply: (value: unknown, binding: RunRestoreBinding, request: Command) => Result
}>
async function sendBoundCommand<Command extends object, Result>(
  original: RunRestoreBinding, originalRequest: Command,
  contract: CommandContract<Command, Result>, signal?: AbortSignal
): Promise<Result> {
  const binding = copyBinding(original)
  const request = {...contract.request(originalRequest, binding)}
  const body = commandBody(request)
  await verifyBinding(binding)
  return checkedReply(controlRequest(binding.operation_id, contract.suffix, body),
    value => contract.reply(value, binding, request), signal)
}
/** No File or review call: exact receipt-first retry still works after the bundle is gone. */
export async function confirmRunRestore(
  original: RunRestoreBinding, originalRequest: RunRestoreConfirmRequest, signal?: AbortSignal
): Promise<RunRestoreReceipt> {
  return sendBoundCommand(original, originalRequest, {
    suffix: 'confirm', request: assertRunRestoreConfirmRequest, reply: assertRunRestoreReceipt
  }, signal)
}
export async function previewRunRestoreReturn(
  original: RunRestoreBinding, originalRequest: RunRestoreReturnPreviewRequest, signal?: AbortSignal
): Promise<RunRestoreReturnPreview> {
  return sendBoundCommand(original, originalRequest, {
    suffix: 'return-preview', request: assertRunRestoreReturnPreviewRequest, reply: assertRunRestoreReturnPreview
  }, signal)
}
/** Return uses the replacement's candidate fingerprint, never a later current-state observation. */
export async function returnRunRestoreBackup(
  original: RunRestoreBinding, originalRequest: RunRestoreReturnRequest, signal?: AbortSignal
): Promise<RunRestoreReceipt> {
  return sendBoundCommand(original, originalRequest, {
    suffix: 'return', request: assertRunRestoreReturnRequest, reply: assertRunRestoreReceipt
  }, signal)
}
