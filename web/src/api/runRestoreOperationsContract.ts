/** Closed recovery DTOs. Browser checks bind replies; the server remains the write authority. */
import {
  readComparisonEnvelope, readComparisonBranch, readComparisonRevision
} from './runBranchArchiveComparisonContract'
import type {
  SameRunArchiveComparison, ArchiveBranchComparison, ArchiveRevisionComparison,
  ArchiveComparisonRevisionSide
} from './runBranchArchiveComparisonContract'

export type RunRestoreProfile =
  | 'metadata_existing_run_restore.v1'
  | 'standalone_same_match_existing_run_restore.v1'
  | 'native_same_sporting_viewer_restore.v1'
export type RunRestoreReview = Readonly<{
  schema_version: 'run_existing_restore_review.v1'
  profile: RunRestoreProfile
  run_id: string
  preparation_fingerprint: string
  archive_digest: string
  backup_sha256: string
  target_fingerprint: string
  candidate_fingerprint: string
  return_fingerprint: string
  reviewed_at: string
}>
export type RunRestoreBlocker = Readonly<{code: string; table: string; detail: string}>
export const RUN_RESTORE_PRESERVED_AREAS = [
  'local_follow_and_notification_preferences', 'append_only_saved_storage',
  'consumed_commands_and_identity_reservations', 'other_runs'
] as const
export type RunRestorePreview = RunRestoreReview & Readonly<{
  preview_fingerprint: string
  can_replace: boolean
  blockers: readonly RunRestoreBlocker[]
  preserved_areas: readonly (typeof RUN_RESTORE_PRESERVED_AREAS)[number][]
  working_draft: 'reset_to_clean_archive_heads'
  same_run_comparison: SameRunArchiveComparison | null
}>
export type RunRestorePrepareRequest = Readonly<{
  prepare_request_id: string
  target_run_id: string
  source_archive_digest: string
  source_archive_size_bytes: number
}>
export type RunRestorePreparation = Readonly<{
  schema_version: 'admin_run_restore_preparation.v1'
  operation_id: string
  prepare_request_id: string
  preparation_fingerprint: string
  preview: RunRestorePreview
}>
/** Compact durable pins: no File, local path, consent, or large history collection. */
export type RunRestoreBinding = Readonly<{
  operation_id: string
  prepare_request_id: string
  preview_fingerprint: string
  review: RunRestoreReview
}>
export type RunRestoreReviewRequest = Readonly<{
  preparation_fingerprint: string
  expected_preview_fingerprint: string
}>
type RunRestoreConsent = RunRestoreReviewRequest & Readonly<{
  command_id: string
  explicit_confirmation: true
  operator_label: string
  audit_reason: string
}>
export type RunRestoreConfirmRequest = RunRestoreConsent & Readonly<{reviewed_at: string}>
export type RunRestoreReturnPreviewRequest = RunRestoreReviewRequest & Readonly<{
  replacement_command_id: string
  expected_current_fingerprint: string
}>
export type RunRestoreReturnRequest = RunRestoreConsent & RunRestoreReturnPreviewRequest
export type RunRestoreReturnPreview = Readonly<{
  schema_version: 'admin_run_restore_return_preview.v1'
  operation_id: string
  preview: RunRestoreReturnPreviewRequest & Readonly<{
    schema_version: 'run_existing_restore_return_preview.v1'
    run_id: string
    preview_fingerprint: string
    current_target_fingerprint: string
    can_return: boolean
    blockers: readonly RunRestoreBlocker[]
    preserved_areas: readonly (typeof RUN_RESTORE_PRESERVED_AREAS)[number][]
    working_draft: 'restore_original_working_draft'
  }>
}>
export type RunRestoreResult = Readonly<{
  schema_version: 'run_existing_restore_operation_receipt.v1'
  mode: 'replace_existing_run' | 'return_run_backup'
  status: 'restored' | 'returned'
  command_id: string
  run_id: string
  archive_digest: string
  preparation_fingerprint: string
  preview_fingerprint: string
  before_fingerprint: string
  after_fingerprint: string
  replacement_command_id: string
  review: RunRestoreReview
}>
export type RunRestoreReceipt = Readonly<{
  schema_version: 'admin_run_restore_result.v1'
  operation_id: string
  result: RunRestoreResult
}>
export type RunRestoreErrorDetail = Readonly<{
  code: string
  message: string
  operation_id: string | null
  published: boolean
  blockers: readonly RunRestoreBlocker[]
}>

