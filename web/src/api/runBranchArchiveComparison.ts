/** Read-only comparison of available Saved histories for the same Run identity. */
import type { SavedBranchArchivePreview } from './runBranchArchiveExport'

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
const invalid = (): never => {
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

type SourceBranch = SavedBranchArchivePreview['branches'][number]
type SourceRevision = SavedBranchArchivePreview['history'][number]
type RevisionIndex = Map<string, ArchiveComparisonRevisionSide>
type ComparisonEnvelope = Omit<SameRunArchiveComparison, 'branches'> & {branches: unknown[]}
type BranchEnvelope = Omit<ArchiveBranchComparison, 'revisions'> & {revisions: unknown[]}

function checkEnvelopeBinding(value: Record<string, unknown>, preview: SavedBranchArchivePreview): void {
  if (value.run_id !== preview.run_id || value.archive_display_name !== preview.display_name ||
    value.archive_scope_complete !== (preview.scope === 'full_saved_run')) invalid()
}

function checkEnvelopeSummary(value: Record<string, unknown>): void {
  if (!nullableText(value.target_display_name) || !status(value.status) ||
    !Array.isArray(value.branches) || !value.branches.length) invalid()
}

function readEnvelope(value: unknown, preview: SavedBranchArchivePreview): ComparisonEnvelope {
  if (!record(value) || value.schema_version !== 'run_archive_same_run_comparison.v1') return invalid()
  checkEnvelopeBinding(value, preview)
  checkEnvelopeSummary(value)
  return value as ComparisonEnvelope
}

function checkSidePresence(value: Record<string, unknown>): void {
  const hasArchive = value.archive !== null
  const hasTarget = value.target !== null
  if (!hasArchive && !hasTarget) invalid()
  if (value.status === 'match' && (!hasArchive || !hasTarget)) invalid()
}

function checkComparisonSides(
  value: Record<string, unknown>, validSide: (side: unknown) => boolean
): void {
  if (value.archive !== null && !validSide(value.archive)) invalid()
  if (value.target !== null && !validSide(value.target)) invalid()
  checkSidePresence(value)
}

function readBranch(value: unknown, ids: Set<string>): BranchEnvelope {
  if (!record(value) || !nonempty(value.branch_id) || ids.has(value.branch_id) ||
    !status(value.status) || !branchReasons.includes(String(value.reason)) ||
    !Array.isArray(value.revisions)) return invalid()
  checkComparisonSides(value, branchSide)
  ids.add(value.branch_id)
  return value as BranchEnvelope
}

function sourceBranchMatches(archive: ArchiveComparisonBranchSide, source: SourceBranch): boolean {
  return archive.display_name === source.display_name && archive.status === 'active' &&
    archive.saved_head_revision_id === source.saved_head_revision_id &&
    archive.forked_from_branch_id === source.forked_from_branch_id &&
    archive.forked_from_saved_revision_id === source.forked_from_saved_revision_id
}

function checkSourceBranch(
  archive: ArchiveComparisonBranchSide | null, source: SourceBranch | undefined
): void {
  if (!source) {
    if (archive !== null) invalid()
    return
  }
  if (archive === null || !sourceBranchMatches(archive, source)) invalid()
}

function sourceLineageIds(
  source: SourceBranch | undefined, revisions: ReadonlyMap<string, SourceRevision>
): Set<string> {
  const ids = new Set<string>()
  let head = source?.saved_head_revision_id ?? null
  while (head !== null) {
    if (ids.has(head)) return invalid()
    const revision = revisions.get(head)
    if (!revision) return invalid()
    ids.add(head)
    head = revision.parent_revision_id
  }
  return ids
}

function readRevision(value: unknown, ids: Set<string>): ArchiveRevisionComparison {
  if (!record(value) || !nonempty(value.revision_id) || ids.has(value.revision_id) ||
    !status(value.status) || !revisionReasons.includes(String(value.reason))) return invalid()
  checkComparisonSides(value, revisionSide)
  ids.add(value.revision_id)
  return value as ArchiveRevisionComparison
}

function sourceRevisionIdentityMatches(part: ArchiveComparisonRevisionSide, saved: SourceRevision): boolean {
  return part.branch_id === saved.original_owner_branch_id && part.sequence === saved.sequence &&
    part.parent_revision_id === saved.parent_revision_id
}

function sourceRevisionContentMatches(part: ArchiveComparisonRevisionSide, saved: SourceRevision): boolean {
  return part.payload_schema_version === saved.payload_schema_version &&
    part.content_hash_algorithm === saved.content_hash_algorithm && part.content_hash === saved.content_hash
}

function checkSourceRevision(
  revision: ArchiveRevisionComparison, expectedIds: ReadonlySet<string>,
  source: ReadonlyMap<string, SourceRevision>
): void {
  if ((revision.archive !== null) !== expectedIds.has(revision.revision_id)) return invalid()
  const part = revision.archive
  if (part === null) return
  const saved = source.get(revision.revision_id)
  if (!saved || !sourceRevisionIdentityMatches(part, saved) ||
    !sourceRevisionContentMatches(part, saved)) invalid()
}

function indexRevisionSides(
  rows: unknown[], expectedIds: ReadonlySet<string>, source: ReadonlyMap<string, SourceRevision>
): {archive: RevisionIndex; target: RevisionIndex} {
  const ids = new Set<string>()
  const sides = {archive: new Map<string, ArchiveComparisonRevisionSide>(),
    target: new Map<string, ArchiveComparisonRevisionSide>()}
  for (const value of rows) {
    const revision = readRevision(value, ids)
    checkSourceRevision(revision, expectedIds, source)
    if (revision.archive !== null) sides.archive.set(revision.revision_id, revision.archive)
    if (revision.target !== null) sides.target.set(revision.revision_id, revision.target)
  }
  return sides
}

function checkSequence(revision: ArchiveComparisonRevisionSide, revisions: RevisionIndex): void {
  if (revision.parent_revision_id === null) {
    if (revision.sequence !== 1) invalid()
    return
  }
  const parent = revisions.get(revision.parent_revision_id)
  if (!parent || revision.sequence !== parent.sequence + 1) invalid()
}

function checkSideLineage(
  summary: ArchiveComparisonBranchSide | null, revisions: RevisionIndex
): void {
  const expectedCount = summary?.revision_count ?? 0
  if (revisions.size !== expectedCount) invalid()
  const reached = new Set<string>()
  let head = summary?.saved_head_revision_id ?? null
  while (head !== null) {
    if (reached.has(head)) return invalid()
    const revision = revisions.get(head)
    if (!revision) return invalid()
    reached.add(head)
    checkSequence(revision, revisions)
    head = revision.parent_revision_id
  }
  if (reached.size !== revisions.size) invalid()
}

function checkBranchHistory(
  value: unknown, ids: Set<string>, sourceBranches: ReadonlyMap<string, SourceBranch>,
  sourceRevisions: ReadonlyMap<string, SourceRevision>
): void {
  const row = readBranch(value, ids)
  const source = sourceBranches.get(row.branch_id)
  checkSourceBranch(row.archive, source)
  const expectedIds = sourceLineageIds(source, sourceRevisions)
  const sides = indexRevisionSides(row.revisions, expectedIds, sourceRevisions)
  checkSideLineage(row.archive, sides.archive)
  checkSideLineage(row.target, sides.target)
  if (sides.archive.size !== expectedIds.size) invalid()
}

function checkTargetOwners(rows: ArchiveBranchComparison[]): void {
  const owners = new Set(rows.filter(row => row.target !== null).map(row => row.branch_id))
  const foreignOwner = rows.some(row => row.revisions.some(revision =>
    revision.target !== null && !owners.has(revision.target.branch_id)))
  if (foreignOwner) invalid()
}

function overallStatus(rows: ArchiveBranchComparison[], complete: boolean): ArchiveComparisonStatus {
  if (rows.some(row => row.status === 'different')) return 'different'
  if (!complete || rows.some(row => row.status === 'unknown')) return 'unknown'
  return 'match'
}

/** Bind every archive-side row to the already checked file inventory. */
export function assertSameRunArchiveComparison(
  value: unknown, preview: SavedBranchArchivePreview
): SameRunArchiveComparison {
  const envelope = readEnvelope(value, preview)
  const sourceBranches = new Map(preview.branches.map(branch => [branch.branch_id, branch]))
  const sourceRevisions = new Map(preview.history.map(revision => [revision.revision_id, revision]))
  const ids = new Set<string>()
  for (const row of envelope.branches) {
    checkBranchHistory(row, ids, sourceBranches, sourceRevisions)
  }
  if (preview.branches.some(branch => !ids.has(branch.branch_id))) return invalid()
  const rows = envelope.branches as ArchiveBranchComparison[]
  checkTargetOwners(rows)
  if (envelope.status !== overallStatus(rows, envelope.archive_scope_complete)) return invalid()
  return value as SameRunArchiveComparison
}
