import {validateTourPreview, validateTourView, type TourCommand, type TourPreview, type TourView} from './calendarTour'
import {digest, managedBranchApi, managedRequestWithHeaders, ownedEditionId, record} from './gen2Managed'
import {readDeferredSeasons} from './gen2ClosedSeasons'
import {inspectManagedDraftPromotionStatus} from './gen2ManagedDraftPromotion'
import {readWithdrawalOptions, type WithdrawalOptions} from './gen2ManagedWithdrawal'

export type AutoEntryStage = 'announce' | 'main' | 'qualification' | 'draw'
export type PendingAutoEntry = {edition_id:string; stage:AutoEntryStage; command_id:string}
export type AutoEntryOutcome = {edition_id:string; stage:'draw'; outcome:'drawn' | 'insufficient_applications'}
const portfolioStages = ['schedule', 'decide', 'draw', 'finals-admission', 'finals-draw'] as const
export type PortfolioStage = typeof portfolioStages[number]
export type PendingPortfolioEntry = {command_id:string; data:{
  schema_version:'native_entry_portfolio_slot.v1'|'native_entry_portfolio_slot.v2'; stage:PortfolioStage; ordinal:number; edition_id:string | null
}}
export type PortfolioRead = {
  editions: {edition_id:string; main:number; qualification:number; outcome:null|'drawn'|'insufficient_applications'}[]
  slot: null | [number,number]
  past?: number  // Editions of earlier weeks; their lists load on demand from gen2EntryLists.
}
export type EntryCommitmentNotice = {player_id:string; editions:[string,string];
  reason:'potential_schedule_overlap'|'travel_unresolved'; timing:'main_close'|'final_commitment'}
export type ManagedDraftRecovery = {status:'verified_working_draft'|'journal_requires_review'; entries:number}
export function readManagedDraftRecovery(value: unknown, view: Pick<TourView,'saved'|'saved_head_revision_id'>): ManagedDraftRecovery | undefined {
  if (value === undefined) return
  if (!record(value) || value.schema_version !== 'gen2_admin_draft_recovery.v1'
    || (value.status !== 'verified_working_draft' && value.status !== 'journal_requires_review')
    || typeof value.entries !== 'number' || !Number.isSafeInteger(value.entries) || value.entries < 1
    || value.saved_head_revision_id !== view.saved_head_revision_id
    || (value.status === 'verified_working_draft' && view.saved !== false)) {
    throw new Error('Working Draft recovery does not match the live Saved position')
  }
  return {status:value.status,entries:value.entries}
}
export type ManagedTour = {view: TourView; snapshot: string; pendingAutoEntry?:PendingAutoEntry; withdrawalOptions?:WithdrawalOptions;
  pendingPortfolioEntry?:PendingPortfolioEntry; portfolioRead?:PortfolioRead; autoEntryOutcome?:AutoEntryOutcome; commitmentAttention?:EntryCommitmentNotice[]; draftRecovery?:ManagedDraftRecovery}

