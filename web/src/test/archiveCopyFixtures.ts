/** File-bound mock DTOs for the client and Admin component boundary tests. */
import type {SavedBranchImportPreview} from '../api/runBranchArchiveImportPreview'
import type {ArchiveCopyPreview, ArchiveCopyReceipt, ArchiveCopyRequest} from '../api/runArchiveCopyContract'

export const copySourceDigest = 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad'
export const copyCommandId = 'c8735f58-4e16-46c7-b81c-b9e67cd8fd70'
export const copyRequest: ArchiveCopyRequest = {commandId: copyCommandId}
export const copyAudit = {operatorLabel: 'Archive operator', auditReason: 'Independent reviewed copy'}

export function archiveCopySource(): SavedBranchImportPreview {
  return {
    schema_version: 'run_branch_archive_preview.v1', archive_digest: copySourceDigest, archive_size_bytes: 3,
    format: 'run_full_archive.v1', minimum_engine: 'test', scope: 'full_saved_run',
    run_id: 'run', display_name: 'Portable Run', selected_branch_id: 'main',
    selected_head_revision_id: 'head', viewer_branch_id: 'alternative', run_activation_revision_id: 'head',
    branches: [
      {branch_id: 'main', display_name: 'Timeline 1', role: 'selected',
        forked_from_branch_id: null, forked_from_saved_revision_id: null, saved_head_revision_id: 'head'},
      {branch_id: 'alternative', display_name: 'Timeline 2', role: 'included',
        forked_from_branch_id: 'main', forked_from_saved_revision_id: 'initial', saved_head_revision_id: 'initial'}
    ],
    history: [
      {revision_id: 'initial', original_owner_branch_id: 'main', sequence: 1, parent_revision_id: null,
        content_hash_algorithm: 'sha256', content_hash: 'aa'.repeat(32), payload_schema_version: 'run_saved_revision_v1'},
      {revision_id: 'head', original_owner_branch_id: 'main', sequence: 2, parent_revision_id: 'initial',
        content_hash_algorithm: 'sha256', content_hash: 'bb'.repeat(32), payload_schema_version: 'run_saved_revision_v1'}
    ],
    included_components: [], selected_head_components: [], unresolved_package_references: [],
    continuation: 'read only', audit_event_count: 1, checkpoint_count: 0,
    omitted_branch_ids: [], omitted_areas: ['working_drafts'],
    can_restore: true, conflicts: [], preview_fingerprint: 'cc'.repeat(32)
  }
}

export function archiveCopyReview(targetName = 'Portable Run (copy)'): ArchiveCopyPreview {
  return {
    schema_version: 'run_archive_metadata_copy_preview.v1', command_id: copyCommandId,
    created_at: '2026-12-11T12:00:00+00:00', target_display_name: targetName,
    source: {archive_digest: copySourceDigest, archive_size_bytes: 3, run_id: 'run', display_name: 'Portable Run'},
    plan: {
      schema_version: 'run_archive_copy_identity_plan.v1', stage: 'identity_planning_only',
      archive_digest: copySourceDigest, archive_size_bytes: 3, source_run_id: 'run',
      source_format: 'run_full_archive.v1', source_scope: 'full_saved_run', command_id: copyCommandId,
      target_run_id: 'copy-run', target_display_name: targetName, plan_fingerprint: '78'.repeat(32),
      identities: [
        {kind: 'run', source_id: 'run', target_id: 'copy-run'},
        {kind: 'branch', source_id: 'main', target_id: 'copy-main'},
        {kind: 'branch', source_id: 'alternative', target_id: 'copy-alternative'},
        {kind: 'revision', source_id: 'initial', target_id: 'copy-initial'},
        {kind: 'revision', source_id: 'head', target_id: 'copy-head'},
        {kind: 'audit', source_id: 'audit', target_id: 'copy-audit'},
        {kind: 'draft', source_id: 'draft', target_id: 'copy-draft'}
      ]
    },
    candidate: {
      archive_digest: '12'.repeat(32), archive_size_bytes: 4096,
      source_canonical_digest: '34'.repeat(32), origin_manifest_digest: '56'.repeat(32),
      run_id: 'copy-run', display_name: targetName, viewer_branch_id: 'copy-alternative',
      selected_branch_id: 'copy-main', saved_head_revision_id: 'copy-head',
      boundary_revision_id: 'copy-boundary', boundary_audit_id: 'copy-boundary-audit',
      branch_count: 2, revision_count: 3
    },
    target_conflicts: [], can_copy: true, preview_fingerprint: '90'.repeat(32)
  }
}

export function archiveCopyReceipt(review = archiveCopyReview()): ArchiveCopyReceipt {
  const c = review.candidate
  return {
    schema_version: 'run_archive_metadata_copy_receipt.v1', command_id: review.command_id,
    created_at: review.created_at, source_archive_digest: review.source.archive_digest,
    source_run_id: review.source.run_id, plan_fingerprint: review.plan.plan_fingerprint,
    preview_fingerprint: review.preview_fingerprint, archive_digest: c.archive_digest,
    source_canonical_digest: c.source_canonical_digest, origin_manifest_digest: c.origin_manifest_digest,
    run_id: c.run_id, display_name: c.display_name, selected_branch_id: c.selected_branch_id,
    saved_head_revision_id: c.saved_head_revision_id, viewer_branch_id: c.viewer_branch_id,
    boundary_revision_id: c.boundary_revision_id, boundary_audit_id: c.boundary_audit_id,
    copied_branch_ids: ['copy-main','copy-alternative'],
    copied_revision_ids: ['copy-initial','copy-head','copy-boundary']
  }
}

export function copyArchiveFile(name = 'world.sqbranch'): File {
  const file = new File(['abc'],name)
  Object.defineProperty(file,'arrayBuffer',{value: async () => new Uint8Array([97,98,99]).buffer})
  return file
}