type Predicate = (value: unknown) => boolean
type Rules<T extends object> = {[Key in keyof T]-?: Predicate}
const record = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null && !Array.isArray(value)
const text = (value: unknown): value is string => typeof value === 'string'
const nonblank: Predicate = value => text(value) && value.trim().length > 0
const identity: Predicate = value => text(value) && value.trim() === value && value.length > 0 && value.length <= 128
const hash: Predicate = value => text(value) && value.length === 64 && /^[0-9a-f]{64}$/.test(value)
const nonce: Predicate = value => text(value) && value.trim() === value && /^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/.test(value)
const commandId: Predicate = value => text(value) && value.length === 97 && /^[0-9a-f]{64}\.[0-9a-f]{32}$/.test(value)
const literal = (expected: unknown): Predicate => value => value === expected
const arrayOf = (rule: Predicate): Predicate => value => Array.isArray(value) && value.every(rule)
const auditText = (limit: number): Predicate => value => text(value) && value.trim().length > 0 && value.length <= limit
const invalid = (): never => {throw new Error('Recovery data does not match the reviewed operation.')}

/** Reject extensions as well as missing fields in these versioned control contracts. */
function matches<T extends object>(value: unknown, rules: Rules<T>): value is T {
  if (!record(value)) return false
  const fields = Object.entries(rules) as [string, Predicate][]
  if (Object.keys(value).length !== fields.length) return false
  return fields.every(([key, check]) => Object.prototype.hasOwnProperty.call(value, key) && check(value[key]))
}
function checked<T extends object>(value: unknown, rules: Rules<T>): T {
  if (!matches(value, rules)) return invalid()
  return value
}
function sameFields(actual: object, expected: object): boolean {
  const values = actual as Record<string, unknown>
  return Object.entries(expected).every(([key, value]) => values[key] === value)
}
function exactFields(value: object, fields: readonly string[]): void {
  if (Object.keys(value).length !== fields.length || fields.some(key => !Object.prototype.hasOwnProperty.call(value, key))) invalid()
}
const timestamp: Predicate = value => {
  if (!text(value) || value.length !== 19 || !/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/.test(value)) return false
  if (value.startsWith('0000-')) return false
  const parsed = new Date(value.replace(' ', 'T') + 'Z')
  if (!Number.isFinite(parsed.valueOf())) return false
  return parsed.toISOString().slice(0, 19).replace('T', ' ') === value
}
const reviewRules: Rules<RunRestoreReview> = {
  schema_version: literal('run_existing_restore_review.v1'),
  profile: value => value === 'metadata_existing_run_restore.v1' ||
    value === 'standalone_same_match_existing_run_restore.v1' ||
    value === 'native_same_sporting_viewer_restore.v1',
  run_id: identity, preparation_fingerprint: hash, archive_digest: hash, backup_sha256: hash,
  target_fingerprint: hash, candidate_fingerprint: hash, return_fingerprint: hash, reviewed_at: timestamp
}
const blockerRules: Rules<RunRestoreBlocker> = {code: nonblank, table: nonblank, detail: nonblank}
const blockers: Predicate = arrayOf(value => matches(value, blockerRules))
const preservedAreas: Predicate = value =>
  Array.isArray(value) && value.length === RUN_RESTORE_PRESERVED_AREAS.length &&
  new Set(value).size === value.length && value.every(area => RUN_RESTORE_PRESERVED_AREAS.includes(area))