export function readPendingAutoEntry(value: unknown): PendingAutoEntry | undefined {
  if (value === undefined || value === null) return
  if (!record(value) || !ownedEditionId(value.edition_id)
      || (value.stage !== 'announce' && value.stage !== 'main' && value.stage !== 'qualification' && value.stage !== 'draw')
      || value.command_id !== `native-entry:${value.edition_id}:${value.stage}`) {
    throw new Error('Automatic Entry stage is not tied to the exact Edition')
  }
  return {edition_id:value.edition_id, stage:value.stage, command_id:value.command_id}
}
export function readPendingPortfolioEntry(value: unknown, runOrdinal: number): PendingPortfolioEntry | undefined {
  if (!record(value) || !Object.prototype.hasOwnProperty.call(value, 'data')) return
  const {data} = value
  const invalid = () => Error('Automatic Entry portfolio command is not tied to the exact Run position')
  if (!record(data) || (data.schema_version !== 'native_entry_portfolio_slot.v1'
    && !((data.schema_version === 'native_entry_portfolio_slot.v2')
      && data.stage === 'decide'))
    || !portfolioStages.some(stage => stage === data.stage)
    || typeof data.ordinal !== 'number' || !Number.isSafeInteger(data.ordinal) || data.ordinal < 1 || data.ordinal > 8
    || data.stage !== value.stage || Object.keys(data).length !== 4
    || !Number.isSafeInteger(runOrdinal) || runOrdinal < 0) throw invalid()
  if (data.stage === 'draw'
    ? (!ownedEditionId(data.edition_id)
      || data.ordinal !== 1 || value.edition_id !== data.edition_id
      || value.command_id !== `native-portfolio:draw:${data.edition_id}`)
    : (data.edition_id !== null || (data.stage !== 'decide' && data.ordinal !== 1) || value.edition_id !== 'entry-portfolio'
      || value.command_id !== `native-portfolio:${data.stage}:${runOrdinal}:${data.ordinal}`)) throw invalid()
  if (typeof value.command_id !== 'string' || (data.edition_id !== null && typeof data.edition_id !== 'string')) throw invalid()
  return {command_id:value.command_id, data:{schema_version:data.schema_version,stage:data.stage as PortfolioStage,
    ordinal:data.ordinal,edition_id:data.edition_id}}
}
export function readPortfolio(value: unknown): PortfolioRead | undefined {
  if (value === undefined || value === null) return
  const invalid = () => Error('Invalid authenticated Entry portfolio view')
  if (!record(value) || !Array.isArray(value.edition_lists)) throw invalid()
  const past = value.past_editions
  if (past !== undefined && (typeof past !== 'number' || !Number.isSafeInteger(past) || past < 1)) throw invalid()
  let slot: PortfolioRead['slot'] = null
  const raw = value.saved_slot
  if (raw !== null) {
    if (!Array.isArray(raw) || raw.length !== 2 || !Number.isSafeInteger(raw[0]) || raw[0] < 0
      || !Number.isSafeInteger(raw[1]) || raw[1] < 1 || raw[1] > 8) throw invalid()
    slot = [raw[0],raw[1]]
  }
  const editionIds = new Set<string>()
  const editions = value.edition_lists.map((row):PortfolioRead['editions'][number] => {
    if (!record(row) || !ownedEditionId(row.edition_id) || editionIds.has(row.edition_id)
      || !Array.isArray(row.applications)
      || (row.draw_outcome !== null && row.draw_outcome !== 'drawn' && row.draw_outcome !== 'insufficient_applications')) {
      throw invalid()
    }
    editionIds.add(row.edition_id)
    const applicants = new Set<string>()
    let main = 0, qualification = 0
    for (const app of row.applications) {
      if (!record(app) || typeof app.player_id !== 'string' || !app.player_id || applicants.has(app.player_id)
        || (app.status !== 'confirmed' && app.status !== 'provisional')) throw invalid()
      applicants.add(app.player_id)
      if (app.origin === 'main') main += 1
      else if (app.origin === 'qualification') qualification += 1
      else throw invalid()
    }
    return {edition_id:row.edition_id,main,qualification,outcome:row.draw_outcome}
  })
  return {editions,slot,...(past === undefined ? {} : {past})}
}

export function readCommitmentAttention(value:unknown, portfolio?:PortfolioRead):EntryCommitmentNotice[]|undefined {
  if (value === undefined) return
  const editionIds = new Set(portfolio?.editions.map(row => row.edition_id))
  const invalid = () => Error('Invalid authenticated Entry commitment warning')
  if (!Array.isArray(value) || !editionIds.size) throw invalid()
  return value.map(row => {
    if (!record(row) || typeof row.player_id !== 'string' || !row.player_id ||
      !Array.isArray(row.editions) || row.editions.length !== 2 ||
      typeof row.editions[0] !== 'string' || typeof row.editions[1] !== 'string' ||
      row.editions[0] >= row.editions[1] || !row.editions.every(e => editionIds.has(e)) ||
      (row.reason !== 'potential_schedule_overlap' && row.reason !== 'travel_unresolved') ||
      (row.timing !== 'main_close' && row.timing !== 'final_commitment')) throw invalid()
    return {player_id:row.player_id,editions:[row.editions[0], row.editions[1]],reason:row.reason,timing:row.timing}
  })
}

export function readAutoEntryOutcome(value: unknown): AutoEntryOutcome | undefined {
  if (value === undefined || value === null) return
  if (!record(value) || !ownedEditionId(value.edition_id) || value.stage !== 'draw'
      || (value.outcome !== 'drawn' && value.outcome !== 'insufficient_applications')) {
    throw new Error('Invalid saved automatic Entry outcome')
  }
  return {edition_id:value.edition_id, stage:value.stage, outcome:value.outcome}
}

