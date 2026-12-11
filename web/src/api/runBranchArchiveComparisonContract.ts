/** Structural comparison DTO readers; archive binding and lineage are checked by the caller. */
export type ArchiveComparisonStatus = 'match' | 'different' | 'unknown'
export type ArchiveBranchComparisonReason =
  'available_history_matches' | 'saved_history_differs' |
  'archive_scope_omits_branch' | 'archive_dependency_prefix' |
  'archive_only' | 'target_only'
export type ArchiveRevisionComparisonReason =
  'revision_matches' | 'revision_differs' | 'archive_only' |
  'target_only' | 'archive_scope_omits_revision'
export type ArchiveComparisonBranchSide = {
  display_name: string | null
  status: string
  saved_head_revision_id: string
  revision_count: number
  forked_from_branch_id: string | null
  forked_from_saved_revision_id: string | null
}
export type ArchiveComparisonRevisionSide = {
  branch_id: string
  sequence: number
  parent_revision_id: string | null
  payload_schema_version: string
  content_hash_algorithm: string
  content_hash: string
  kind: string
  created_at: string | null
}
export type ArchiveRevisionComparison = {
  revision_id: string
  status: ArchiveComparisonStatus
  reason: ArchiveRevisionComparisonReason
  archive: ArchiveComparisonRevisionSide | null
  target: ArchiveComparisonRevisionSide | null
}
export type ArchiveBranchComparison = {
  branch_id: string
  status: ArchiveComparisonStatus
  reason: ArchiveBranchComparisonReason
  archive: ArchiveComparisonBranchSide | null
  target: ArchiveComparisonBranchSide | null
  revisions: ArchiveRevisionComparison[]
}
export type SameRunArchiveComparison = {
  schema_version: 'run_archive_same_run_comparison.v1'
  run_id: string
  archive_display_name: string
  target_display_name: string | null
  status: ArchiveComparisonStatus
  archive_scope_complete: boolean
  branches: ArchiveBranchComparison[]
}

const record = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null && !Array.isArray(value)
const nonempty = (value: unknown): value is string =>
  typeof value === 'string' && value.trim().length > 0
const nullableId = (value: unknown): value is string | null =>
  value === null || nonempty(value)
const nullableText = (value: unknown): value is string | null =>
  value === null || typeof value === 'string'
const positiveInteger = (value: unknown): value is number =>
  Number.isSafeInteger(value) && (value as number) > 0
const status = (value: unknown): value is ArchiveComparisonStatus =>
  value === 'match' || value === 'different' || value === 'unknown'
const branchReasons: readonly string[] = [
  'available_history_matches', 'saved_history_differs', 'archive_scope_omits_branch',
  'archive_dependency_prefix', 'archive_only', 'target_only'
]
const revisionReasons: readonly string[] = [
  'revision_matches', 'revision_differs', 'archive_only', 'target_only',
  'archive_scope_omits_revision'
]
export const invalidComparison = (): never => {
  throw new Error('Saved Run comparison has an invalid or foreign history scope.')
}
const branchMetadata = (value: Record<string, unknown>): boolean =>
  nullableText(value.display_name) && nonempty(value.status)
const branchHistory = (value: Record<string, unknown>): boolean =>
  nonempty(value.saved_head_revision_id) && positiveInteger(value.revision_count) &&
  nullableId(value.forked_from_branch_id) && nullableId(value.forked_from_saved_revision_id)
const branchSide = (value: unknown): value is ArchiveComparisonBranchSide =>
  record(value) && branchMetadata(value) && branchHistory(value)

const revisionMetadata = (value: Record<string, unknown>): boolean =>
  nonempty(value.branch_id) && nonempty(value.kind) && nullableText(value.created_at)
const revisionPosition = (value: Record<string, unknown>): boolean =>
  positiveInteger(value.sequence) && nullableId(value.parent_revision_id)
const revisionContent = (value: Record<string, unknown>): boolean =>
  nonempty(value.payload_schema_version) && value.content_hash_algorithm === 'sha256' &&
  typeof value.content_hash === 'string' && /^[0-9a-f]{64}$/.test(value.content_hash)
const revisionSide = (value: unknown): value is ArchiveComparisonRevisionSide =>
  record(value) && revisionMetadata(value) && revisionPosition(value) && revisionContent(value)

type ComparisonEnvelope = Omit<SameRunArchiveComparison, 'branches'> & {branches: unknown[]}
type BranchEnvelope = Omit<ArchiveBranchComparison, 'revisions'> & {revisions: unknown[]}

function checkEnvelopeIdentity(value: Record<string, unknown>): void {
  if (typeof value.run_id !== 'string' || typeof value.archive_display_name !== 'string' ||
    typeof value.archive_scope_complete !== 'boolean') invalidComparison()
}

function checkEnvelopeSummary(value: Record<string, unknown>): void {
  if (!nullableText(value.target_display_name) || !status(value.status) ||
    !Array.isArray(value.branches) || !value.branches.length) invalidComparison()
}

export function readComparisonEnvelope(value: unknown): ComparisonEnvelope {
  if (!record(value) || value.schema_version !== 'run_archive_same_run_comparison.v1') return invalidComparison()
  checkEnvelopeIdentity(value)
  checkEnvelopeSummary(value)
  return value as ComparisonEnvelope
}

function checkSidePresence(value: Record<string, unknown>): void {
  const hasArchive = value.archive !== null
  const hasTarget = value.target !== null
  if (!hasArchive && !hasTarget) invalidComparison()
  if (value.status === 'match' && (!hasArchive || !hasTarget)) invalidComparison()
}

function checkComparisonSides(
  value: Record<string, unknown>, validSide: (side: unknown) => boolean
): void {
  if (value.archive !== null && !validSide(value.archive)) invalidComparison()
  if (value.target !== null && !validSide(value.target)) invalidComparison()
  checkSidePresence(value)
}

export function readComparisonBranch(value: unknown, ids: Set<string>): BranchEnvelope {
  if (!record(value) || !nonempty(value.branch_id) || ids.has(value.branch_id) ||
    !status(value.status) || !branchReasons.includes(String(value.reason)) ||
    !Array.isArray(value.revisions)) return invalidComparison()
  checkComparisonSides(value, branchSide)
  ids.add(value.branch_id)
  return value as BranchEnvelope
}

export function readComparisonRevision(value: unknown, ids: Set<string>): ArchiveRevisionComparison {
  if (!record(value) || !nonempty(value.revision_id) || ids.has(value.revision_id) ||
    !status(value.status) || !revisionReasons.includes(String(value.reason))) return invalidComparison()
  checkComparisonSides(value, revisionSide)
  ids.add(value.revision_id)
  return value as ArchiveRevisionComparison
}