export function assertRunRestorePrepareRequest(value: unknown): RunRestorePrepareRequest {
  return checked<RunRestorePrepareRequest>(value, {
    prepare_request_id: nonce, target_run_id: identity, source_archive_digest: hash,
    source_archive_size_bytes: size => Number.isSafeInteger(size) && Number(size) > 0 && Number(size) <= 128 * 1024 * 1024
  })
}
export function assertRunRestoreBinding(value: unknown): RunRestoreBinding {
  return checked<RunRestoreBinding>(value, {
    operation_id: hash, prepare_request_id: nonce, preview_fingerprint: hash,
    review: item => matches(item, reviewRules)
  })
}
function projectedReview(preview: RunRestorePreview): RunRestoreReview {
  return checked(Object.fromEntries(Object.keys(reviewRules).map(key =>
    [key, preview[key as keyof RunRestoreReview]]
  )), reviewRules)
}
export function restoreBinding(value: RunRestorePreparation): RunRestoreBinding {
  return assertRunRestoreBinding({
    operation_id: value.operation_id, prepare_request_id: value.prepare_request_id,
    preview_fingerprint: value.preview.preview_fingerprint, review: projectedReview(value.preview)
  })
}
function requireCommand(operationId: string, value: string): void {
  if (!commandId(value) || value.slice(0, 64) !== operationId) invalid()
}
function requirePins(value: RunRestoreReviewRequest, binding: RunRestoreBinding): void {
  if (!sameFields(value, {
    preparation_fingerprint: binding.review.preparation_fingerprint,
    expected_preview_fingerprint: binding.preview_fingerprint
  })) invalid()
}
const reviewRequestRules: Rules<RunRestoreReviewRequest> = {
  preparation_fingerprint: hash, expected_preview_fingerprint: hash
}
const consentRules: Rules<RunRestoreConsent> = {
  ...reviewRequestRules, command_id: commandId, explicit_confirmation: literal(true),
  operator_label: auditText(160), audit_reason: auditText(1000)
}
const returnRequestRules: Rules<RunRestoreReturnPreviewRequest> = {
  ...reviewRequestRules, replacement_command_id: commandId, expected_current_fingerprint: hash
}
export function assertRunRestoreConfirmRequest(value: unknown, bound: RunRestoreBinding): RunRestoreConfirmRequest {
  const binding = assertRunRestoreBinding(bound)
  const request = checked<RunRestoreConfirmRequest>(value, {...consentRules, reviewed_at: timestamp})
  requirePins(request, binding)
  requireCommand(binding.operation_id, request.command_id)
  if (request.reviewed_at !== binding.review.reviewed_at) invalid()
  return request
}
function requireReturn(request: RunRestoreReturnPreviewRequest, binding: RunRestoreBinding): void {
  requirePins(request, binding)
  requireCommand(binding.operation_id, request.replacement_command_id)
  if (request.expected_current_fingerprint !== binding.review.candidate_fingerprint) invalid()
}
export function assertRunRestoreReturnPreviewRequest(
  value: unknown, bound: RunRestoreBinding
): RunRestoreReturnPreviewRequest {
  const binding = assertRunRestoreBinding(bound)
  const request = checked<RunRestoreReturnPreviewRequest>(value, returnRequestRules)
  requireReturn(request, binding)
  return request
}
export function assertRunRestoreReturnRequest(value: unknown, bound: RunRestoreBinding): RunRestoreReturnRequest {
  const binding = assertRunRestoreBinding(bound)
  const request = checked<RunRestoreReturnRequest>(value, {...consentRules, ...returnRequestRules})
  requireReturn(request, binding)
  requireCommand(binding.operation_id, request.command_id)
  if (request.command_id === request.replacement_command_id) invalid()
  return request
}