const tourPath = (run: string, branch: string) => managedBranchApi(run, branch) + '/calendar-tour'

export type ManagedTourOpening = {seasonIndex:number; week:number; savedRevisionId:string; pendingDraftEntries:number}

export async function inspectManagedTourOpening(run:string, branch:string, signal:AbortSignal):Promise<ManagedTourOpening> {
  const {value, snapshot} = await managedRequestWithHeaders(tourPath(run, branch) + '/opening-status', undefined, signal)
  const whole = (candidate: unknown, min: number): candidate is number =>
    typeof candidate === 'number' && Number.isSafeInteger(candidate) && candidate >= min
  if (snapshot !== null || !record(value) || value.schema_version !== 'gen2_managed_tour_opening.v1'
    || value.run_id !== run || value.branch_id !== branch || typeof value.saved_head_revision_id !== 'string'
    || !/^[a-zA-Z0-9._-]{1,128}$/.test(value.saved_head_revision_id)
    || !whole(value.season_index, 0) || !whole(value.week, 1) || !whole(value.pending_draft_entries, 0)) {
    throw Error('Opening status is not tied to this Run and Branch')
  }
  return {seasonIndex:value.season_index, week:value.week, savedRevisionId:value.saved_head_revision_id,
    pendingDraftEntries:value.pending_draft_entries}
}

export async function inspectManagedTour(run: string, branch: string, signal?: AbortSignal): Promise<ManagedTour> {
  const {value, snapshot} = await managedRequestWithHeaders(tourPath(run, branch), undefined, signal)
  if (!snapshot || snapshot.length > 512 || !record(value)) throw new Error('Gen II Tour snapshot proof is unavailable')
  const view = validateTourView(value as TourView, run, branch)
  if (!view.state || !digest(view.tour_fingerprint) || !digest(view.checkpoint_fingerprint)
    || !Number.isSafeInteger(view.draft_version) || view.draft_version < 0 || typeof view.saved !== 'boolean'
    || !record(view.edition_evidence)) throw new Error('Gen II Tour state is incomplete')
  inspectManagedDraftPromotionStatus(value)
  readDeferredSeasons(view)
  const {week} = view.state
  const pendingPortfolioEntry = readPendingPortfolioEntry(value.pending_auto_entry,
    week.season_index * week.calendar.weeks_per_year + week.week - 1)
  const pendingAutoEntry = pendingPortfolioEntry ? undefined : readPendingAutoEntry(value.pending_auto_entry)
  const portfolioRead = readPortfolio(value.entry_portfolio)
  const draftRecovery = readManagedDraftRecovery(value.draft_recovery, view)
  const autoEntryOutcome = readAutoEntryOutcome(value.auto_entry_result)
  const commitmentAttention = readCommitmentAttention(value.entry_commitment_attention,portfolioRead)
  const withdrawalOptions = readWithdrawalOptions(value.pre_draw_withdrawal_options,view)
  if (withdrawalOptions && (pendingAutoEntry?.stage !== 'draw' || pendingAutoEntry.edition_id !== withdrawalOptions.editionId)) {
    throw Error('Withdrawal availability does not match the owned pending Draw')
  }
  return {view, snapshot, ...(draftRecovery ? {draftRecovery} : {}), ...(withdrawalOptions ? {withdrawalOptions} : {}), ...(pendingAutoEntry ? {pendingAutoEntry} : {}),
    ...(pendingPortfolioEntry ? {pendingPortfolioEntry} : {}), ...(portfolioRead ? {portfolioRead} : {}),
    ...(autoEntryOutcome ? {autoEntryOutcome} : {}), ...(commitmentAttention ? {commitmentAttention} : {})}
}

export async function previewManagedTour(current: ManagedTour, command: TourCommand, signal?: AbortSignal): Promise<TourPreview> {
  const {view, snapshot} = current
  const {value} = await managedRequestWithHeaders(tourPath(view.run_id, view.branch_id) + '/preview', command, signal, snapshot)
  if (!record(value) || !record(value.impact)) throw new Error('Gen II Tour preview could not be verified')
  return validateTourPreview(value as TourPreview, command, view.run_id, view.branch_id)
}

