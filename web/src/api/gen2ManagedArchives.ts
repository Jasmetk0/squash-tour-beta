/** Typed loopback API client for native Gen II Portable Career Export, Import, and Jobs. */

import { managedRequest, record } from './gen2Managed'

const ARCHIVE_ROOT = '/admin/gen2/archives'
export const ARCHIVE_MEDIA_TYPE = 'application/vnd.squash.gen2-archive+zip'

export type ExportMode = 'full_run' | 'custom_branches' | 'compact_snapshot'
export type ImportMode = 'new' | 'replace_existing' | 'independent_copy'

type ArchiveExportSelection = { run_id: string; mode: ExportMode; selected_branch_ids?: string[]; branch_id?: string }
type ArchiveExportConfirmation = ArchiveExportSelection & {
  expected_branch_heads: Record<string, [string, string]>
  expected_archive_digest: string
}

export type ArchiveBranchSummary = {
  branch_id: string
  display_name: string
  status: 'active' | 'archived'
  head_revision_id: string
  head_root: string
  parent_branch_id: string | null
  from_revision_id: string | null
  role: 'included' | 'selected' | 'dependency'
  revision_count: number
}

export type ArchiveExportPreview = {
  format: string
  scope: string
  archive_digest: string
  archive_size_bytes: number
  run_id: string
  sporting_run_id?: string
  primary_branch_id: string
  display_name: string
  payload_schema_version: string
  branches: ArchiveBranchSummary[]
  expected_branch_heads: Record<string, [string, string]>
  omitted_branch_ids: string[]
  omitted_areas: string[]
  revision_count: number
  blob_count: number
  compact_source: Record<string, unknown> | null
}

export type ArchiveConflict = {
  code: string
  message: string
  suggested_display_name?: string
}

export type SameRunBranchDiff = {
  branch_id: string
  relation: 'identical' | 'archive_ahead' | 'local_ahead' | 'diverged' | 'only_in_archive' | 'only_in_local'
  local: { head_revision_id: string; revision_count: number } | null
  archive: { head_revision_id: string; revision_count: number } | null
}

export type SameRunDiff = {
  run_id: string
  sporting_run_id?: string
  local_display_name: string
  archive_display_name: string
  local_has_unsaved_draft: boolean
  overall_relation: string
  branches: SameRunBranchDiff[]
  available_resolutions: {
    replace_existing: { supported: boolean; requires_safety_backup: boolean; blocked_by_unsaved_draft: boolean }
    independent_copy: { supported: boolean; schema_version?: string; rng_identity_policy?: string }
  }
}

export type ArchiveImportPreview = ArchiveExportPreview & {
  mode: ImportMode
  target_display_name: string
  suggested_display_name: string | null
  conflicts: ArchiveConflict[]
  same_run_diff: SameRunDiff | null
  can_import: boolean
  preview_fingerprint: string
}

export type ArchiveImportReceipt = {
  command_id: string
  preview_fingerprint: string
  mode: ImportMode
  archive_digest: string
  run_id: string
  sporting_run_id?: string
  branch_id: string
  display_name: string
  restored_branch_ids: string[]
  revision_count: number
  safety_backup: { backup_id: string; database_sha256: string } | null
  independent_copy_provenance?: {
    schema_version: string
    local_run_id: string
    sporting_run_id: string
    rng_identity_policy: string
  } | null
}

function matchesImportOwner(receipt: ArchiveImportReceipt, preview: ArchiveImportPreview): boolean {
  const owner = preview.sporting_run_id ?? preview.run_id
  if (!receipt.run_id || receipt.sporting_run_id !== owner) return false
  if (preview.mode !== 'independent_copy') return receipt.run_id === preview.run_id
  const copy = receipt.independent_copy_provenance
  return receipt.run_id !== preview.run_id && receipt.run_id !== owner
    && copy?.local_run_id === receipt.run_id && copy.sporting_run_id === owner
}

function matchesImportBranches(receipt: ArchiveImportReceipt, preview: ArchiveImportPreview): boolean {
  const restored = receipt.restored_branch_ids
  if (!Array.isArray(restored) || restored.length !== preview.branches.length) return false
  const ids = new Set(restored)
  return ids.size === restored.length && ids.has(receipt.branch_id)
    && preview.branches.every(branch => ids.has(branch.branch_id))
}

