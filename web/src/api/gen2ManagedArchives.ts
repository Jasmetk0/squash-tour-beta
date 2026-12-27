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

export async function previewManagedArchiveExport(
  payload: ArchiveExportSelection,
  signal?: AbortSignal,
): Promise<ArchiveExportPreview> {
  const value = await managedRequest(ARCHIVE_ROOT + '/export/preview', payload, signal)
  if (!record(value) || typeof value.archive_digest !== 'string') throw new Error('Invalid export preview response')
  return value as unknown as ArchiveExportPreview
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

function acceptedArchiveJob(value: unknown, kind: ArchiveJobSnapshot['kind']): ArchiveJobSnapshot {
  if (!record(value) || value.kind !== kind || typeof value.job_id !== 'string' || !value.job_id.trim()) {
    throw new Error('Invalid archive job acknowledgement')
  }
  return value as unknown as ArchiveJobSnapshot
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
  return value as unknown as ArchiveJobSnapshot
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
    if (current.job_id !== initial.job_id || current.kind !== initial.kind) {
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
  return response.json() as Promise<ArchiveJobSnapshot>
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
