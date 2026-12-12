/** Compact recovery control state. File bytes and Saved history stay on the server. */
import {
  RUN_RESTORE_API_SCOPE, assertRunRestoreBinding, assertRunRestorePrepareRequest,
  assertRunRestoreConfirmRequest, assertRunRestoreReturnRequest, assertRunRestoreReceipt,
  type RunRestoreBinding, type RunRestorePrepareRequest, type RunRestoreConfirmRequest,
  type RunRestoreReturnRequest, type RunRestoreReceipt
} from '../api/runRestoreOperations'

export type RestoreReplacement = Readonly<{
  request: RunRestoreConfirmRequest
  receipt: RunRestoreReceipt
}>
export type RestoreStoredData =
  | Readonly<{stage: 'prepare'; request: RunRestorePrepareRequest}>
  | Readonly<{stage: 'rejected'; request: RunRestorePrepareRequest; code: string; operation_id: string | null; published: boolean}>
  | Readonly<{stage: 'review'; binding: RunRestoreBinding}>
  | Readonly<{stage: 'confirm'; binding: RunRestoreBinding; request: RunRestoreConfirmRequest}>
  | Readonly<{stage: 'restored'; binding: RunRestoreBinding; replacement: RestoreReplacement}>
  | Readonly<{stage: 'return'; binding: RunRestoreBinding; replacement: RestoreReplacement; request: RunRestoreReturnRequest}>
  | Readonly<{stage: 'returned'; binding: RunRestoreBinding; replacement: RestoreReplacement; request: RunRestoreReturnRequest; receipt: RunRestoreReceipt}>
export type RestoreStoredRecord = RestoreStoredData & Readonly<{
  schema_version: 'admin_run_restore_pending.v1'
  api_scope: string
}>
export type RestorePendingSnapshot = Readonly<{
  record: RestoreStoredRecord | null
  serialized: string | null
  error: string | null
}>
export const RESTORE_PENDING_KEY = 'squash-engine:restore-pending:v1:' + RUN_RESTORE_API_SCOPE
export const RESTORE_STORAGE_LOCK = RESTORE_PENDING_KEY
/** This is a character bound on compact control JSON, not an archive/history quota. */
export const MAX_RESTORE_PENDING_CHARACTERS = 32 * 1024
const commonFields = ['schema_version', 'api_scope', 'stage']
const pendingStages = new Set(['prepare', 'confirm', 'return'])