export function matchesImportReview(
  receipt: ArchiveImportReceipt,
  preview: ArchiveImportPreview,
  commandId: string,
): boolean {
  if (!receipt || receipt.command_id !== commandId || receipt.mode !== preview.mode) return false
  if (receipt.preview_fingerprint !== preview.preview_fingerprint) return false
  if (receipt.archive_digest !== preview.archive_digest) return false
  if (preview.mode === 'replace_existing' && !receipt.safety_backup?.backup_id) return false
  return receipt.display_name === preview.target_display_name
    && matchesImportOwner(receipt, preview) && matchesImportBranches(receipt, preview)
}

export type ArchiveJobSnapshot = {
  job_id: string
  kind: 'export' | 'import_preview' | 'import_confirm'
  status: 'queued' | 'running' | 'completed' | 'cancelled' | 'failed'
  stage: string
  cancellable?: boolean
  commit_entered?: boolean
  cancel_requested?: boolean
  progress: { current: number; total: number; percent: number }
  result: Record<string, unknown> | null
  error: { code: string; message: string } | null
  download_ready: boolean
  download_filename: string | null
}

export class ArchiveApiError extends Error {
  readonly status: number
  readonly code?: string

  constructor(message: string, status: number, code?: string) {
    super(message)
    this.name = 'ArchiveApiError'
    this.status = status
    this.code = code
  }
}