export async function executeManagedTour(current: ManagedTour, review: TourPreview, signal?: AbortSignal): Promise<ManagedTour> {
  const {view, snapshot} = current
  await managedRequestWithHeaders(tourPath(view.run_id, view.branch_id) + '/execute', {
    command: review.command, expected_preview_fingerprint: review.preview_fingerprint, explicit_confirmation: true,
  }, signal, snapshot)
  const latest = await inspectManagedTour(view.run_id, view.branch_id, signal)
  if (latest.view.saved || latest.view.saved_head_revision_id !== view.saved_head_revision_id
    || latest.view.draft_version !== view.draft_version + 1) {
    throw new Error('Gen II Tour changed after execution; reload before continuing')
  }
  return latest
}

export async function saveManagedTour(current: ManagedTour, signal?: AbortSignal): Promise<ManagedTour> {
  const {view, snapshot} = current
  const {value} = await managedRequestWithHeaders(tourPath(view.run_id, view.branch_id) + '/save', {
    expected_draft_version: view.draft_version, expected_calendar_tour_fingerprint: view.tour_fingerprint,
  }, signal, snapshot)
  if (!record(value) || value.schema_version !== 'calendar_tour_save_receipt.v1'
    || value.run_id !== view.run_id || value.branch_id !== view.branch_id || !record(value.saved_revision)
    || value.saved_revision.run_id !== view.run_id || value.saved_revision.branch_id !== view.branch_id
    || typeof value.saved_revision.revision_id !== 'string' || value.saved_revision.revision_id === view.saved_head_revision_id
    || value.saved_revision.parent_revision_id !== view.saved_head_revision_id) {
    throw new Error('Gen II Tour Save receipt is invalid; reload before continuing')
  }
  const latest = await inspectManagedTour(view.run_id, view.branch_id, signal)
  if (!latest.view.saved || latest.view.saved_head_revision_id !== value.saved_revision.revision_id
    || latest.view.tour_fingerprint !== view.tour_fingerprint) {
    throw new Error('Gen II Tour changed after Save; reload before continuing')
  }
  return latest
}

export type ManagedSavedRow = {
  revision_id: string; root: string; revision_branch_id: string; sequence: number;
  parent_root: string | null; sporting_branch_id: string;
  kind: string; parent_revision_id: string | null; is_shared_revision: boolean; is_branch_head: boolean
}
export type ManagedSavedPage = {head_root: string; saved_revisions: ManagedSavedRow[]; next_before_revision_id: string | null; total_count: number}
// Mirror L5 ROOT_KINDS. A compact snapshot can retain a sporting owner
// distinct from the pointer on which its shortened history starts.
const savedRoots = new Set(['g2_l5_migration','g2_l5_creation','g2_l5_manual_creation',
  'g2_l5_fax_setup_creation','g2_l5_compact_snapshot_base'])

function savedEdge(parent: ManagedSavedRow, child: ManagedSavedRow) {
  if (child.parent_revision_id !== parent.revision_id || child.parent_root !== parent.root
    || child.sporting_branch_id !== parent.sporting_branch_id) return false
  // A fork starts its own sequence but retains the original sporting owner.
  if (child.kind === 'g2_ledger_fork') return child.sequence === 1 && child.revision_branch_id !== parent.revision_branch_id
  return child.revision_branch_id === parent.revision_branch_id && child.sequence === parent.sequence + 1
}

function checkSavedChain(rows: ManagedSavedRow[], total: number, cursor: string | null, includesHead: boolean) {
  const ids = new Set(rows.map(row => row.revision_id))
  const first = rows[0]
  if (!first || ids.size !== rows.length || rows.length > total
    || rows.some((row,i) => row.is_branch_head !== (includesHead && i === rows.length - 1)
      || (i > 0 && !savedEdge(rows[i-1],row)))
    || (first.parent_revision_id !== null && ids.has(first.parent_revision_id))
    || (cursor === null ? first.parent_revision_id !== null : cursor !== first.revision_id || first.parent_revision_id === null)
    || (includesHead && (cursor === null) !== (rows.length === total))) {
    throw new Error('Saved history is incomplete or unordered')
  }
}

export function prependSavedHistory(current: ManagedSavedPage, older: ManagedSavedPage): ManagedSavedPage {
  if (current.next_before_revision_id !== current.saved_revisions[0].revision_id
    || older.head_root !== current.head_root || older.total_count !== current.total_count) {
    throw new Error('Saved history changed between pages')
  }
  const rows = [...older.saved_revisions, ...current.saved_revisions]
  checkSavedChain(rows,current.total_count,older.next_before_revision_id,true)
  return {...older, saved_revisions:rows}
}

