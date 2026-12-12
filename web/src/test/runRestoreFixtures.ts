/** Mock wire evidence for client/component tests, not a production archive or SQLite integration. */
import type {
  RunRestoreBinding, RunRestoreConfirmRequest, RunRestorePreparation, RunRestorePrepareRequest,
  RunRestoreReceipt, RunRestoreReturnPreview, RunRestoreReturnPreviewRequest, RunRestoreReturnRequest,
  RunRestoreProfile, RunRestoreReview
} from '../api/runRestoreOperationsContract'
import {RUN_RESTORE_PRESERVED_AREAS} from '../api/runRestoreOperationsContract'
import type {ArchiveComparisonRevisionSide, SameRunArchiveComparison} from '../api/runBranchArchiveComparisonContract'
import {archiveCopySource, copyArchiveFile, copySourceDigest} from './archiveCopyFixtures'

export const restoreOperationId = '97e2fa34ba1ba36e7145f8e83340adeac2e44f939ca9016be6b1f98422b73891'
export const restorePreviewFingerprint = '56ff471f0f3279c57c585b7787997ffa7a326475a39b1f5f64e48db8406f2657'
export const restoreUnicodeFingerprint = 'a72ccf56a2b0b86f7707c0abeaa125ef89e96b40c2d17a3b4800039542641345'
export const restoreNonce = 'restore-test-01'
export const restoreFile = copyArchiveFile

