import {digest, managedBranchApi, managedRequestWithHeaders, record} from './gen2Managed'
import {
  inspectManagedSavedHistory, inspectManagedTour, type ManagedSavedRow, type ManagedSavedSelection, type ManagedTour, type TourPosition,
} from './gen2ManagedTour'

export type VerifiedBranch = {
  branch_id: string; display_name: string; parent_branch_id: string | null;
  from_revision_id: string | null; saved_head_revision_id: string
}
export type ManagedBranchDirectory = {run_id: string; primary_branch_id: string; branches: VerifiedBranch[]}

const validId = (value: unknown): value is string => typeof value === 'string' && /^[A-Za-z0-9_-]{1,128}$/.test(value)
const validName = (value: unknown): value is string => typeof value === 'string' && value === value.trim()
  && value.length > 0 && value.length <= 256
const directoryPath = (run: string) => '/admin/gen2/runs/' + encodeURIComponent(run) + '/branches'
export const managedBranchesKey = (run: string) => ['managed-gen2-branches',run] as const

export async function inspectManagedBranches(run: string, primary: string, signal?: AbortSignal): Promise<ManagedBranchDirectory> {
  const {value} = await managedRequestWithHeaders(directoryPath(run), undefined, signal)
  if (!record(value) || value.run_id !== run || value.primary_branch_id !== primary || !Array.isArray(value.branches)) {
    throw new Error('Gen II Branch directory is for a different Run')
  }
  const branches = value.branches.map(row => {
    if (!record(row) || !validId(row.branch_id) || !validName(row.display_name) || !validId(row.saved_head_revision_id)
      || (row.branch_id === primary
        ? row.parent_branch_id !== null || row.from_revision_id !== null || row.display_name !== 'Timeline 1'
        : !validId(row.parent_branch_id) || !validId(row.from_revision_id) || row.parent_branch_id === row.branch_id)) {
      throw new Error('Invalid Gen II Branch directory row')
    }
    return row as unknown as VerifiedBranch
  })
  const ancestors = new Map<string,string|null>(branches.map(row => [row.branch_id,row.parent_branch_id]))
  if (ancestors.size !== branches.length || !ancestors.has(primary)
    || new Set(branches.map(row => row.display_name)).size !== branches.length) {
    throw new Error('The Gen II Branch directory is incomplete or ambiguous')
  }
  const rooted = new Set([primary])
  for (const row of branches) {
    let candidate = row.branch_id
    const seen = new Set<string>()
    while (!rooted.has(candidate)) {
      const parent = ancestors.get(candidate)
      if (!parent || seen.has(candidate)) throw new Error('The Gen II Branch does not descend from the registered primary')
      seen.add(candidate)
      candidate = parent
    }
    seen.forEach(branch => rooted.add(branch))
  }
  return {run_id:run,primary_branch_id:primary,branches}
}

export function proposeManagedBranchName(directory: ManagedBranchDirectory): string {
  const names = new Set(directory.branches.map(row => row.display_name))
  let i = 1
  while (names.has(`Timeline ${i}`)) i++
  return `Timeline ${i}`
}
type ForkCommand = {command_id: string; display_name: string; target_revision_id: string}
export type ManagedForkReview = {
  command: ForkCommand; new_branch_id: string; fingerprint: string; source: ManagedSavedRow;
  selected: ManagedSavedSelection; snapshot: string; run: string; branch: string
}

const path = (run: string, branch: string) => managedBranchApi(run, branch) + '/calendar-tour/fork'

