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
type LineageRevision = Pick<ArchiveComparisonRevisionSide, 'sequence' | 'parent_revision_id'>
type LineageIndex = ReadonlyMap<string, LineageRevision>

/** Compare only the explicitly bound metadata, preserving unrelated fields. */
function sameFields<T extends object>(actual: T, expected: Partial<T>): boolean {
  return (Object.keys(expected) as (keyof T)[]).every(key => actual[key] === expected[key])
}

function checkEnvelopeBinding(value: Record<string, unknown>, preview: SavedBranchArchivePreview): void {
  if (!sameFields(value, {
    run_id: preview.run_id,
    archive_display_name: preview.display_name,
    archive_scope_complete: preview.scope === 'full_saved_run'
  })) invalid()
}

function checkSourceBranch(
  archive: ArchiveComparisonBranchSide | null, source: SourceBranch | undefined
): void {
  if (!source) {
    if (archive !== null) invalid()
    return
  }
  if (archive === null || !sameFields(archive, {
    display_name: source.display_name,
    status: 'active',
    saved_head_revision_id: source.saved_head_revision_id,
    forked_from_branch_id: source.forked_from_branch_id,
    forked_from_saved_revision_id: source.forked_from_saved_revision_id
  })) invalid()
}

function checkSourceRevision(
  revision: ArchiveRevisionComparison, expectedIds: ReadonlySet<string>,
  source: ReadonlyMap<string, SourceRevision>
): void {
  if ((revision.archive !== null) !== expectedIds.has(revision.revision_id)) return invalid()
  const part = revision.archive
  if (part === null) return
  const saved = source.get(revision.revision_id)
  if (!saved) return invalid()
  if (!sameFields(part, {
    branch_id: saved.original_owner_branch_id,
    sequence: saved.sequence,
    parent_revision_id: saved.parent_revision_id,
    payload_schema_version: saved.payload_schema_version,
    content_hash_algorithm: saved.content_hash_algorithm,
    content_hash: saved.content_hash
  })) invalid()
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

function checkSequence(revision: LineageRevision, revisions: LineageIndex): void {
  const parentSequence = revision.parent_revision_id === null
    ? 0 : revisions.get(revision.parent_revision_id)?.sequence
  if (parentSequence === undefined || revision.sequence !== parentSequence + 1) invalid()
}

/** One traversal for source and target graphs, including shared pre-fork ancestry. */
function reachableRevisionIds(head: string | null, revisions: LineageIndex): Set<string> {
  const reached = new Set<string>()
  while (head !== null) {
    const revision = revisions.get(head)
    if (!revision || reached.has(head)) return invalid()
    reached.add(head)
    checkSequence(revision, revisions)
    head = revision.parent_revision_id
  }
  return reached
}

function checkTargetLineage(
  summary: ArchiveComparisonBranchSide | null, revisions: RevisionIndex
): void {
  if (revisions.size !== (summary?.revision_count ?? 0)) invalid()
  const reached = reachableRevisionIds(summary?.saved_head_revision_id ?? null, revisions)
  if (reached.size !== revisions.size) invalid()
}

function checkArchiveCoverage(
  summary: ArchiveComparisonBranchSide | null, actualCount: number, expectedCount: number
): void {
  if (actualCount !== expectedCount || actualCount !== (summary?.revision_count ?? 0)) invalid()
}

function checkBranchHistory(
  value: unknown, ids: Set<string>, sourceBranches: ReadonlyMap<string, SourceBranch>,
  sourceRevisions: ReadonlyMap<string, SourceRevision>
): void {
  const row = readBranch(value, ids)
  const source = sourceBranches.get(row.branch_id)
  checkSourceBranch(row.archive, source)
  const expectedIds = reachableRevisionIds(source?.saved_head_revision_id ?? null, sourceRevisions)
  const sides = indexRevisionSides(row.revisions, expectedIds, sourceRevisions)
  // Exact unique IDs and source-bound parent/sequence/hash fields establish
  // the archive graph. Coverage and the declared count complete that proof;
  // walking those same archive rows again would validate it a second time.
  checkArchiveCoverage(row.archive, sides.archive.size, expectedIds.size)
  checkTargetLineage(row.target, sides.target)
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
