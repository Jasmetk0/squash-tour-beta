import {digest,managedBranchApi,managedRequest,record,type ManualView} from './gen2Managed'
import {inspectManagedBranches} from './gen2ManagedFork'

export type ManualSavedRow = {
  revision_id: string; root: string; kind: string; revision_branch_id: string; parent_revision_id: string | null;
  parent_root: string | null; sequence: number; is_shared_revision: boolean; is_branch_head: boolean
}

type ManualForkCommand = {command_id: string; display_name: string; target_revision_id: string}
export type ManualForkReview = {command: ManualForkCommand; newBranch: string; fingerprint: string; target: ManualSavedRow}
export type ManualRestoreReview = {commandId: string; fingerprint: string; target: ManualSavedRow}

const id = (v: unknown): v is string => typeof v === 'string' && /^[a-zA-Z0-9_-]{1,128}$/.test(v)
const base = (v: ManualView) => managedBranchApi(v.run_id,v.branch_id) + '/standalone-match'
const target = (v: ManualView,r: ManualSavedRow) => base(v) + '/saved-revisions/' + encodeURIComponent(r.revision_id)
const sameScope = (v: ManualView,res: Record<string,unknown>) => res.run_id === v.run_id && res.branch_id === v.branch_id
const bound = (value: unknown,row: Pick<ManualSavedRow,'revision_id' | 'root'>) => record(value) && value.revision_id === row.revision_id && value.root === row.root
const sameHead = (view: ManualView,value: unknown) =>
  bound(value,{revision_id:view.saved_head_revision_id,root:view.saved_head_root})

export async function inspectManualHistory(view: ManualView,signal: AbortSignal): Promise<ManualSavedRow[]> {
  const value = await managedRequest(base(view) + '/saved-revisions',undefined,signal)
  if (!record(value) || !sameScope(view,value) || !Array.isArray(value.saved_revisions) || !value.saved_revisions.length) {
    throw new Error('Manual Saved history does not match this Branch')
  }
  const rows = value.saved_revisions.map(row => {
    if (!record(row) || !id(row.revision_id) || !digest(row.root) || !id(row.revision_branch_id)
      || typeof row.kind !== 'string' || row.kind === 'g2_ledger_fork' || !Number.isSafeInteger(row.sequence)
      || (row.parent_revision_id === null ? row.parent_root !== null : !id(row.parent_revision_id) || !digest(row.parent_root))
      || row.is_shared_revision !== (row.revision_branch_id !== view.branch_id)
      || row.is_branch_head !== (row.revision_id === view.saved_head_revision_id)) throw new Error('Invalid Manual Saved revision')
    return row as unknown as ManualSavedRow
  })
  const head = rows[rows.length-1]
  if (!head.is_branch_head || head.root !== view.saved_head_root || rows[0].parent_revision_id !== null
    || rows.some((row,i) => i>0 && (row.parent_revision_id !== rows[i-1].revision_id || row.parent_root !== rows[i-1].root))
    || new Set(rows.map(r => r.revision_id)).size !== rows.length) throw new Error('Manual Saved history is incomplete or changed')
  return rows
}

export async function reviewManualFork(view: ManualView,row: ManualSavedRow,name: string,commandId: string,signal: AbortSignal):
Promise<ManualForkReview> {
  const command = {command_id:commandId,display_name:name,target_revision_id:row.revision_id}
  if (view.draft_version || !id(commandId) || !name.trim()) throw new Error('A clean Saved revision and Branch name are required')
  const value = await managedRequest(base(view) + '/fork/preview',command,signal)
  if (!record(value) || !sameScope(view,value) || !sameHead(view,value.source_saved_revision) || !record(value.command)
    || value.command.command_id !== command.command_id || value.command.display_name !== command.display_name
    || value.command.target_revision_id !== command.target_revision_id
    || !bound(value.target_saved_revision,row) || !id(value.new_branch_id) || value.new_branch_id === view.branch_id
    || !digest(value.preview_fingerprint)) throw new Error('Manual Fork review differs from the selected Saved revision')
  return {command,newBranch:value.new_branch_id,fingerprint:value.preview_fingerprint,target:row}
}

export async function confirmManualFork(view: ManualView,proof: ManualForkReview,primary: string,signal: AbortSignal) {
  const value = await managedRequest(base(view) + '/fork/execute',{
    command:proof.command,expected_preview_fingerprint:proof.fingerprint,explicit_confirmation:true,
  },signal)
  if (!record(value) || value.run_id !== view.run_id || value.branch_id !== proof.newBranch || !bound(value,proof.target)) {
    throw new Error('The new Manual Branch did not start at the reviewed Saved revision')
  }
  const directory = await inspectManagedBranches(view.run_id,primary,signal)
  const created = directory.branches.find(b => b.branch_id === proof.newBranch)
  if (!created || created.parent_branch_id !== view.branch_id || created.from_revision_id !== proof.target.revision_id
    || created.saved_head_revision_id !== proof.target.revision_id || created.display_name !== proof.command.display_name
    || directory.branches.find(b => b.branch_id === view.branch_id)?.saved_head_revision_id !== view.saved_head_revision_id) {
    throw new Error('Could not verify both Branches at their reviewed positions. Reload the Branch list.')
  }
  return {created,directory}
}

export async function reviewManualRestore(view: ManualView,row: ManualSavedRow,commandId: string,signal: AbortSignal):
Promise<ManualRestoreReview> {
  if (view.draft_version || row.is_branch_head || !id(commandId)) throw new Error('Restore needs an earlier Saved revision and a clean draft')
  const value = await managedRequest(target(view,row) + '/restore-preflight',undefined,signal)
  if (!record(value) || !sameScope(view,value) || !sameHead(view,value.source_saved_revision) || !bound(value.target_saved_revision,row)
    || !record(value.review) || !digest(value.review.expected_review_fingerprint)) {
    throw new Error('Manual Restore review differs from the selected Saved revision')
  }
  return {commandId,fingerprint:value.review.expected_review_fingerprint,target:row}
}

export async function confirmManualRestore(view: ManualView,proof: ManualRestoreReview,signal: AbortSignal) {
  const value = await managedRequest(target(view,proof.target) + '/restore',{
    command_id:proof.commandId,expected_review_fingerprint:proof.fingerprint,explicit_confirmation:true,
  },signal)
  if (!record(value) || !sameScope(view,value) || value.target_saved_revision_id !== proof.target.revision_id
    || !id(value.revision_id) || value.revision_id === view.saved_head_revision_id || value.revision_id === proof.target.revision_id
    || !digest(value.root)) throw new Error('Manual Restore result is not bound to the review')
  return {revision:value.revision_id,root:value.root}
}