export async function previewManagedFork(current: TourPosition, source: ManagedSavedRow, selected: ManagedSavedSelection,
  directory: ManagedBranchDirectory, name: string, id: string, signal?: AbortSignal): Promise<ManagedForkReview> {
  const {view,snapshot} = current
  if (!view.saved || !source.is_branch_head || source.revision_branch_id !== view.branch_id
    || source.revision_id !== view.saved_head_revision_id || !validId(selected.row.revision_id)
    || directory.run_id !== view.run_id || !directory.branches.some(row => row.branch_id === view.branch_id)
    || !validId(id) || !validName(name) || directory.branches.some(row => row.display_name === name)) {
    throw new Error('Fork requires a unique name and a clean, verified Saved revision')
  }
  const command: ForkCommand = {command_id:id,display_name:name,target_revision_id:selected.row.revision_id}
  const response = await managedRequestWithHeaders(path(view.run_id,view.branch_id) + '/preview', command, signal, snapshot)
  const {value} = response
  if (response.snapshot !== snapshot || !record(value) || value.schema_version !== 'gen2_managed_fork_preview.v1'
    || value.run_id !== view.run_id || value.branch_id !== view.branch_id || !record(value.command)
    || value.command.command_id !== id || value.command.display_name !== name || value.command.target_revision_id !== selected.row.revision_id
    || !validId(value.new_branch_id) || directory.branches.some(row => row.branch_id === value.new_branch_id)
    || !digest(value.preview_fingerprint) || !record(value.target_saved_revision)
    || value.target_saved_revision.revision_id !== selected.row.revision_id || value.target_saved_revision.root !== selected.row.root
    || !record(value.target_saved_revision.week) || value.target_saved_revision.week.week !== selected.week
    || value.target_saved_revision.week.season_index !== selected.season_index) {
    throw new Error('Gen II Fork preview does not match the selected Saved revision')
  }
  return {command,new_branch_id:value.new_branch_id,fingerprint:value.preview_fingerprint,source,selected,
    snapshot,run:view.run_id,branch:view.branch_id}
}

export async function executeManagedFork(current: TourPosition, review: ManagedForkReview, primary: string,
  signal?: AbortSignal): Promise<{created: VerifiedBranch; directory: ManagedBranchDirectory; source: ManagedTour}> {
  const {view,snapshot} = current
  if (!view.saved || review.snapshot !== snapshot || review.run !== view.run_id || review.branch !== view.branch_id
    || review.source.revision_id !== view.saved_head_revision_id) throw new Error('Gen II Fork review is stale')
  const response = await managedRequestWithHeaders(path(view.run_id,view.branch_id) + '/execute', {
    command:review.command,expected_preview_fingerprint:review.fingerprint,explicit_confirmation:true,
  }, signal, snapshot)
  const {value} = response
  if (response.snapshot !== snapshot || !record(value) || value.schema_version !== 'gen2_managed_fork_receipt.v1'
    || value.run_id !== view.run_id || value.branch_id !== review.new_branch_id || !validId(value.revision_id)
    || value.revision_id === review.selected.row.revision_id || !digest(value.root)) {
    throw new Error('Gen II Fork receipt is invalid; reload before continuing')
  }

  // Verify signed lineage and the directory attachment before exposing a link.
  // Never switch branches automatically, or repeat a write after a lost response.
  const directory = await inspectManagedBranches(view.run_id, primary, signal)
  const created = directory.branches.find(row => row.branch_id === review.new_branch_id)
  if (!created || created.parent_branch_id !== view.branch_id || created.display_name !== review.command.display_name
    || created.from_revision_id !== review.selected.row.revision_id || created.saved_head_revision_id !== value.revision_id
    || directory.branches.find(row => row.branch_id === view.branch_id)?.saved_head_revision_id !== view.saved_head_revision_id) {
    throw new Error('The new Branch was not verified in the same Run; reload the Branch list')
  }
  const fork = await inspectManagedTour(view.run_id, created.branch_id, signal)
  if (!fork.view.saved || fork.view.saved_head_revision_id !== value.revision_id
    || fork.view.state?.week.week !== review.selected.week || fork.view.state?.week.season_index !== review.selected.season_index) {
    throw new Error('The new Branch moved away from its reviewed Saved position')
  }
  const history = await inspectManagedSavedHistory(fork.view, undefined, signal)
  const head = history.saved_revisions[history.saved_revisions.length - 1]
  const parent = history.saved_revisions[history.saved_revisions.length - 2]
  if (head.root !== value.root || head.kind !== 'g2_ledger_fork' || head.revision_branch_id !== created.branch_id
    || !parent?.is_shared_revision || parent.revision_id !== review.selected.row.revision_id || parent.root !== review.selected.row.root) {
    throw new Error('The new Branch history does not preserve the reviewed ancestor')
  }
  // Inspection of the child can close and reopen the source runtime. Even if
  // its Signed state is unchanged, its process-local draft token may reset.
  const source = await inspectManagedTour(view.run_id, view.branch_id, signal)
  if (!source.view.saved || source.view.saved_head_revision_id !== view.saved_head_revision_id
    || source.view.checkpoint_fingerprint !== view.checkpoint_fingerprint || source.view.tour_fingerprint !== view.tour_fingerprint) {
    throw new Error('The source Branch changed while inspecting the new Branch; reload')
  }
  return {created,directory,source}
}