function object(value: unknown): Record<string, unknown> {
  if (typeof value !== 'object' || value === null) {
    throw new Error('Invalid stored recovery control record.')
  }
  if (Array.isArray(value)) throw new Error('Invalid stored recovery control record.')
  return value as Record<string, unknown>
}
function fields(value: Record<string, unknown>, expected: readonly string[]): void {
  if (Object.keys(value).length !== expected.length) throw new Error('Unexpected stored recovery fields.')
  if (expected.some(key => !Object.prototype.hasOwnProperty.call(value, key))) {
    throw new Error('Incomplete stored recovery record.')
  }
}
function freeze<T>(value: T): T {
  if (typeof value !== 'object' || value === null) return value
  Object.values(value).forEach(freeze)
  return Object.freeze(value)
}
function replacement(value: unknown, binding: RunRestoreBinding): RestoreReplacement {
  const item = object(value)
  fields(item, ['request', 'receipt'])
  const request = assertRunRestoreConfirmRequest(item.request, binding)
  const receipt = assertRunRestoreReceipt(item.receipt, binding, request)
  return {request, receipt}
}
function returnRequest(
  value: unknown, binding: RunRestoreBinding, original: RestoreReplacement
): RunRestoreReturnRequest {
  const request = assertRunRestoreReturnRequest(value, binding)
  if (request.replacement_command_id !== original.receipt.result.command_id) {
    throw new Error('Stored return does not identify its original replacement.')
  }
  if (request.expected_current_fingerprint !== original.receipt.result.after_fingerprint) {
    throw new Error('Stored return changed its reviewed target.')
  }
  return request
}
function readPrepare(item: Record<string, unknown>): RestoreStoredData {
  fields(item, [...commonFields, 'request'])
  return {stage: 'prepare', request: assertRunRestorePrepareRequest(item.request)}
}
function rejectedOperationId(value: unknown): string | null {
  if (value === null) return null
  if (typeof value !== 'string') throw new Error('Invalid rejected operation identity.')
  if (!/^[0-9a-f]{64}$/.test(value)) throw new Error('Invalid rejected operation identity.')
  return value
}
function readRejected(item: Record<string, unknown>): RestoreStoredData {
  fields(item, [...commonFields, 'request', 'code', 'operation_id', 'published'])
  if (typeof item.code !== 'string' || !/^[a-z][a-z0-9_]{0,127}$/.test(item.code)) {
    throw new Error('Invalid stored preparation rejection.')
  }
  const operationId = rejectedOperationId(item.operation_id)
  if (typeof item.published !== 'boolean') throw new Error('Invalid publication observation.')
  return {stage: 'rejected', request: assertRunRestorePrepareRequest(item.request),
    code: item.code, operation_id: operationId, published: item.published}
}
function readReview(item: Record<string, unknown>): RestoreStoredData {
  fields(item, [...commonFields, 'binding'])
  return {stage: 'review', binding: assertRunRestoreBinding(item.binding)}
}
function readConfirm(item: Record<string, unknown>): RestoreStoredData {
  fields(item, [...commonFields, 'binding', 'request'])
  const binding = assertRunRestoreBinding(item.binding)
  return {stage: 'confirm', binding, request: assertRunRestoreConfirmRequest(item.request, binding)}
}
function readRestored(item: Record<string, unknown>): RestoreStoredData {
  fields(item, [...commonFields, 'binding', 'replacement'])
  const binding = assertRunRestoreBinding(item.binding)
  return {stage: 'restored', binding, replacement: replacement(item.replacement, binding)}
}
function readReturn(item: Record<string, unknown>): RestoreStoredData {
  fields(item, [...commonFields, 'binding', 'replacement', 'request'])
  const binding = assertRunRestoreBinding(item.binding)
  const original = replacement(item.replacement, binding)
  return {stage: 'return', binding, replacement: original,
    request: returnRequest(item.request, binding, original)}
}
function readReturned(item: Record<string, unknown>): RestoreStoredData {
  fields(item, [...commonFields, 'binding', 'replacement', 'request', 'receipt'])
  const binding = assertRunRestoreBinding(item.binding)
  const original = replacement(item.replacement, binding)
  const request = returnRequest(item.request, binding, original)
  return {stage: 'returned', binding, replacement: original, request,
    receipt: assertRunRestoreReceipt(item.receipt, binding, request)}
}
const readers = new Map<string, (item: Record<string, unknown>) => RestoreStoredData>([
  ['prepare', readPrepare], ['rejected', readRejected], ['review', readReview],
  ['confirm', readConfirm], ['restored', readRestored], ['return', readReturn], ['returned', readReturned]
])
function readStoredEnvelope(serialized: string): Record<string, unknown> {
  if (serialized.length > MAX_RESTORE_PENDING_CHARACTERS) throw new Error('Stored recovery record is too large.')
  const item = object(JSON.parse(serialized) as unknown)
  if (item.schema_version !== 'admin_run_restore_pending.v1' || item.api_scope !== RUN_RESTORE_API_SCOPE) {
    throw new Error('Stored recovery record belongs to a different API or version.')
  }
  return item
}
export function parseRestorePending(serialized: string): RestoreStoredRecord {
  const item = readStoredEnvelope(serialized)
  const reader = typeof item.stage === 'string' ? readers.get(item.stage) : undefined
  if (!reader) throw new Error('Unknown stored recovery stage.')
  return freeze({...reader(item), schema_version: 'admin_run_restore_pending.v1' as const, api_scope: RUN_RESTORE_API_SCOPE})
}
export function readRestorePending(): RestorePendingSnapshot {
  let serialized: string | null = null
  try {
    serialized = localStorage.getItem(RESTORE_PENDING_KEY)
    return {record: serialized === null ? null : parseRestorePending(serialized), serialized, error: null}
  } catch (cause) {
    const error = cause instanceof Error ? cause.message : String(cause)
    return {record: null, serialized, error}
  }
}
export function restoreSnapshotLocksSource(snapshot: RestorePendingSnapshot): boolean {
  if (snapshot.error !== null) return true
  return snapshot.record !== null && pendingStages.has(snapshot.record.stage)
}
function encode(data: RestoreStoredData): string {
  const serialized = JSON.stringify({
    ...data, schema_version: 'admin_run_restore_pending.v1', api_scope: RUN_RESTORE_API_SCOPE
  })
  parseRestorePending(serialized)
  return serialized
}
function retainedIdentity(record: RestoreStoredRecord | null): string | null {
  if (record?.stage === 'rejected') return record.request.prepare_request_id
  if (record?.stage === 'restored') return record.binding.operation_id
  if (record?.stage === 'returned') return record.binding.operation_id
  return null
}
function retainPreviousEvidence(snapshot: RestorePendingSnapshot, next: RestoreStoredData): void {
  const identity = retainedIdentity(snapshot.record)
  if (identity === retainedIdentity({...next, schema_version: 'admin_run_restore_pending.v1', api_scope: RUN_RESTORE_API_SCOPE})) return
  if (identity === null) return
  const key = RESTORE_PENDING_KEY + ':completed:' + identity
  localStorage.setItem(key, snapshot.serialized!)
  if (localStorage.getItem(key) !== snapshot.serialized) throw new Error('The previous recovery evidence could not be retained.')
}
/** The only replacement of active state is one atomic setItem, always before a write request. */
function writeActiveRecord(previous: RestorePendingSnapshot, data: RestoreStoredData): RestorePendingSnapshot {
  if (previous.error !== null) throw new Error('Resolve the unreadable recovery record before starting another operation.')
  if (localStorage.getItem(RESTORE_PENDING_KEY) !== previous.serialized) {
    throw new Error('Recovery state changed in another page. Reload before continuing.')
  }
  const serialized = encode(data)
  retainPreviousEvidence(previous, data)
  localStorage.setItem(RESTORE_PENDING_KEY, serialized)
  if (localStorage.getItem(RESTORE_PENDING_KEY) !== serialized) {
    throw new Error('The recovery request could not be durably retained.')
  }
  return {record: parseRestorePending(serialized), serialized, error: null}
}