export async function inspectManagedSavedHistory(view: TourView, before?: string, signal?: AbortSignal): Promise<ManagedSavedPage> {
  const request = new URLSearchParams({limit:'50'})
  if (before) request.set('before_revision_id', before)
  const {value} = await managedRequestWithHeaders(tourPath(view.run_id, view.branch_id) + '/saved-revisions?' + request, undefined, signal)
  if (!record(value) || value.schema_version !== 'gen2_saved_history.v1' || value.run_id !== view.run_id
    || value.branch_id !== view.branch_id || value.saved_head_revision_id !== view.saved_head_revision_id
    || typeof value.sporting_branch_id !== 'string' || !value.sporting_branch_id
    || !digest(value.head_root) || typeof value.total_count !== 'number' || !Number.isSafeInteger(value.total_count)
    || !(value.next_before_revision_id === null || typeof value.next_before_revision_id === 'string') || !Array.isArray(value.saved_revisions)) {
    throw new Error('Saved history does not match the loaded career and Branch')
  }
  const rows = value.saved_revisions.map(row => {
    if (!record(row) || typeof row.revision_id !== 'string' || !row.revision_id || !digest(row.root)
      || typeof row.revision_branch_id !== 'string' || !row.revision_branch_id || row.sporting_branch_id !== value.sporting_branch_id
      || typeof row.sequence !== 'number' || !Number.isSafeInteger(row.sequence) || row.sequence < 1
      || typeof row.kind !== 'string' || !row.kind
      || savedRoots.has(row.kind) !== (row.parent_revision_id === null)
      || (row.parent_revision_id === null
        ? row.parent_root !== null || row.sequence !== 1
          || (row.kind !== 'g2_l5_compact_snapshot_base' && row.revision_branch_id !== row.sporting_branch_id)
        : typeof row.parent_revision_id !== 'string' || !row.parent_revision_id || !digest(row.parent_root)
          || (row.kind === 'g2_ledger_fork') !== (row.sequence === 1))
      || row.is_shared_revision !== (row.revision_branch_id !== view.branch_id)
      || row.is_branch_head !== (row.revision_id === view.saved_head_revision_id)
      || (row.is_branch_head && (row.is_shared_revision || row.root !== value.head_root))) {
      throw new Error('Saved history row is invalid')
    }
    return row as ManagedSavedRow
  })
  checkSavedChain(rows,value.total_count,value.next_before_revision_id,before === undefined)
  return {head_root:value.head_root, saved_revisions:rows, next_before_revision_id:value.next_before_revision_id, total_count:value.total_count}
}

export async function inspectManagedSavedRevision(view: TourView, row: ManagedSavedRow, signal?: AbortSignal):
Promise<{season_index: number; week: number}> {
  const path = tourPath(view.run_id, view.branch_id) + '/saved-revisions/' + encodeURIComponent(row.revision_id)
  const {value} = await managedRequestWithHeaders(path, undefined, signal)
  if (!record(value) || value.schema_version !== 'gen2_saved_history_detail.v1' || value.run_id !== view.run_id
    || value.branch_id !== view.branch_id || value.revision_id !== row.revision_id || value.root !== row.root
    || value.parent_revision_id !== row.parent_revision_id || value.parent_root !== row.parent_root
    || value.sequence !== row.sequence || value.kind !== row.kind || value.revision_branch_id !== row.revision_branch_id
    || value.sporting_branch_id !== row.sporting_branch_id || value.is_shared_revision !== row.is_shared_revision
    || value.is_branch_head !== row.is_branch_head
    || !record(value.week) || typeof value.week.season_index !== 'number' || typeof value.week.week !== 'number'
    || !Number.isSafeInteger(value.week.season_index) || !Number.isSafeInteger(value.week.week)
    || value.week.season_index < 0 || value.week.week < 1) {
    throw new Error('Saved revision detail does not match its verified lineage')
  }
  return {season_index:value.week.season_index, week:value.week.week}
}

