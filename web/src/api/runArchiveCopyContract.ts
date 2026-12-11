/** File-bound supported archive copy DTOs. The backend remains the authority for conversion and provenance. */
import type {SavedBranchImportPreview, SavedBranchImportConflict} from './runBranchArchiveImportPreview'

export type ArchiveCopyAdapter = 'metadata_only_archive_copy.v1' | 'standalone_match_archive_copy.v1' |
  'standalone_match_archive_copy.v2'
const COPY_ADAPTERS: ReadonlySet<unknown> = new Set([
  'metadata_only_archive_copy.v1','standalone_match_archive_copy.v1','standalone_match_archive_copy.v2'
])

export type ArchiveCopyRequest = {
  commandId: string
  targetDisplayName?: string
  createdAt?: string
}
export type ArchiveCopyIdentity = {
  kind: 'run' | 'branch' | 'revision' | 'audit' | 'checkpoint' | 'draft'
  source_id: string
  target_id: string
}
export type ArchiveCopyPlan = {
  schema_version: 'run_archive_copy_identity_plan.v1'
  stage: 'identity_planning_only'
  archive_digest: string
  archive_size_bytes: number
  source_run_id: string
  source_format: string
  source_scope: string
  command_id: string
  target_run_id: string
  target_display_name: string
  identities: ArchiveCopyIdentity[]
  plan_fingerprint: string
}
export type ArchiveCopyCandidate = {
  archive_digest: string
  archive_size_bytes: number
  boundary_revision_id: string
  boundary_audit_id: string
  source_canonical_digest: string
  origin_manifest_digest: string
  run_id: string
  display_name: string
  viewer_branch_id: string
  selected_branch_id: string
  saved_head_revision_id: string
  branch_count: number
  revision_count: number
}
export type ArchiveCopyPreview = {
  schema_version: 'run_archive_metadata_copy_preview.v1'
  copy_adapter?: ArchiveCopyAdapter
  command_id: string
  created_at: string
  target_display_name: string
  source: {archive_digest: string; archive_size_bytes: number; run_id: string; display_name: string}
  plan: ArchiveCopyPlan
  candidate: ArchiveCopyCandidate
  target_conflicts: SavedBranchImportConflict[]
  can_copy: boolean
  preview_fingerprint: string
}
export type ArchiveCopyReceipt = {
  schema_version: 'run_archive_metadata_copy_receipt.v1'
  command_id: string
  created_at: string
  source_archive_digest: string
  source_run_id: string
  plan_fingerprint: string
  preview_fingerprint: string
  archive_digest: string
  source_canonical_digest: string
  origin_manifest_digest: string
  run_id: string
  display_name: string
  selected_branch_id: string
  saved_head_revision_id: string
  viewer_branch_id: string
  boundary_revision_id: string
  boundary_audit_id: string
  copied_branch_ids: string[]
  copied_revision_ids: string[]
}

type Rule = (value: unknown) => boolean
type Rules<T extends object> = {[Key in keyof T]-?: Rule}
const record = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null && !Array.isArray(value)
const nonempty = (value: unknown): value is string =>
  typeof value === 'string' && value.trim().length > 0
const identity: Rule = value => nonempty(value) && value.length <= 128 && value.trim() === value
const name: Rule = value => nonempty(value) && value.length <= 256 && value.trim() === value
const positive: Rule = value => Number.isSafeInteger(value) && (value as number) > 0
const hash: Rule = value => typeof value === 'string' && /^[0-9a-f]{64}$/.test(value)
const literal = (expected: string): Rule => value => value === expected
const timestamp: Rule = value => nonempty(value) && value.length >= 19 && value.length <= 32 && Number.isFinite(Date.parse(value))
const arrayOf = (rule: Rule): Rule => value => Array.isArray(value) && value.every(rule)
const invalid = (): never => {throw new Error('The copy review does not match the selected archive and copy command.')}

