/** Player-specific transport. The immutable source reference preserves JSON numeric fidelity. */
export type PlayerSourceReference = {
  package_id: string
  source_version: number
  source_fingerprint: string
}

export type PlayerPackageDocument = {
  schema_version: number
  package_type: 'Player' | 'Setup'
  package_id: string
  source_version: number
  provenance: Record<string, unknown>
  explicit_scope: string[]
  entities: Array<{
    source_entity_id: string
    entity_kind: string
    entity_schema_version: number
    scope: string
    payload: Record<string, unknown>
    references: unknown[]
    valid: boolean
  }>
  children: PlayerPackageDocument[]
  parent_source_fingerprint: string | null
}

export type PlayerPackageSource = PlayerSourceReference & { document: PlayerPackageDocument }
export type PlayerDateMapping = {
  birth_year: number
  birth_year_week: number
  as_of: { year: number; year_week: number }
}
export type PlayerApplication = {
  command_id: string
  selected_entities: string[]
  materialize: boolean
  date_mappings: Record<string, PlayerDateMapping>
  conflict_resolutions: Record<string, 'keep_run' | 'use_source'>
}
export type PlayerApplicationRequest = (
  | { source: PlayerSourceReference; document?: never }
  | { document: PlayerPackageDocument; source?: never }
) & { application: PlayerApplication }

export type PlayerApplicationPreview = {
  run_id: string
  branch_id: string
  saved_head_revision_id: string
  draft_version: number
  current_state_fingerprint: string | null
  preview_fingerprint: string
  document: PlayerPackageDocument
  additions: string[]
  unchanged: string[]
  updates: string[]
  not_included: string[]
  unresolved: string[]
  automatically_resolvable: string[]
  invalid: string[]
  conflicts: string[]
  player_review: {
    intent: unknown
    can_apply: boolean
    errors: unknown[]
    runtime: Record<string, unknown>
  }
}
export type PlayerApplicationConfirm = PlayerApplicationRequest & {
  expected_head_revision_id: string
  expected_draft_version: number
  expected_state_fingerprint: string | null
  expected_preview_fingerprint: string
  explicit_confirmation: true
}
export type PlayerApplicationReceipt = {
  state: { run_id: string; branch_id: string; [key: string]: unknown } | null
  state_fingerprint: string | null
  draft_version: number
  already_applied: boolean
  command_id: string
}

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000'
const HASH = /^[0-9a-f]{64}$/

export class PlayerPackageRequestError extends Error {
  constructor(message: string, public readonly status: number, public readonly uncertain: boolean) {
    super(message)
    this.name = 'PlayerPackageRequestError'
  }
}

function detailMessage(body: string): string {
  try {
    const data = JSON.parse(body) as { detail?: unknown; message?: unknown }
    const detail = data.detail ?? data.message
    return typeof detail === 'string' ? detail : detail === undefined ? body : JSON.stringify(detail)
  } catch {
    return body
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(API_BASE + path, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) }
    })
  } catch (error) {
    throw new PlayerPackageRequestError(error instanceof Error ? error.message : 'Connection failed', 0, true)
  }
  let text: string
  try {
    text = await response.text()
  } catch {
    throw new PlayerPackageRequestError('The response could not be read', response.status, true)
  }
  if (!response.ok) {
    throw new PlayerPackageRequestError(detailMessage(text) || 'Request failed', response.status, response.status >= 500)
  }
  try {
    return JSON.parse(text) as T
  } catch {
    throw new PlayerPackageRequestError('The response was not valid JSON', response.status, true)
  }
}

export async function getPlayerPackageApplySource(
  packageId: string, sourceVersion: number
): Promise<PlayerPackageSource> {
  const result = await request<PlayerPackageSource>(
    '/admin/player-packages/' + encodeURIComponent(packageId) + '/versions/' + sourceVersion
  )
  if (!result || result.package_id !== packageId || result.source_version !== sourceVersion
    || !HASH.test(result.source_fingerprint) || !result.document
    || result.document.package_id !== packageId || result.document.source_version !== sourceVersion
    || !['Player', 'Setup'].includes(result.document.package_type)
    || !Array.isArray(result.document.entities) || !Array.isArray(result.document.children)) {
    throw new PlayerPackageRequestError('The source does not match the selected immutable version', 200, false)
  }
  return result
}

function root(runId: string, branchId: string): string {
  return '/admin/runs/' + encodeURIComponent(runId) + '/branches/' + encodeURIComponent(branchId) + '/player-packages'
}

export async function previewPlayerPackageApplication(
  runId: string, branchId: string, body: PlayerApplicationRequest
): Promise<PlayerApplicationPreview> {
  const result = await request<PlayerApplicationPreview>(root(runId, branchId) + '/preview', {
    method: 'POST', body: JSON.stringify(body)
  })
  const identity = body.source ?? body.document
  if (!result || !identity || result.run_id !== runId || result.branch_id !== branchId
    || !result.saved_head_revision_id || !Number.isSafeInteger(result.draft_version) || result.draft_version < 0
    || !HASH.test(result.preview_fingerprint)
    || (result.current_state_fingerprint !== null && !HASH.test(result.current_state_fingerprint))
    || result.document?.package_id !== identity.package_id
    || result.document?.source_version !== identity.source_version
    || typeof result.player_review?.can_apply !== 'boolean'
    || !Array.isArray(result.player_review.errors)
    || !['additions', 'unchanged', 'updates', 'not_included', 'unresolved', 'invalid', 'conflicts'].every(
      key => Array.isArray(result[key as keyof PlayerApplicationPreview])
    )) {
    throw new PlayerPackageRequestError('The preview does not match this source and Run/Branch', 200, false)
  }
  return result
}

export async function confirmPlayerPackageApplication(
  runId: string, branchId: string, body: PlayerApplicationConfirm
): Promise<PlayerApplicationReceipt> {
  const result = await request<PlayerApplicationReceipt>(root(runId, branchId) + '/confirm', {
    method: 'POST', body: JSON.stringify(body)
  })
  if (!result || result.command_id !== body.application.command_id
    || !Number.isSafeInteger(result.draft_version) || result.draft_version < 0
    || typeof result.already_applied !== 'boolean'
    || (result.state !== null && (result.state?.run_id !== runId || result.state?.branch_id !== branchId))
    || (result.state_fingerprint !== null && !HASH.test(result.state_fingerprint))) {
    // A successful HTTP status with a bad receipt does not prove a mutation failed.
    throw new PlayerPackageRequestError('The confirmation receipt could not be verified', 200, true)
  }
  return result
}