export type ManagedSavedSelection = {row: ManagedSavedRow; season_index: number; week: number}
type RestoreProof = {
  expected_head_revision_id: string; expected_head_root: string; expected_draft_version: number;
  expected_target_root: string; expected_review_fingerprint: string;
}
type RestoreTarget = {
  revision_id: string; root: string; sequence: number; season_index: number; week: number;
  checkpoint_fingerprint: string; tour_fingerprint: string;
}
export type ManagedRestoreReview = {
  run_id: string; branch_id: string; snapshot: string; source_sequence: number;
  proof: RestoreProof; target: RestoreTarget;
}

function restorePath(run: string, branch: string, id: string): string {
  if (!/^[A-Za-z0-9_-]{1,128}$/.test(id)) throw new Error('Invalid managed revision identity')
  return tourPath(run, branch) + '/saved-revisions/' + encodeURIComponent(id)
}

function readRestoreTarget(value: unknown): RestoreTarget {
  if (!record(value) || typeof value.revision_id !== 'string' || !digest(value.root)
    || typeof value.sequence !== 'number' || !Number.isSafeInteger(value.sequence) || value.sequence < 0
    || !record(value.week) || typeof value.week.season_index !== 'number' || typeof value.week.week !== 'number'
    || !Number.isSafeInteger(value.week.season_index) || value.week.season_index < 0
    || !Number.isSafeInteger(value.week.week) || value.week.week < 1
    || !digest(value.checkpoint_fingerprint) || !digest(value.tour_fingerprint)) {
    throw new Error('Invalid Gen II Restore target')
  }
  return {revision_id:value.revision_id, root:value.root, sequence:value.sequence,
    season_index:value.week.season_index, week:value.week.week,
    checkpoint_fingerprint:value.checkpoint_fingerprint, tour_fingerprint:value.tour_fingerprint}
}

export async function previewManagedRestore(current: ManagedTour, source: ManagedSavedRow, selected: ManagedSavedSelection,
  signal?: AbortSignal): Promise<ManagedRestoreReview> {
  const {view} = current
  if (!view.saved || !source.is_branch_head || source.revision_branch_id !== view.branch_id
    || source.revision_id !== view.saved_head_revision_id || selected.row.is_branch_head
    || selected.row.revision_id === view.saved_head_revision_id) throw new Error('Restore requires an earlier revision and a clean, verified Saved HEAD')
  const {value,snapshot} = await managedRequestWithHeaders(
    restorePath(view.run_id, view.branch_id, selected.row.revision_id) + '/restore-preflight', undefined, signal)
  if (snapshot !== current.snapshot || !record(value) || value.schema_version !== 'gen2_saved_restore_preflight.v1'
    || value.run_id !== view.run_id || value.branch_id !== view.branch_id || value.can_restore !== true
    || !record(value.review) || value.review.expected_head_revision_id !== source.revision_id
    || value.review.expected_head_root !== source.root || value.review.expected_draft_version !== view.draft_version
    || value.review.expected_target_root !== selected.row.root || !digest(value.review.expected_review_fingerprint)) {
    throw new Error('Gen II changed or Restore review does not match the selected history; reload before reviewing again')
  }
  const target = readRestoreTarget(value.target_saved_revision)
  if (target.revision_id !== selected.row.revision_id || target.root !== selected.row.root
    || target.sequence !== selected.row.sequence || target.season_index !== selected.season_index || target.week !== selected.week) {
    throw new Error('Gen II Restore review has a different target')
  }
  return {run_id: view.run_id, branch_id: view.branch_id, snapshot: current.snapshot,
    source_sequence:source.sequence, target, proof: {
      expected_head_revision_id: source.revision_id, expected_head_root: source.root,
      expected_draft_version: view.draft_version, expected_target_root: target.root,
      expected_review_fingerprint: value.review.expected_review_fingerprint,
    }}
}