export function formatArchiveBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KiB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MiB`
}

async function parseArchiveError(response: Response): Promise<ArchiveApiError> {
  try {
    const parsed: unknown = await response.json()
    const detail = record(parsed) ? parsed.detail : undefined
    if (typeof detail === 'string' && detail) return new ArchiveApiError(detail, response.status)
    if (record(detail) && typeof detail.message === 'string' && detail.message) {
      const code = typeof detail.code === 'string' ? detail.code : undefined
      return new ArchiveApiError(detail.message, response.status, code)
    }
  } catch {
    /* ignore non-JSON error body */
  }
  return new ArchiveApiError(`Archive request failed (${response.status})`, response.status)
}

function filenameFromDisposition(header: string | null, fallback: string): string {
  const match = header?.match(/filename="([^"]+)"/)
  return match?.[1] ?? fallback
}

const exportContracts = {
  full_run: ['gen2_l5_full_archive.v1', 'full_saved_run'],
  custom_branches: ['gen2_l5_custom_archive.v1', 'custom_saved_branches'],
  compact_snapshot: ['gen2_l5_compact_snapshot.v1', 'compact_saved_branch_snapshot'],
} as const

function matchesExportSelection(preview: ArchiveExportPreview, input: ArchiveExportSelection): boolean {
  const [format, scope] = exportContracts[input.mode]
  if (preview.run_id !== input.run_id || preview.format !== format || preview.scope !== scope) return false
  if (input.mode === 'full_run') {
    return !preview.omitted_branch_ids.length && preview.branches.every(branch => branch.role === 'included')
  }
  if (input.mode === 'compact_snapshot') {
    const [branch] = preview.branches
    return preview.branches.length === 1 && branch?.role === 'selected'
      && branch.branch_id === preview.primary_branch_id
      && (input.branch_id === undefined || branch.branch_id === input.branch_id)
  }
  const selected = new Set(input.selected_branch_ids)
  if (selected.size === 0 || selected.size !== input.selected_branch_ids?.length) return false
  for (const branch of preview.branches) {
    const role = selected.delete(branch.branch_id) ? 'selected' : 'dependency'
    if (branch.role !== role) return false
  }
  return selected.size === 0
}

function matchesExportHeads(preview: ArchiveExportPreview): boolean {
  const heads = preview.expected_branch_heads
  if (!record(heads) || !Array.isArray(preview.branches) || !preview.branches.length) return false
  const remaining = new Set(Object.keys(heads))
  if (!remaining.has(preview.primary_branch_id)) return false
  if (preview.omitted_branch_ids.some(id => typeof id !== 'string' || remaining.has(id))) return false
  for (const branch of preview.branches) {
    if (!record(branch) || typeof branch.branch_id !== 'string' || !remaining.delete(branch.branch_id)) return false
    const pair = heads[branch.branch_id]
    if (!Array.isArray(pair) || pair.length !== 2 || typeof pair[0] !== 'string' || !pair[0]) return false
    if (pair[0] !== branch.head_revision_id || pair[1] !== branch.head_root || !isArchiveHash(pair[1])) return false
  }
  return remaining.size === 0
}

function isArchiveHash(value: unknown): boolean {
  return typeof value === 'string' && /^[a-f0-9]{64}$/.test(value)
}

export async function previewManagedArchiveExport(
  payload: ArchiveExportSelection,
  signal?: AbortSignal,
): Promise<ArchiveExportPreview> {
  const value = await managedRequest(ARCHIVE_ROOT + '/export/preview', payload, signal)
  if (!record(value) || !isArchiveHash(value.archive_digest) || !Array.isArray(value.omitted_branch_ids)
    || !Array.isArray(value.omitted_areas) || typeof value.archive_size_bytes !== 'number'
    || !Number.isSafeInteger(value.archive_size_bytes) || value.archive_size_bytes <= 0) {
    throw new Error('Invalid export preview response')
  }
  const preview = value as unknown as ArchiveExportPreview
  if (!matchesExportHeads(preview) || !matchesExportSelection(preview, payload)) {
    throw new Error('Export preview does not match the requested career or branches')
  }
  return preview
}

export async function downloadManagedArchiveExport(
  payload: ArchiveExportConfirmation,
  signal?: AbortSignal,
): Promise<{ blob: Blob; filename: string }> {
  const response = await fetch(ARCHIVE_ROOT + '/export', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Squash-Gen2-Intent': 'managed-v1',
    },
    body: JSON.stringify(payload),
    cache: 'no-store',
    credentials: 'same-origin',
    redirect: 'error',
    signal,
  })
  if (!response.ok) throw await parseArchiveError(response)
  return {
    blob: await response.blob(),
    filename: filenameFromDisposition(response.headers.get('Content-Disposition'), 'gen2-career.sqg2'),
  }
}

function archiveText(value: unknown): value is string {
  return typeof value === 'string' && value.trim().length > 0
}

function validJobProgress(value: unknown): boolean {
  if (!record(value) || typeof value.percent !== 'number') return false
  return Number.isInteger(value.percent) && value.percent >= 0 && value.percent <= 100
}

function validJobSnapshot(value: unknown): value is ArchiveJobSnapshot {
  if (!record(value) || !archiveText(value.job_id) || !archiveText(value.stage)) return false
  if (!archiveText(value.kind) || !['export', 'import_preview', 'import_confirm'].includes(value.kind)) return false
  if (!archiveText(value.status) || !['queued', 'running', 'completed', 'cancelled', 'failed'].includes(value.status)) return false
  const flags = [value.cancellable, value.commit_entered, value.cancel_requested, value.download_ready]
  return flags.every(flag => flag === undefined || typeof flag === 'boolean')
    && validJobProgress(value.progress)
    && (value.download_filename == null || archiveText(value.download_filename))
    && (value.result == null || record(value.result))
    && (value.error == null || (record(value.error) && archiveText(value.error.message)))
}

function checkedJobResponse(value: unknown, jobId: string): ArchiveJobSnapshot {
  if (!validJobSnapshot(value) || value.job_id !== jobId) {
    throw new Error('Archive job response does not match the requested operation')
  }
  return value
}

function acceptedArchiveJob(value: unknown, kind: ArchiveJobSnapshot['kind']): ArchiveJobSnapshot {
  if (!validJobSnapshot(value) || value.kind !== kind) {
    throw new Error('Invalid archive job acknowledgement')
  }
  return value
}

export async function startManagedExportJob(
  payload: ArchiveExportConfirmation,
  signal?: AbortSignal,
): Promise<ArchiveJobSnapshot> {
  const value = await managedRequest(ARCHIVE_ROOT + '/jobs/export', payload, signal)
  return acceptedArchiveJob(value, 'export')
}

export async function downloadArchiveJobFile(
  jobId: string,
  fallbackFilename: string,
  signal?: AbortSignal,
): Promise<{ blob: Blob; filename: string }> {
  const response = await fetch(`${ARCHIVE_ROOT}/jobs/${encodeURIComponent(jobId)}/download`, {
    method: 'GET',
    cache: 'no-store',
    credentials: 'same-origin',
    redirect: 'error',
    signal,
  })
  if (!response.ok) throw await parseArchiveError(response)
  return {
    blob: await response.blob(),
    filename: filenameFromDisposition(response.headers.get('Content-Disposition'), fallbackFilename),
  }
}

async function uploadArchivePost(
  path: string,
  file: Blob,
  signal?: AbortSignal,
): Promise<unknown> {
  const response = await fetch(path, {
    method: 'POST',
    headers: {
      Accept: 'application/json',
      'Content-Type': ARCHIVE_MEDIA_TYPE,
      'X-Squash-Gen2-Intent': 'managed-v1',
    },
    body: file,
    cache: 'no-store',
    credentials: 'same-origin',
    redirect: 'error',
    signal,
  })
  if (!response.ok) throw await parseArchiveError(response)
  return response.json()
}

type ImportConfirmOptions = {
  commandId: string
  expectedPreviewFingerprint: string
  mode: ImportMode
  targetDisplayName?: string
}

function buildImportConfirmParams(options: ImportConfirmOptions): string {
  const params = new URLSearchParams({
    command_id: options.commandId,
    expected_preview_fingerprint: options.expectedPreviewFingerprint,
    explicit_confirmation: 'true',
    mode: options.mode,
  })
  if (options.targetDisplayName?.trim()) params.set('target_display_name', options.targetDisplayName.trim())
  return params.toString()
}

export async function previewManagedArchiveImport(
  file: Blob,
  options: { mode: ImportMode; targetDisplayName?: string },
  signal?: AbortSignal,
): Promise<ArchiveImportPreview> {
  const params = new URLSearchParams({ mode: options.mode })
  if (options.targetDisplayName?.trim()) params.set('target_display_name', options.targetDisplayName.trim())
  const value = await uploadArchivePost(`${ARCHIVE_ROOT}/import/preview?${params.toString()}`, file, signal)
  if (!record(value) || value.mode !== options.mode || typeof value.preview_fingerprint !== 'string'
      || typeof value.archive_digest !== 'string' || !Array.isArray(value.branches)) {
    throw new Error('Invalid import preview response')
  }
  return value as unknown as ArchiveImportPreview
}

export async function confirmManagedArchiveImport(
  file: Blob,
  options: ImportConfirmOptions,
  signal?: AbortSignal,
): Promise<ArchiveImportReceipt> {
  const value = await uploadArchivePost(
    `${ARCHIVE_ROOT}/import/confirm?${buildImportConfirmParams(options)}`,
    file,
    signal,
  )
  return value as ArchiveImportReceipt
}

export async function pollArchiveJob(jobId: string, signal?: AbortSignal): Promise<ArchiveJobSnapshot> {
  const value = await managedRequest(`${ARCHIVE_ROOT}/jobs/${encodeURIComponent(jobId)}`, undefined, signal)
  return checkedJobResponse(value, jobId)
}

export async function waitForArchiveJob(
  initial: ArchiveJobSnapshot,
  signal: AbortSignal,
  onUpdate: (job: ArchiveJobSnapshot) => void,
): Promise<ArchiveJobSnapshot> {
  let current = initial
  onUpdate(current)
  while (current.status === 'queued' || current.status === 'running') {
    signal.throwIfAborted()
    await new Promise(resolve => window.setTimeout(resolve, 150))
    signal.throwIfAborted()
    current = await pollArchiveJob(initial.job_id, signal)
    signal.throwIfAborted()
    if (current.kind !== initial.kind) {
      throw new Error('Archive job response does not match the requested operation')
    }
    onUpdate(current)
  }
  return current
}

export async function cancelArchiveJob(jobId: string, signal?: AbortSignal): Promise<ArchiveJobSnapshot> {
  const response = await fetch(`${ARCHIVE_ROOT}/jobs/${encodeURIComponent(jobId)}/cancel`, {
    method: 'POST',
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
      'X-Squash-Gen2-Intent': 'managed-v1',
    },
    body: '{}',
    cache: 'no-store',
    credentials: 'same-origin',
    redirect: 'error',
    signal,
  })
  if (!response.ok) throw await parseArchiveError(response)
  return checkedJobResponse(await response.json(), jobId)
}

export async function startManagedImportConfirmJob(
  file: Blob,
  options: ImportConfirmOptions,
  signal?: AbortSignal,
): Promise<ArchiveJobSnapshot> {
  const value = await uploadArchivePost(
    `${ARCHIVE_ROOT}/jobs/import/confirm?${buildImportConfirmParams(options)}`,
    file,
    signal,
  )
  return acceptedArchiveJob(value, 'import_confirm')
}
