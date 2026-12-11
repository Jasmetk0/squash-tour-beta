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
const branchSide = (value: unknown): value is ArchiveComparisonBranchSide =>
  record(value) && (value.display_name === null || typeof value.display_name === 'string') &&
  nonempty(value.status) && nonempty(value.saved_head_revision_id) &&
  Number.isSafeInteger(value.revision_count) && (value.revision_count as number) > 0 &&
  nullableId(value.forked_from_branch_id) && nullableId(value.forked_from_saved_revision_id)
const revisionSide = (value: unknown): value is ArchiveComparisonRevisionSide =>
  record(value) && nonempty(value.branch_id) &&
  Number.isSafeInteger(value.sequence) && (value.sequence as number) > 0 &&
  nullableId(value.parent_revision_id) && nonempty(value.payload_schema_version) &&
  value.content_hash_algorithm === 'sha256' && typeof value.content_hash === 'string' &&
  /^[0-9a-f]{64}$/.test(value.content_hash) && nonempty(value.kind) &&
  (value.created_at === null || typeof value.created_at === 'string')

/** Bind every archive-side row to the already checked file inventory. */
export function assertSameRunArchiveComparison(
  value: unknown, preview: SavedBranchArchivePreview
): SameRunArchiveComparison {
  if (!record(value) || value.schema_version !== 'run_archive_same_run_comparison.v1' ||
    value.run_id !== preview.run_id || value.archive_display_name !== preview.display_name ||
    (value.target_display_name !== null && typeof value.target_display_name !== 'string') || !status(value.status) ||
    value.archive_scope_complete !== (preview.scope === 'full_saved_run') ||
    !Array.isArray(value.branches) || !value.branches.length) return invalid()

  const sourceBranches = new Map(preview.branches.map(branch => [branch.branch_id, branch]))
  const sourceRevisions = new Map(preview.history.map(revision => [revision.revision_id, revision]))
  const branchIds = new Set<string>()
  for (const row of value.branches) {
    if (!record(row) || !nonempty(row.branch_id) || branchIds.has(row.branch_id) ||
      !status(row.status) || !branchReasons.includes(String(row.reason)) ||
      !(row.archive === null || branchSide(row.archive)) ||
      !(row.target === null || branchSide(row.target)) ||
      (row.archive === null && row.target === null) || !Array.isArray(row.revisions)) return invalid()
    branchIds.add(row.branch_id)
    const source = sourceBranches.get(row.branch_id)
    if (source ? row.archive === null : row.archive !== null) return invalid()
    const archive = row.archive as ArchiveComparisonBranchSide | null
    if (row.status === 'match' && (archive === null || row.target === null)) return invalid()
    if (source && archive && (
      archive.display_name !== source.display_name || archive.status !== 'active' ||
      archive.saved_head_revision_id !== source.saved_head_revision_id ||
      archive.forked_from_branch_id !== source.forked_from_branch_id ||
      archive.forked_from_saved_revision_id !== source.forked_from_saved_revision_id
    )) return invalid()

    const expectedArchiveIds = new Set<string>()
    let next = source?.saved_head_revision_id ?? null
    while (next !== null) {
      if (expectedArchiveIds.has(next)) return invalid()
      const revision = sourceRevisions.get(next)
      if (!revision) return invalid()
      expectedArchiveIds.add(next)
      next = revision.parent_revision_id
    }
    const ids = new Set<string>()
    const sides = {archive: new Map<string, ArchiveComparisonRevisionSide>(),
      target: new Map<string, ArchiveComparisonRevisionSide>()}
    for (const revision of row.revisions) {
      if (!record(revision) || !nonempty(revision.revision_id) ||
        ids.has(revision.revision_id) || !status(revision.status) ||
        !revisionReasons.includes(String(revision.reason)) ||
        !(revision.archive === null || revisionSide(revision.archive)) ||
        !(revision.target === null || revisionSide(revision.target)) ||
        (revision.archive === null && revision.target === null)) return invalid()
      if (revision.status === 'match' && (revision.archive === null || revision.target === null)) return invalid()
      ids.add(revision.revision_id)
      const saved = sourceRevisions.get(revision.revision_id)
      if ((revision.archive !== null) !== expectedArchiveIds.has(revision.revision_id)) return invalid()
      if (revision.archive !== null) {
        const part = revision.archive as ArchiveComparisonRevisionSide
        if (!saved || part.branch_id !== saved.original_owner_branch_id ||
          part.sequence !== saved.sequence || part.parent_revision_id !== saved.parent_revision_id ||
          part.payload_schema_version !== saved.payload_schema_version ||
          part.content_hash_algorithm !== saved.content_hash_algorithm ||
          part.content_hash !== saved.content_hash) return invalid()
        sides.archive.set(revision.revision_id, part)
      }
      if (revision.target !== null) {
        sides.target.set(revision.revision_id, revision.target as ArchiveComparisonRevisionSide)
      }
    }
    for (const side of ['archive', 'target'] as const) {
      const summary = row[side] as ArchiveComparisonBranchSide | null
      const revisions = sides[side]
      if (summary === null ? revisions.size !== 0 : revisions.size !== summary.revision_count) return invalid()
      const reached = new Set<string>()
      let head = summary?.saved_head_revision_id ?? null
      while (head !== null) {
        if (reached.has(head)) return invalid()
        const revision = revisions.get(head)
        if (!revision) return invalid()
        reached.add(head)
        const parent = revision.parent_revision_id === null ? null : revisions.get(revision.parent_revision_id)
        if (revision.parent_revision_id === null ? revision.sequence !== 1 :
          !parent || revision.sequence !== parent.sequence + 1) return invalid()
        head = revision.parent_revision_id
      }
      if (reached.size !== revisions.size) return invalid()
    }
    if (sides.archive.size !== expectedArchiveIds.size) return invalid()
  }
  if (preview.branches.some(branch => !branchIds.has(branch.branch_id))) return invalid()
  const rows = value.branches as ArchiveBranchComparison[]
  const targetBranchIds = new Set(rows.filter(row => row.target !== null).map(row => row.branch_id))
  if (rows.some(row => row.revisions.some(revision =>
    revision.target !== null && !targetBranchIds.has(revision.target.branch_id)))) return invalid()
  const overall = rows.some(row => row.status === 'different') ? 'different' :
    !value.archive_scope_complete || rows.some(row => row.status === 'unknown') ? 'unknown' : 'match'
  if (value.status !== overall) return invalid()
  return value as SameRunArchiveComparison
}