export async function restoreManagedTour(current: ManagedTour, review: ManagedRestoreReview,
  signal?: AbortSignal): Promise<ManagedTour> {
  const {view} = current
  if (!view.saved || review.run_id !== view.run_id || review.branch_id !== view.branch_id || review.snapshot !== current.snapshot
    || review.proof.expected_head_revision_id !== view.saved_head_revision_id
    || review.proof.expected_draft_version !== view.draft_version) throw new Error('Gen II Restore review is stale; reload before reviewing again')
  const {value,snapshot} = await managedRequestWithHeaders(restorePath(review.run_id, review.branch_id, review.target.revision_id) + '/restore',
    {...review.proof, explicit_confirmation:true}, signal, review.snapshot)
  if (!snapshot || snapshot === current.snapshot || !record(value) || value.schema_version !== 'gen2_saved_restore_receipt.v1'
    || value.run_id !== review.run_id || value.branch_id !== review.branch_id || !record(value.saved_revision)
    || !record(value.recovery_authority) || !record(value.working_draft)) throw new Error('Gen II Restore receipt could not be verified')
  const saved = value.saved_revision, previous = value.recovery_authority, draft = value.working_draft
  const target = readRestoreTarget(value.target_saved_revision)
  if (Object.entries(review.target).some(([field, expected]) => target[field as keyof RestoreTarget] !== expected)
    || typeof saved.revision_id !== 'string' || saved.revision_id === target.revision_id
    || saved.revision_id === review.proof.expected_head_revision_id || saved.run_id !== review.run_id || saved.branch_id !== review.branch_id
    || saved.sequence !== review.source_sequence + 1 || saved.kind !== 'branch_restore_saved_revision'
    || saved.parent_revision_id !== review.proof.expected_head_revision_id || saved.parent_root !== review.proof.expected_head_root
    || !digest(saved.content_hash) || saved.content_hash_algorithm !== 'g2.l5'
    || previous.kind !== 'authenticated_saved_parent' || previous.revision_id !== saved.parent_revision_id || previous.root !== saved.parent_root
    || draft.status !== 'clean' || draft.change_count !== 0 || !Number.isSafeInteger(draft.draft_version)
    || draft.base_saved_revision_id !== saved.revision_id) throw new Error('Gen II Restore receipt differs from the reviewed history')
  const latest = await inspectManagedTour(review.run_id, review.branch_id, signal)
  if (latest.snapshot !== snapshot || !latest.view.saved || latest.view.saved_head_revision_id !== saved.revision_id
    || latest.view.draft_version !== draft.draft_version || latest.view.checkpoint_fingerprint !== target.checkpoint_fingerprint
    || latest.view.tour_fingerprint !== target.tour_fingerprint || latest.view.state?.week.season_index !== target.season_index
    || latest.view.state?.week.week !== target.week) throw new Error('Gen II changed after Restore; reload before continuing')
  // Require the new and preserved former HEAD to be consecutive under the verified new lineage.
  const {saved_revisions: revisions} = await inspectManagedSavedHistory(latest.view, undefined, signal)
  const head = revisions[revisions.length - 1], retained = revisions[revisions.length - 2]
  if (!head || head.root !== saved.content_hash || head.parent_revision_id !== saved.parent_revision_id
    || !retained || retained.revision_id !== previous.revision_id || retained.root !== previous.root) {
    throw new Error('Gen II Restore lineage could not be verified; reload before continuing')
  }
  return latest
}

export type ManagedSavedRanking = {
  ranking_week: {season_index: number; week: number}
  ranking_fingerprint: string
  total_rows: number
  rows: {rank: number; player_id: string; display_name: string | null; points: number}[]
}

export async function inspectManagedSavedRanking(view: TourView, row: ManagedSavedRow, signal: AbortSignal): Promise<ManagedSavedRanking> {
  const path = tourPath(view.run_id, view.branch_id) + '/saved-revisions/' + encodeURIComponent(row.revision_id) + '/ranking'
  const {value} = await managedRequestWithHeaders(path, undefined, signal)
  if (!record(value) || value.schema_version !== 'gen2_managed_saved_ranking.v1'
    || value.run_id !== view.run_id || value.branch_id !== view.branch_id || value.revision_id !== row.revision_id
    || value.root !== row.root || !digest(value.ranking_fingerprint) || !record(value.ranking_week)
    || !Number.isSafeInteger(value.ranking_week.season_index) || !Number.isSafeInteger(value.ranking_week.week)
    || !Number.isSafeInteger(value.total_rows) || !Array.isArray(value.rows)
    || value.rows.length > 30 || (value.total_rows as number) < value.rows.length
    || !value.rows.every(r => record(r) && Number.isSafeInteger(r.rank) && typeof r.player_id === 'string'
      && (r.display_name === null || typeof r.display_name === 'string') && Number.isSafeInteger(r.points))
    || new Set(value.rows.map(r => r.player_id)).size !== value.rows.length) {
    throw Error('Saved ranking is not bound to the reviewed revision')
  }
  return value as unknown as ManagedSavedRanking
}