export function restorePrepareRequest(): RunRestorePrepareRequest {
  return {
    prepare_request_id: restoreNonce, target_run_id: 'run',
    source_archive_digest: copySourceDigest, source_archive_size_bytes: 3
  }
}
export function restoreReview(): RunRestoreReview {
  return {
    schema_version: 'run_existing_restore_review.v1', profile: 'metadata_existing_run_restore.v1',
    run_id: 'run', preparation_fingerprint: '11'.repeat(32), archive_digest: copySourceDigest,
    backup_sha256: '22'.repeat(32), target_fingerprint: '33'.repeat(32),
    candidate_fingerprint: '44'.repeat(32), return_fingerprint: '55'.repeat(32),
    reviewed_at: '2026-12-11 12:00:00'
  }
}
export function restoreBindingFixture(): RunRestoreBinding {
  return {
    operation_id: restoreOperationId, prepare_request_id: restoreNonce,
    preview_fingerprint: restorePreviewFingerprint, review: restoreReview()
  }
}
function initialRevision(): ArchiveComparisonRevisionSide {
  return {
    branch_id: 'main', sequence: 1, parent_revision_id: null,
    payload_schema_version: 'initial_run_saved_revision_v1', content_hash_algorithm: 'sha256',
    content_hash: 'aa'.repeat(32), kind: 'initial_run_creation', created_at: '2026-12-10 12:00:00'
  }
}
function branchSide(name: string) {
  return {
    display_name: name, status: 'active', saved_head_revision_id: 'initial', revision_count: 1,
    forked_from_branch_id: null as string | null, forked_from_saved_revision_id: null as string | null
  }
}
export function restoreComparison(): SameRunArchiveComparison {
  const initial = () => ({
    revision_id: 'initial', status: 'match' as const, reason: 'revision_matches' as const,
    archive: initialRevision(), target: initialRevision()
  })
  const shared = {...branchSide('Timeline 2'), forked_from_branch_id: 'main', forked_from_saved_revision_id: 'initial'}
  return {
    schema_version: 'run_archive_same_run_comparison.v1', run_id: 'run',
    archive_display_name: 'Portable Run', target_display_name: 'Portable Run',
    status: 'different', archive_scope_complete: true,
    branches: [
      {
        branch_id: 'main', status: 'different', reason: 'saved_history_differs',
        archive: branchSide('Timeline 1'),
        target: {...branchSide('Timeline 1'), saved_head_revision_id: 'newer', revision_count: 2},
        revisions: [initial(), {
          revision_id: 'newer', status: 'different', reason: 'target_only', archive: null,
          target: {...initialRevision(), sequence: 2, parent_revision_id: 'initial',
            payload_schema_version: 'run_saved_revision_v1', kind: 'viewer_branch_selection',
            content_hash: 'bb'.repeat(32), created_at: '2026-12-11 11:00:00'}
        }]
      },
      {branch_id: 'alternative', status: 'match', reason: 'available_history_matches',
        archive: {...shared}, target: {...shared}, revisions: [initial()]}
    ]
  }
}
export function restoreSourcePreview() {
  const source = archiveCopySource()
  source.selected_head_revision_id = 'initial'
  source.run_activation_revision_id = 'initial'
  source.viewer_branch_id = 'main'
  source.branches[0].saved_head_revision_id = 'initial'
  source.history = [{...source.history[0], payload_schema_version: 'initial_run_saved_revision_v1'}]
  source.audit_event_count = 0
  source.can_restore = false
  source.conflicts = [{code: 'run_identity_exists', identity: 'run', area: 'runs'}]
  source.same_run_comparison = restoreComparison()
  return source
}
export function restorePreparation(): RunRestorePreparation {
  const review = restoreReview()
  return {
    schema_version: 'admin_run_restore_preparation.v1', operation_id: restoreOperationId,
    prepare_request_id: restoreNonce, preparation_fingerprint: review.preparation_fingerprint,
    preview: {...review, preview_fingerprint: restorePreviewFingerprint, can_replace: true, blockers: [],
      preserved_areas: [...RUN_RESTORE_PRESERVED_AREAS], working_draft: 'reset_to_clean_archive_heads',
      same_run_comparison: restoreComparison()}
  }
}
/** Profile-specific wire evidence; the real matching baseline is exercised by HTTP/SQLite tests. */
export function restoreProfilePreparation(profile: RunRestoreProfile): RunRestorePreparation {
  const preparation = restorePreparation()
  const fingerprints: Record<RunRestoreProfile, string> = {
    'metadata_existing_run_restore.v1': restorePreviewFingerprint,
    'standalone_same_match_existing_run_restore.v1': '6f29776989e981e066df48f747853c8d603f1161f36aebf4be40c6868f9bddea',
    'native_same_sporting_viewer_restore.v1': 'b0112335285985d939c111378a1335219c928d19ffea52bf27ce811e131c28a0'
  }
  const fingerprint = fingerprints[profile]
  return {...preparation, preview: {...preparation.preview, profile, preview_fingerprint: fingerprint}}
}
export function restoreConfirmRequest(): RunRestoreConfirmRequest {
  return {
    preparation_fingerprint: restoreReview().preparation_fingerprint,
    expected_preview_fingerprint: restorePreviewFingerprint, reviewed_at: restoreReview().reviewed_at,
    command_id: restoreOperationId + '.' + '01'.repeat(16), explicit_confirmation: true,
    operator_label: 'Recovery operator', audit_reason: 'Return to the reviewed Saved Run'
  }
}
export function restoreReturnPreviewRequest(): RunRestoreReturnPreviewRequest {
  return {
    preparation_fingerprint: restoreReview().preparation_fingerprint,
    expected_preview_fingerprint: restorePreviewFingerprint,
    replacement_command_id: restoreConfirmRequest().command_id,
    expected_current_fingerprint: restoreReview().candidate_fingerprint
  }
}
export function restoreReturnRequest(): RunRestoreReturnRequest {
  return {
    ...restoreReturnPreviewRequest(), command_id: restoreOperationId + '.' + '02'.repeat(16),
    explicit_confirmation: true, operator_label: 'Recovery operator',
    audit_reason: 'Restore the original Working Draft and history'
  }
}
export function restoreReceipt(
  request: RunRestoreConfirmRequest | RunRestoreReturnRequest = restoreConfirmRequest(),
  binding: RunRestoreBinding = restoreBindingFixture()
): RunRestoreReceipt {
  const replacing = 'reviewed_at' in request
  const review = binding.review
  return {
    schema_version: 'admin_run_restore_result.v1', operation_id: binding.operation_id,
    result: {
      schema_version: 'run_existing_restore_operation_receipt.v1',
      mode: replacing ? 'replace_existing_run' : 'return_run_backup',
      status: replacing ? 'restored' : 'returned', command_id: request.command_id, run_id: review.run_id,
      archive_digest: review.archive_digest, preparation_fingerprint: review.preparation_fingerprint,
      preview_fingerprint: binding.preview_fingerprint,
      before_fingerprint: replacing ? review.target_fingerprint : review.candidate_fingerprint,
      after_fingerprint: replacing ? review.candidate_fingerprint : review.return_fingerprint,
      replacement_command_id: replacing ? request.command_id : request.replacement_command_id, review: {...review}
    }
  }
}
export function restoreReturnPreview(): RunRestoreReturnPreview {
  return {
    schema_version: 'admin_run_restore_return_preview.v1', operation_id: restoreOperationId,
    preview: {
      ...restoreReturnPreviewRequest(), schema_version: 'run_existing_restore_return_preview.v1',
      run_id: 'run', preview_fingerprint: restorePreviewFingerprint,
      current_target_fingerprint: restoreReview().candidate_fingerprint, can_return: true, blockers: [],
      preserved_areas: [...RUN_RESTORE_PRESERVED_AREAS], working_draft: 'restore_original_working_draft'
    }
  }
}
