/** Bind comparison evidence to a verified archive and its complete reachable Saved histories. */
import type { SavedBranchArchivePreview } from './runBranchArchiveExport'
import {
  invalidComparison as invalid, readComparisonEnvelope as readEnvelope,
  readComparisonBranch as readBranch, readComparisonRevision as readRevision
} from './runBranchArchiveComparisonContract'
import type {
  ArchiveBranchComparison, ArchiveComparisonBranchSide, ArchiveComparisonRevisionSide,
  ArchiveComparisonStatus, ArchiveRevisionComparison, SameRunArchiveComparison
} from './runBranchArchiveComparisonContract'
export type {
  ArchiveComparisonStatus, ArchiveBranchComparisonReason, ArchiveRevisionComparisonReason,
  ArchiveComparisonBranchSide, ArchiveComparisonRevisionSide, ArchiveRevisionComparison,
  ArchiveBranchComparison, SameRunArchiveComparison
} from './runBranchArchiveComparisonContract'

type SourceBranch = SavedBranchArchivePreview['branches'][number]
type SourceRevision = SavedBranchArchivePreview['history'][number]
type RevisionIndex = Map<string, ArchiveComparisonRevisionSide>

function checkEnvelopeBinding(value: Record<string, unknown>, preview: SavedBranchArchivePreview): void {
  if (value.run_id !== preview.run_id || value.archive_display_name !== preview.display_name ||
    value.archive_scope_complete !== (preview.scope === 'full_saved_run')) invalid()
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
  const envelope = readEnvelope(value)
  checkEnvelopeBinding(envelope, preview)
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
