/** Two explicit uploads: read-only metadata-copy review, then one idempotent confirmed command. */
import {
  MAX_IMPORT_ARCHIVE_BYTES, boundedText, savedArchiveFileDigest, uploadArchive,
  type SavedBranchImportPreview
} from './runBranchArchiveImportPreview'
import {
  assertArchiveCopyPreview, assertArchiveCopyReceipt,
  type ArchiveCopyPreview, type ArchiveCopyReceipt, type ArchiveCopyRequest
} from './runArchiveCopyContract'

export type ArchiveCopyAudit = {operatorLabel: string; auditReason: string}

async function verifyFile(file: File, source: {archive_digest: string; archive_size_bytes: number}, signal?: AbortSignal): Promise<void> {
  const digest = await savedArchiveFileDigest(file,signal)
  if (file.size !== source.archive_size_bytes || digest !== source.archive_digest) {
    throw new Error('The selected file changed. Review the archive again before copying.')
  }
}

export async function previewArchiveCopy(
  file: File, source: SavedBranchImportPreview, request: ArchiveCopyRequest, signal?: AbortSignal
): Promise<ArchiveCopyPreview> {
  await verifyFile(file,source,signal)
  const query = new URLSearchParams({command_id: request.commandId})
  if (request.targetDisplayName !== undefined) query.set('target_display_name',request.targetDisplayName)
  if (request.createdAt !== undefined) query.set('created_at',request.createdAt)
  const response = await uploadArchive('/copy/preview?' + query,file,signal)
  const value: unknown = JSON.parse(await boundedText(response,MAX_IMPORT_ARCHIVE_BYTES))
  if (response.status !== 200) throw new Error('The copy endpoint did not return a preview.')
  return assertArchiveCopyPreview(value,source,request)
}

/** The review, original bytes and audit fields must stay unchanged even when a response is lost. */
export async function confirmArchiveCopy(
  file: File, review: ArchiveCopyPreview, audit: ArchiveCopyAudit, signal?: AbortSignal
): Promise<ArchiveCopyReceipt> {
  if (!review.can_copy || review.target_conflicts.length ||
      !audit.operatorLabel.trim() || audit.operatorLabel.length > 160 ||
      !audit.auditReason.trim() || audit.auditReason.length > 1000) {
    throw new Error('Copy requires an eligible review and explicit audit details.')
  }
  await verifyFile(file,review.source,signal)
  const query = new URLSearchParams({
    command_id: review.command_id, target_display_name: review.target_display_name,
    created_at: review.created_at,
    expected_source_archive_digest: review.source.archive_digest,
    expected_candidate_archive_digest: review.candidate.archive_digest,
    expected_plan_fingerprint: review.plan.plan_fingerprint,
    expected_preview_fingerprint: review.preview_fingerprint,
    explicit_confirmation: 'true', operator_label: audit.operatorLabel, audit_reason: audit.auditReason
  })
  const response = await uploadArchive('/copy/confirm?' + query,file,signal)
  const value: unknown = JSON.parse(await boundedText(response,MAX_IMPORT_ARCHIVE_BYTES))
  if (response.status !== 201) throw new Error('The copy outcome could not be verified. Retry the same copy.')
  return assertArchiveCopyReceipt(value,review)
}