/** Full-source comparison is display evidence; it never replaces the immutable recovery pins. */
function revisionStatus(row: ArchiveRevisionComparison): {status: string; reason: string} {
  if (row.archive === null) return {status: 'different', reason: 'target_only'}
  if (row.target === null) return {status: 'different', reason: 'archive_only'}
  return sameFields(row.archive, row.target)
    ? {status: 'match', reason: 'revision_matches'}
    : {status: 'different', reason: 'revision_differs'}
}
function readRevision(value: unknown, ids: Set<string>): ArchiveRevisionComparison {
  const row = readComparisonRevision(value, ids)
  exactFields(row, ['revision_id', 'status', 'reason', 'archive', 'target'])
  if (!identity(row.revision_id) || !sameFields(row, revisionStatus(row))) invalid()
  checkRevisionSide(row.archive)
  checkRevisionSide(row.target)
  return row
}
function checkRevisionSide(side: ArchiveComparisonRevisionSide | null): void {
  if (side === null) return
  exactFields(side, [
    'branch_id', 'sequence', 'parent_revision_id', 'payload_schema_version',
    'content_hash_algorithm', 'content_hash', 'kind', 'created_at'
  ])
  if (!identity(side.branch_id)) invalid()
  if (side.parent_revision_id !== null && !identity(side.parent_revision_id)) invalid()
}
type Side = 'archive' | 'target'
function nextRevision(
  head: string, sequence: number, reached: Set<string>, revisions: Map<string, ArchiveComparisonRevisionSide>
): ArchiveComparisonRevisionSide {
  const revision = revisions.get(head)
  if (!revision || reached.has(head) || revision.sequence !== sequence) return invalid()
  reached.add(head)
  return revision
}
function sideRevisions(branch: ArchiveBranchComparison, side: Side): Map<string, ArchiveComparisonRevisionSide> {
  const revisions = new Map<string, ArchiveComparisonRevisionSide>()
  for (const row of branch.revisions) {
    const value = row[side]
    if (value !== null) revisions.set(row.revision_id, value)
  }
  return revisions
}
function requireLineage(head: string | null, revisions: Map<string, ArchiveComparisonRevisionSide>): void {
  let sequence = revisions.get(head ?? '')?.sequence ?? 0
  const reached = new Set<string>()
  while (head !== null) {
    const revision = nextRevision(head, sequence, reached, revisions)
    head = revision.parent_revision_id
    sequence -= 1
  }
  if (sequence !== 0 || reached.size !== revisions.size) invalid()
}
function sideLineage(branch: ArchiveBranchComparison, side: Side): Map<string, ArchiveComparisonRevisionSide> {
  const revisions = sideRevisions(branch, side)
  const summary = branch[side]
  if (revisions.size !== (summary?.revision_count ?? 0)) return invalid()
  requireLineage(summary?.saved_head_revision_id ?? null, revisions)
  return revisions
}
function branchStatus(row: ArchiveBranchComparison): {status: string; reason: string} {
  if (row.archive === null) return {status: 'different', reason: 'target_only'}
  if (row.target === null) return {status: 'different', reason: 'archive_only'}
  const equal = sameFields(row.archive, row.target) && row.revisions.every(revision => revision.status === 'match')
  return equal ? {status: 'match', reason: 'available_history_matches'}
    : {status: 'different', reason: 'saved_history_differs'}
}
function readBranch(value: unknown, ids: Set<string>): ArchiveBranchComparison {
  const row = readComparisonBranch(value, ids)
  exactFields(row, ['branch_id', 'status', 'reason', 'archive', 'target', 'revisions'])
  if (!identity(row.branch_id)) invalid()
  const revisionIds = new Set<string>()
  const revisions = row.revisions.map(revision => readRevision(revision, revisionIds))
  const result = {...row, revisions}
  if (!sameFields(result, branchStatus(result))) invalid()
  return result
}
type SideContext = {
  owners: Set<string>
  known: Map<string, ArchiveComparisonRevisionSide>
}
function claimSideRevision(id: string, revision: ArchiveComparisonRevisionSide, context: SideContext): void {
  if (!context.owners.has(revision.branch_id)) invalid()
  const previous = context.known.get(id)
  if (previous !== undefined && !sameFields(revision, previous)) invalid()
  context.known.set(id, revision)
}
function checkSideFork(summary: ArchiveBranchComparison[Side], context: SideContext): void {
  if (summary === null) return
  exactFields(summary, [
    'display_name', 'status', 'saved_head_revision_id', 'revision_count',
    'forked_from_branch_id', 'forked_from_saved_revision_id'
  ])
  if (!identity(summary.saved_head_revision_id)) invalid()
  if (summary.forked_from_branch_id !== null && !context.owners.has(summary.forked_from_branch_id)) invalid()
  if (summary.forked_from_saved_revision_id !== null && !context.known.has(summary.forked_from_saved_revision_id)) invalid()
}
function checkComparisonSide(rows: ArchiveBranchComparison[], side: Side): void {
  const context: SideContext = {
    owners: new Set(rows.filter(row => row[side] !== null).map(row => row.branch_id)),
    known: new Map()
  }
  for (const row of rows) {
    sideLineage(row, side).forEach((revision, id) => claimSideRevision(id, revision, context))
  }
  rows.forEach(row => checkSideFork(row[side], context))
}
function checkComparison(value: unknown, runId: string): void {
  if (value === null) return
  const envelope = readComparisonEnvelope(value)
  exactFields(envelope, [
    'schema_version', 'run_id', 'archive_display_name', 'target_display_name',
    'status', 'archive_scope_complete', 'branches'
  ])
  if (envelope.run_id !== runId || envelope.archive_scope_complete !== true) invalid()
  const branchIds = new Set<string>()
  const rows = envelope.branches.map(row => readBranch(row, branchIds))
  checkComparisonSide(rows, 'archive')
  checkComparisonSide(rows, 'target')
  const status = rows.some(row => row.status === 'different') ? 'different' : 'match'
  if (envelope.status !== status) invalid()
}
function readPreview(value: unknown): RunRestorePreview {
  const preview = checked<RunRestorePreview>(value, {
    ...reviewRules, preview_fingerprint: hash, can_replace: item => typeof item === 'boolean',
    blockers, preserved_areas: preservedAreas, working_draft: literal('reset_to_clean_archive_heads'),
    same_run_comparison: item => item === null || record(item)
  })
  if (preview.can_replace !== (preview.blockers.length === 0)) invalid()
  checkComparison(preview.same_run_comparison, preview.run_id)
  return preview
}
function requireOriginalReview(actual: RunRestoreBinding, original: RunRestoreBinding): void {
  if (!sameFields(actual.review, original.review)) invalid()
  if (!sameFields(actual, {
    operation_id: original.operation_id, prepare_request_id: original.prepare_request_id,
    preview_fingerprint: original.preview_fingerprint
  })) invalid()
}
export function assertRunRestorePreparation(
  value: unknown, expected: RunRestorePrepareRequest | RunRestoreBinding
): RunRestorePreparation {
  const result = checked<RunRestorePreparation>(value, {
    schema_version: literal('admin_run_restore_preparation.v1'), operation_id: hash,
    prepare_request_id: nonce, preparation_fingerprint: hash, preview: record
  })
  readPreview(result.preview)
  if (result.preparation_fingerprint !== result.preview.preparation_fingerprint) invalid()
  if ('review' in expected) requireOriginalReview(restoreBinding(result), assertRunRestoreBinding(expected))
  else {
    const source = assertRunRestorePrepareRequest(expected)
    if (!sameFields(result, {prepare_request_id: source.prepare_request_id})) invalid()
    if (!sameFields(result.preview, {run_id: source.target_run_id, archive_digest: source.source_archive_digest})) invalid()
  }
  return result
}
export function assertRunRestoreReturnPreview(
  value: unknown, binding: RunRestoreBinding, request: RunRestoreReturnPreviewRequest
): RunRestoreReturnPreview {
  assertRunRestoreReturnPreviewRequest(request, binding)
  const result = checked<RunRestoreReturnPreview>(value, {
    schema_version: literal('admin_run_restore_return_preview.v1'),
    operation_id: literal(binding.operation_id), preview: record
  })
  const preview = checked<RunRestoreReturnPreview['preview']>(result.preview, {
    ...returnRequestRules, schema_version: literal('run_existing_restore_return_preview.v1'),
    run_id: literal(binding.review.run_id), preview_fingerprint: literal(binding.preview_fingerprint),
    current_target_fingerprint: hash, can_return: item => typeof item === 'boolean', blockers,
    preserved_areas: preservedAreas, working_draft: literal('restore_original_working_draft')
  })
  if (!sameFields(preview, request) || preview.can_return !== (preview.blockers.length === 0)) invalid()
  if (preview.can_return && preview.current_target_fingerprint !== request.expected_current_fingerprint) invalid()
  return result
}

