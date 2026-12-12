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

type Predicate = (value: unknown) => boolean
type FieldRules<T extends object> = {[Key in keyof T]-?: Predicate}
type ComparisonEnvelope = Omit<SameRunArchiveComparison, 'branches'> & {branches: unknown[]}
type BranchEnvelope = Omit<ArchiveBranchComparison, 'revisions'> & {revisions: unknown[]}

const record = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null && !Array.isArray(value)
const text = (value: unknown): value is string => typeof value === 'string'
const nonempty = (value: unknown): value is string =>
  text(value) && value.trim().length > 0
const positiveInteger = (value: unknown): value is number =>
  Number.isSafeInteger(value) && (value as number) > 0
const nullable = (predicate: Predicate): Predicate =>
  value => value === null || predicate(value)
const literal = (expected: string): Predicate => value => value === expected
const memberOf = (values: readonly string[]): Predicate =>
  value => text(value) && values.includes(value)
const nonemptyArray: Predicate = value => Array.isArray(value) && value.length > 0
const contentHash: Predicate = value => text(value) && /^[0-9a-f]{64}$/.test(value)

export const invalidComparison = (): never => {
  throw new Error('Saved Run comparison has an invalid or foreign history scope.')
}

/** Required fields are checked; unrelated extra response fields remain compatible. */
function objectShape<T extends object>(rules: FieldRules<T>): (value: unknown) => value is T {
  const fields = Object.entries(rules) as [string, Predicate][]
  return (value: unknown): value is T =>
    record(value) && fields.every(([key, check]) => check(value[key]))
}

const branchSide = objectShape<ArchiveComparisonBranchSide>({
  display_name: nullable(text),
  status: nonempty,
  saved_head_revision_id: nonempty,
  revision_count: positiveInteger,
  forked_from_branch_id: nullable(nonempty),
  forked_from_saved_revision_id: nullable(nonempty)
})
const revisionSide = objectShape<ArchiveComparisonRevisionSide>({
  branch_id: nonempty,
  sequence: positiveInteger,
  parent_revision_id: nullable(nonempty),
  payload_schema_version: nonempty,
  content_hash_algorithm: literal('sha256'),
  content_hash: contentHash,
  kind: nonempty,
  created_at: nullable(text)
})
const comparisonStatus = memberOf(['match','different','unknown'])
const envelope = objectShape<ComparisonEnvelope>({
  schema_version: literal('run_archive_same_run_comparison.v1'),
  run_id: text,
  archive_display_name: text,
  target_display_name: nullable(text),
  status: comparisonStatus,
  archive_scope_complete: value => typeof value === 'boolean',
  branches: nonemptyArray
})
const branch = objectShape<BranchEnvelope>({
  branch_id: nonempty,
  status: comparisonStatus,
  reason: memberOf([
    'available_history_matches','saved_history_differs','archive_scope_omits_branch',
    'archive_dependency_prefix','archive_only','target_only'
  ]),
  archive: nullable(branchSide),
  target: nullable(branchSide),
  revisions: Array.isArray
})
const revision = objectShape<ArchiveRevisionComparison>({
  revision_id: nonempty,
  status: comparisonStatus,
  reason: memberOf([
    'revision_matches','revision_differs','archive_only','target_only','archive_scope_omits_revision'
  ]),
  archive: nullable(revisionSide),
  target: nullable(revisionSide)
})

function readShape<T>(value: unknown, matches: (value: unknown) => value is T): T {
  if (!matches(value)) return invalidComparison()
  return value
}

function checkSidePresence(value: {archive: unknown; target: unknown; status: ArchiveComparisonStatus}): void {
  const missingSides = [value.archive, value.target].filter(side => side === null).length
  if (missingSides === 2) invalidComparison()
  if (value.status === 'match' && missingSides !== 0) invalidComparison()
}

function claimIdentity(id: string, ids: Set<string>): void {
  if (ids.has(id)) invalidComparison()
  ids.add(id)
}

export function readComparisonEnvelope(value: unknown): ComparisonEnvelope {
  return readShape(value, envelope)
}

export function readComparisonBranch(value: unknown, ids: Set<string>): BranchEnvelope {
  const row = readShape(value, branch)
  checkSidePresence(row)
  claimIdentity(row.branch_id, ids)
  return row
}

export function readComparisonRevision(value: unknown, ids: Set<string>): ArchiveRevisionComparison {
  const row = readShape(value, revision)
  checkSidePresence(row)
  claimIdentity(row.revision_id, ids)
  return row
}