function shape<T extends object>(rules: Rules<T>): (value: unknown) => value is T {
  const fields = Object.entries(rules) as [string, Rule][]
  return (value: unknown): value is T =>
    record(value) && fields.every(([key, check]) => check(value[key]))
}
const copyIdentity = shape<ArchiveCopyIdentity>({
  kind: value => typeof value === 'string' && ['run','branch','revision','audit','checkpoint','draft'].includes(value),
  source_id: identity, target_id: identity
})
const plan = shape<ArchiveCopyPlan>({
  schema_version: literal('run_archive_copy_identity_plan.v1'), stage: literal('identity_planning_only'),
  archive_digest: hash, archive_size_bytes: positive, source_run_id: identity,
  source_format: nonempty, source_scope: literal('full_saved_run'), command_id: identity,
  target_run_id: identity, target_display_name: name, identities: arrayOf(copyIdentity),
  plan_fingerprint: hash
})
const candidate = shape<ArchiveCopyCandidate>({
  archive_digest: hash, archive_size_bytes: positive, boundary_revision_id: identity,
  boundary_audit_id: identity, source_canonical_digest: hash, origin_manifest_digest: hash,
  run_id: identity, display_name: name, viewer_branch_id: identity, selected_branch_id: identity,
  saved_head_revision_id: identity, branch_count: positive, revision_count: positive
})
const source = shape<ArchiveCopyPreview['source']>({
  archive_digest: hash, archive_size_bytes: positive, run_id: identity, display_name: name
})
const conflict = shape<SavedBranchImportConflict>({
  code: nonempty, identity: nonempty, area: value => value === undefined || nonempty(value)
})
const preview = shape<ArchiveCopyPreview>({
  schema_version: literal('run_archive_metadata_copy_preview.v1'), command_id: identity,
  copy_adapter: value => value === undefined || COPY_ADAPTERS.has(value),
  created_at: timestamp, target_display_name: name, source, plan, candidate,
  target_conflicts: arrayOf(conflict), can_copy: value => typeof value === 'boolean',
  preview_fingerprint: hash
})

function fieldsEqual(actual: object, expected: object): boolean {
  const fields = actual as Record<string, unknown>
  return Object.entries(expected).every(([key, value]) => fields[key] === value)
}

export function copyIdentities(review: ArchiveCopyPreview, kind: ArchiveCopyIdentity['kind']): ArchiveCopyIdentity[] {
  return review.plan.identities.filter(entry => entry.kind === kind)
}

function sameIds(actual: unknown, expected: string[]): boolean {
  const ids = new Set(expected)
  return Array.isArray(actual) && actual.length === ids.size &&
    new Set(actual).size === ids.size && actual.every(id => typeof id === 'string' && ids.has(id))
}

function checkSourceBinding(value: ArchiveCopyPreview, archive: SavedBranchImportPreview, request: ArchiveCopyRequest): void {
  if (!fieldsEqual(value.source, {
    archive_digest: archive.archive_digest, archive_size_bytes: archive.archive_size_bytes,
    run_id: archive.run_id, display_name: archive.display_name
  })) invalid()
  if (!fieldsEqual(value.plan, {
    archive_digest: archive.archive_digest, archive_size_bytes: archive.archive_size_bytes,
    source_run_id: archive.run_id, source_format: archive.format, source_scope: archive.scope,
    command_id: request.commandId, target_display_name: value.target_display_name
  })) invalid()
  if (value.command_id !== request.commandId) invalid()
  if (request.createdAt !== undefined && value.created_at !== request.createdAt) invalid()
  if (request.targetDisplayName !== undefined && value.target_display_name !== request.targetDisplayName) invalid()
}

/** All allocated identities must be unique and separate from every archived identity. */
function checkIdentityAllocation(entries: ArchiveCopyIdentity[]): void {
  const sources = new Set(entries.map(entry => entry.source_id))
  const targets = new Set(entries.map(entry => entry.target_id))
  const sourceKeys = new Set(entries.map(entry => entry.kind + ':' + entry.source_id))
  if (targets.size !== entries.length || sourceKeys.size !== entries.length) invalid()
  if (entries.some(entry => sources.has(entry.target_id))) invalid()
}