/** Serialize only the short compare-and-write section across same-origin tabs for this API. */
async function storageLock<T>(write: () => T): Promise<T> {
  if (!globalThis.navigator?.locks?.request) {
    throw new Error('Web Locks are unavailable. Recovery control writes require cross-page storage coordination.')
  }
  return navigator.locks.request(RESTORE_STORAGE_LOCK, {mode: 'exclusive'}, write)
}
export function saveRestorePending(
  previous: RestorePendingSnapshot, data: RestoreStoredData
): Promise<RestorePendingSnapshot> {
  return storageLock(() => writeActiveRecord(previous, data))
}

export type RetainedRestoreChoice = Readonly<{key: string; record: RestoreStoredRecord; serialized: string}>
export type RetainedRestores = Readonly<{choices: readonly RetainedRestoreChoice[]; error: string | null}>
function readRetainedChoice(key: string): RetainedRestoreChoice {
  const serialized = localStorage.getItem(key)
  if (serialized === null) throw new Error('A retained recovery record disappeared.')
  const record = parseRestorePending(serialized)
  const identity = retainedIdentity(record)
  if (identity === null) throw new Error('An unfinished request was stored as completed evidence.')
  if (key !== RESTORE_PENDING_KEY + ':completed:' + identity) throw new Error('A retained operation has a different storage identity.')
  return {key, record, serialized}
}
/** A small operation picker uses only previously retained compact controls, never server history. */
export function readRetainedRestores(): RetainedRestores {
  const choices: RetainedRestoreChoice[] = []
  try {
    for (let index = 0; index < localStorage.length; index += 1) {
      const key = localStorage.key(index)
      if (!key?.startsWith(RESTORE_PENDING_KEY + ':completed:')) continue
      choices.push(readRetainedChoice(key))
    }
    return {choices, error: null}
  } catch (cause) {
    return {choices, error: cause instanceof Error ? cause.message : String(cause)}
  }
}
function activateRetainedRecord(previous: RestorePendingSnapshot, key: string): RestorePendingSnapshot {
  if (restoreSnapshotLocksSource(previous)) throw new Error('Resolve the pending recovery command first.')
  const found = readRetainedRestores()
  if (found.error) throw new Error(found.error)
  const choice = found.choices.find(item => item.key === key)
  if (!choice) throw new Error('The retained operation is no longer available.')
  return writeActiveRecord(previous, choice.record)
}
export function selectRetainedRestore(previous: RestorePendingSnapshot, key: string): Promise<RestorePendingSnapshot> {
  return storageLock(() => activateRetainedRecord(previous, key))
}