const resultRules: Rules<RunRestoreResult> = {
  schema_version: literal('run_existing_restore_operation_receipt.v1'),
  mode: value => value === 'replace_existing_run' || value === 'return_run_backup',
  status: value => value === 'restored' || value === 'returned',
  command_id: commandId, run_id: identity, archive_digest: hash, preparation_fingerprint: hash,
  preview_fingerprint: hash, before_fingerprint: hash, after_fingerprint: hash,
  replacement_command_id: commandId, review: value => matches(value, reviewRules)
}
type ReceiptOutcome = Pick<RunRestoreResult,
  'mode' | 'status' | 'before_fingerprint' | 'after_fingerprint' | 'replacement_command_id'
>
function receiptOutcome(
  request: RunRestoreConfirmRequest | RunRestoreReturnRequest, binding: RunRestoreBinding
): ReceiptOutcome {
  if ('reviewed_at' in request) {
    assertRunRestoreConfirmRequest(request, binding)
    const review = binding.review
    return {
      mode: 'replace_existing_run', status: 'restored',
      before_fingerprint: review.target_fingerprint, after_fingerprint: review.candidate_fingerprint,
      replacement_command_id: request.command_id
    }
  }
  assertRunRestoreReturnRequest(request, binding)
  const review = binding.review
  return {
    mode: 'return_run_backup', status: 'returned',
    before_fingerprint: review.candidate_fingerprint, after_fingerprint: review.return_fingerprint,
    replacement_command_id: request.replacement_command_id
  }
}
export function assertRunRestoreReceipt(
  value: unknown, binding: RunRestoreBinding, request: RunRestoreConfirmRequest | RunRestoreReturnRequest
): RunRestoreReceipt {
  const outcome = receiptOutcome(request, binding)
  const receipt = checked<RunRestoreReceipt>(value, {
    schema_version: literal('admin_run_restore_result.v1'), operation_id: literal(binding.operation_id),
    result: item => matches(item, resultRules)
  })
  const review = binding.review
  if (!sameFields(receipt.result.review, review)) invalid()
  const expected = {
    ...outcome, command_id: request.command_id,
    run_id: review.run_id, archive_digest: review.archive_digest,
    preparation_fingerprint: review.preparation_fingerprint, preview_fingerprint: binding.preview_fingerprint
  }
  if (!sameFields(receipt.result, expected)) invalid()
  return receipt
}
export function assertRunRestoreError(value: unknown, operationId: string | null): RunRestoreErrorDetail {
  const envelope = checked<{detail: unknown}>(value, {detail: record})
  const detail = checked<RunRestoreErrorDetail>(envelope.detail, {
    code: nonblank, message: nonblank, operation_id: item => item === null || hash(item),
    published: item => typeof item === 'boolean', blockers
  })
  if (detail.operation_id !== null && detail.operation_id !== operationId) invalid()
  return detail
}

/** Python json.dumps(sort_keys=True, ensure_ascii=True) for this flat string-only review. */
export function canonicalRunRestoreReview(value: RunRestoreReview): string {
  const review = checked(value, reviewRules)
  return canonicalStrings(review)
}
export function canonicalRunRestoreNonce(value: string): string {
  if (!nonce(value)) return invalid()
  return canonicalStrings({schema_version: 'run_restore_operation_request.v1', prepare_request_id: value})
}
function canonicalStrings(value: object): string {
  const fields = value as Record<string, string>
  const ordered = Object.fromEntries(Object.keys(fields).sort().map(key => [key, fields[key]]))
  return JSON.stringify(ordered).replace(/[\u007f-\uffff]/g, character =>
    '\\u' + character.charCodeAt(0).toString(16).padStart(4, '0')
  )
}