function checkIdentityInventory(value: ArchiveCopyPreview, archive: SavedBranchImportPreview): void {
  checkIdentityAllocation(value.plan.identities)
  if (!sameIds(copyIdentities(value,'run').map(entry => entry.source_id),[archive.run_id])) invalid()
  if (!sameIds(copyIdentities(value,'branch').map(entry => entry.source_id),archive.branches.map(row => row.branch_id))) invalid()
  if (!sameIds(copyIdentities(value,'revision').map(entry => entry.source_id),archive.history.map(row => row.revision_id))) invalid()
  if (copyIdentities(value,'audit').length !== archive.audit_event_count) invalid()
  if (copyIdentities(value,'checkpoint').length !== archive.checkpoint_count) invalid()
}

function checkCandidateBinding(value: ArchiveCopyPreview, archive: SavedBranchImportPreview): void {
  const mapped = (kind: ArchiveCopyIdentity['kind'], id: string) =>
    copyIdentities(value,kind).find(entry => entry.source_id === id)?.target_id
  const c = value.candidate
  if (!fieldsEqual(c, {
    run_id: mapped('run',archive.run_id), display_name: value.target_display_name,
    selected_branch_id: mapped('branch',archive.selected_branch_id),
    viewer_branch_id: mapped('branch',archive.viewer_branch_id),
    branch_count: archive.branches.length, revision_count: archive.history.length + 1,
    saved_head_revision_id: archive.selected_branch_id === archive.viewer_branch_id ?
      c.boundary_revision_id : mapped('revision',archive.selected_head_revision_id)
  })) invalid()
  if (value.plan.target_run_id !== c.run_id) invalid()
  const reserved = new Set(value.plan.identities.flatMap(entry => [entry.source_id,entry.target_id]))
  if (reserved.has(c.boundary_revision_id) || reserved.has(c.boundary_audit_id) ||
      c.boundary_revision_id === c.boundary_audit_id) invalid()
}

/** Cold restore collisions do not decide whether a separately allocated copy is eligible. */
export function assertArchiveCopyPreview(
  value: unknown, archive: SavedBranchImportPreview, request: ArchiveCopyRequest
): ArchiveCopyPreview {
  if (!preview(value)) return invalid()
  checkSourceBinding(value,archive,request)
  checkIdentityInventory(value,archive)
  checkCandidateBinding(value,archive)
  if (value.can_copy !== (value.target_conflicts.length === 0)) invalid()
  return value
}

const invalidReceipt = (): never => {
  throw new Error('The copy receipt does not match the reviewed Run. Retry the same copy to verify it.')
}

/** Authenticate scalar receipt claims before reading either identity collection. */
function readReceiptFields(value: unknown, review: ArchiveCopyPreview): Record<string, unknown> {
  const c = review.candidate
  const expected = {
    schema_version: 'run_archive_metadata_copy_receipt.v1',
    command_id: review.command_id, created_at: review.created_at,
    source_archive_digest: review.source.archive_digest, source_run_id: review.source.run_id,
    plan_fingerprint: review.plan.plan_fingerprint, preview_fingerprint: review.preview_fingerprint,
    archive_digest: c.archive_digest, source_canonical_digest: c.source_canonical_digest,
    origin_manifest_digest: c.origin_manifest_digest, run_id: c.run_id, display_name: c.display_name,
    selected_branch_id: c.selected_branch_id, saved_head_revision_id: c.saved_head_revision_id,
    viewer_branch_id: c.viewer_branch_id, boundary_revision_id: c.boundary_revision_id,
    boundary_audit_id: c.boundary_audit_id
  }
  if (!record(value)) return invalidReceipt()
  if (!fieldsEqual(value,expected)) return invalidReceipt()
  return value
}

function checkReceiptIdentities(value: Record<string, unknown>, review: ArchiveCopyPreview): void {
  if (!sameIds(value.copied_branch_ids,copyIdentities(review,'branch').map(entry => entry.target_id))) {
    invalidReceipt()
  }
  const revisions = [
    ...copyIdentities(review,'revision').map(entry => entry.target_id),review.candidate.boundary_revision_id
  ]
  if (!sameIds(value.copied_revision_ids,revisions)) invalidReceipt()
}

/** A response is not success until it names precisely the reviewed new Run and Saved history. */
export function assertArchiveCopyReceipt(value: unknown, review: ArchiveCopyPreview): ArchiveCopyReceipt {
  const receipt = readReceiptFields(value,review)
  checkReceiptIdentities(receipt,review)
  return receipt as ArchiveCopyReceipt
}
