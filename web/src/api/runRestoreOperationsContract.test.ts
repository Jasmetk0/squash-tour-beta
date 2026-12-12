import {describe, expect, it} from 'vitest'
import {
  assertRunRestoreBinding, assertRunRestorePrepareRequest, assertRunRestorePreparation,
  assertRunRestoreConfirmRequest, assertRunRestoreReturnPreviewRequest, assertRunRestoreReturnRequest,
  assertRunRestoreReturnPreview, assertRunRestoreReceipt, assertRunRestoreError,
  canonicalRunRestoreReview, canonicalRunRestoreNonce, restoreBinding,
  type RunRestorePreparation, type RunRestoreConfirmRequest
} from './runRestoreOperationsContract'
import type {SameRunArchiveComparison} from './runBranchArchiveComparisonContract'
import {
  restoreBindingFixture, restoreComparison, restoreConfirmRequest, restorePreparation,
  restorePrepareRequest, restoreProfilePreparation, restoreReceipt, restoreReturnPreview, restoreReturnPreviewRequest,
  restoreReturnRequest, restoreReview, restoreOperationId, restoreNonce
} from '../test/runRestoreFixtures'

const wrongHash = 'ee'.repeat(32)
const blocker = {code: 'stale_restore_preview', table: 'runs', detail: 'The target changed.'}
type PreparationChange = (value: RunRestorePreparation) => unknown
const changedCore: [string, PreparationChange][] = [
  ['source digest', value => ({...value, preview: {...value.preview, archive_digest: wrongHash}})],
  ['profile', value => ({...value, preview: {...value.preview,
    profile: 'standalone_same_match_existing_run_restore.v1'}})],
  ['backup digest', value => ({...value, preview: {...value.preview, backup_sha256: wrongHash}})],
  ['target state', value => ({...value, preview: {...value.preview, target_fingerprint: wrongHash}})],
  ['candidate state', value => ({...value, preview: {...value.preview, candidate_fingerprint: wrongHash}})],
  ['return state', value => ({...value, preview: {...value.preview, return_fingerprint: wrongHash}})],
  ['reviewed time', value => ({...value, preview: {...value.preview, reviewed_at: '2026-12-12 12:00:00'}})],
  ['Run identity', value => ({...value, preview: {...value.preview, run_id: 'foreign'}})],
  ['external preview pin', value => ({...value, preview: {...value.preview, preview_fingerprint: wrongHash}})]
]

describe('closed existing Run recovery contracts', () => {
  it('extracts a compact, JSON-portable original binding without history or mutable blockers', () => {
    const preparation = assertRunRestorePreparation(restorePreparation(), restorePrepareRequest())
    const compact = restoreBinding(preparation)
    expect(compact).toEqual(restoreBindingFixture())
    expect(assertRunRestoreBinding(JSON.parse(JSON.stringify(compact)))).toEqual(compact)
    expect(Object.keys(compact.review)).toHaveLength(10)
    expect(JSON.stringify(compact)).not.toContain('same_run_comparison')
    expect(JSON.stringify(compact)).not.toContain('can_replace')
  })

  it.each([
    'metadata_existing_run_restore.v1', 'standalone_same_match_existing_run_restore.v1',
    'native_same_sporting_viewer_restore.v1'
  ] as const)('binds the server-selected %s profile in both historical command receipts', profile => {
    const preparation = restoreProfilePreparation(profile)
    expect(assertRunRestorePreparation(preparation, restorePrepareRequest())).toEqual(preparation)
    const binding = restoreBinding(preparation)
    expect(assertRunRestoreBinding(JSON.parse(JSON.stringify(binding)))).toEqual(binding)
    const confirm = {...restoreConfirmRequest(), expected_preview_fingerprint: binding.preview_fingerprint}
    const returned = {...restoreReturnRequest(), expected_preview_fingerprint: binding.preview_fingerprint}
    expect(assertRunRestoreConfirmRequest(confirm, binding)).toEqual(confirm)
    expect(assertRunRestoreReturnRequest(returned, binding)).toEqual(returned)
    expect(assertRunRestoreReceipt(restoreReceipt(confirm, binding), binding, confirm).result.review.profile).toBe(profile)
    expect(assertRunRestoreReceipt(restoreReceipt(returned, binding), binding, returned).result.review.profile).toBe(profile)
    expect(canonicalRunRestoreReview(binding.review)).toContain('"profile":"' + profile + '"')
  })

  it.each([
    {profile: 'standalone_same_match_existing_run_restore.v2'}, {profile: 'full_run_restore.v1'},
    {profile: null}, {profile: ['standalone_same_match_existing_run_restore.v1']}
  ])('rejects unknown or coerced recovery profile %j', ({profile}) => {
    const binding = restoreBindingFixture()
    expect(() => assertRunRestoreBinding({...binding, review: {...binding.review, profile}})).toThrow()
    const preparation = restorePreparation()
    expect(() => assertRunRestorePreparation({...preparation, preview: {...preparation.preview, profile}},
      restorePrepareRequest())).toThrow()
  })

  it.each([
    {prepare_request_id: 'request\n'}, {prepare_request_id: '../request'}, {prepare_request_id: 'Žďár'},
    {source_archive_digest: 'aa'.repeat(32) + '\n'}, {source_archive_size_bytes: '3'},
    {source_archive_size_bytes: 0}, {source_archive_size_bytes: 128 * 1024 * 1024 + 1},
    {target_run_id: ' run'}, {filesystem_path: '/server/private'}
  ])('rejects invalid source/nonce or client paths: %j', change => {
    expect(() => assertRunRestorePrepareRequest({...restorePrepareRequest(), ...change})).toThrow()
  })

  it.each([
    '2026-02-30 12:00:00', '2026-12-11T12:00:00', '2026-12-11 12:00:00Z', '0000-12-11 12:00:00'
  ])('does not coerce the frozen UTC review time: %s', reviewed_at => {
    const binding = restoreBindingFixture()
    expect(() => assertRunRestoreBinding({...binding, review: {...binding.review, reviewed_at}})).toThrow()
  })

  it.each(changedCore)('rejects a re-review with changed %s despite otherwise valid fields', (_label, change) => {
    expect(() => assertRunRestorePreparation(change(restorePreparation()), restoreBindingFixture())).toThrow()
  })

  it('allows changed live blockers and nullable comparison while preserving the original review', () => {
    const value = restorePreparation()
    const blocked = {...value, preview: {...value.preview, can_replace: false,
      blockers: [blocker], same_run_comparison: null}}
    expect(assertRunRestorePreparation(blocked, restoreBindingFixture())).toEqual(blocked)
    expect(() => assertRunRestorePreparation({...blocked,
      preview: {...blocked.preview, can_replace: true}}, restoreBindingFixture())).toThrow()
    expect(() => assertRunRestorePreparation({...value, preview: {...value.preview,
      blockers: [{...blocker, detail: false}]}}, restoreBindingFixture())).toThrow()
  })

  const badComparison: [string, (value: SameRunArchiveComparison) => void][] = [
    ['foreign Run', value => {value.run_id = 'foreign'}],
    ['partial scope', value => {value.archive_scope_complete = false}],
    ['cycle', value => {value.branches[0].revisions[0].target!.parent_revision_id = 'newer'}],
    ['unknown owner', value => {value.branches[0].revisions[1].target!.branch_id = 'foreign'}],
    ['missing saved suffix', value => {value.branches[0].revisions.pop()}],
    ['invented match', value => {value.status = 'match'}],
    ['shared ancestor divergence', value => {
      value.branches[1].revisions[0].archive!.created_at = 'changed'
      value.branches[1].revisions[0].target!.created_at = 'changed'
    }]
  ]
  it.each(badComparison)('rejects malformed comparison %s', (_label, mutate) => {
    const value = restorePreparation()
    const comparison = restoreComparison()
    mutate(comparison)
    expect(() => assertRunRestorePreparation({...value,
      preview: {...value.preview, same_run_comparison: comparison}}, restorePrepareRequest())).toThrow()
  })

  it('rejects incomplete or extended versioned records without silently discarding fields', () => {
    const preparation = restorePreparation()
    expect(() => assertRunRestorePreparation({...preparation, server_path: '/private'}, restorePrepareRequest())).toThrow()
    const binding = restoreBindingFixture()
    expect(() => assertRunRestoreBinding({...binding, review: {...binding.review, new_authority: true}})).toThrow()
    expect(() => assertRunRestoreBinding({...binding, operation_id: 1})).toThrow()
    expect(() => assertRunRestoreBinding({...binding, preview_fingerprint: wrongHash + '\n'})).toThrow()
  })

  const badConsent: [string, Partial<RunRestoreConfirmRequest> | Record<string, unknown>][] = [
    ['missing consent', {explicit_confirmation: false}],
    ['coerced consent', {explicit_confirmation: 'true'}],
    ['foreign command namespace', {command_id: wrongHash + '.' + '01'.repeat(16)}],
    ['newline command', {command_id: restoreConfirmRequest().command_id + '\n'}],
    ['stale preview', {expected_preview_fingerprint: wrongHash}],
    ['new time', {reviewed_at: '2026-12-12 12:00:00'}],
    ['blank operator', {operator_label: '   '}],
    ['oversized audit', {audit_reason: 'a'.repeat(1001)}],
    ['mode override', {mode: 'return_run_backup'}],
    ['client profile permission', {profile: 'standalone_same_match_existing_run_restore.v1'}]
  ]
  it.each(badConsent)('refuses %s before confirmation', (_label, change) => {
    expect(() => assertRunRestoreConfirmRequest({...restoreConfirmRequest(), ...change}, restoreBindingFixture())).toThrow()
  })

  it('preserves exact audit whitespace and the serialized command across reload', () => {
    const request = {...restoreConfirmRequest(), operator_label: '  Alice  ', audit_reason: '\nSpecific reviewed reason\n'}
    const serialized = JSON.stringify(request)
    expect(JSON.stringify(assertRunRestoreConfirmRequest(JSON.parse(serialized), restoreBindingFixture()))).toBe(serialized)
  })

  it('pins return to the original replacement, not a later observed current fingerprint', () => {
    const binding = restoreBindingFixture()
    const request = restoreReturnPreviewRequest()
    expect(assertRunRestoreReturnPreviewRequest(request, binding)).toEqual(request)
    const preview = restoreReturnPreview()
    const stale = {...preview, preview: {...preview.preview, current_target_fingerprint: wrongHash,
      can_return: false, blockers: [{...blocker, code: 'stale_restore_target'}]}}
    expect(assertRunRestoreReturnPreview(stale, binding, request)).toEqual(stale)
    expect(() => assertRunRestoreReturnPreview({...stale,
      preview: {...stale.preview, can_return: true, blockers: []}}, binding, request)).toThrow()
    expect(() => assertRunRestoreReturnRequest({...restoreReturnRequest(),
      expected_current_fingerprint: wrongHash}, binding)).toThrow()
    expect(() => assertRunRestoreReturnRequest({...restoreReturnRequest(),
      reviewed_at: binding.review.reviewed_at}, binding)).toThrow()
    expect(() => assertRunRestoreReturnRequest({...restoreReturnRequest(),
      command_id: request.replacement_command_id}, binding)).toThrow()
  })

  const badResultFields: [string, unknown][] = [
    ['mode', 'return_run_backup'], ['status', 'returned'], ['command_id', restoreReturnRequest().command_id],
    ['run_id', 'foreign'], ['archive_digest', wrongHash], ['preparation_fingerprint', wrongHash],
    ['preview_fingerprint', wrongHash], ['before_fingerprint', wrongHash], ['after_fingerprint', wrongHash],
    ['replacement_command_id', restoreReturnRequest().command_id], ['unreviewed_field', true]
  ]
  it.each(badResultFields)('does not accept an altered receipt %s', (field, changed) => {
    const receipt = restoreReceipt()
    expect(() => assertRunRestoreReceipt({...receipt, result: {...receipt.result, [field]: changed}},
      restoreBindingFixture(), restoreConfirmRequest())).toThrow()
  })

  it('checks outer operation and the entire immutable review for both receipt modes', () => {
    const binding = restoreBindingFixture()
    const request = restoreReturnRequest()
    const returned = restoreReceipt(request)
    expect(assertRunRestoreReceipt(JSON.parse(JSON.stringify(returned)), binding, request)).toEqual(returned)
    expect(() => assertRunRestoreReceipt(returned, binding, restoreConfirmRequest())).toThrow()
    expect(() => assertRunRestoreReceipt({...returned, operation_id: wrongHash}, binding, request)).toThrow()
    expect(() => assertRunRestoreReceipt({...returned, result: {...returned.result,
      review: {...returned.result.review, backup_sha256: wrongHash}}}, binding, request)).toThrow()
  })

  it('keeps publication evidence separate and rejects malformed/foreign operation errors', () => {
    const detail = {code: 'operation_incomplete', message: 'Keep the original evidence.',
      operation_id: restoreOperationId, published: true, blockers: [blocker]}
    expect(assertRunRestoreError({detail}, restoreOperationId)).toEqual(detail)
    expect(() => assertRunRestoreError({detail: {...detail, operation_id: wrongHash}}, restoreOperationId)).toThrow()
    expect(() => assertRunRestoreError({detail: {...detail, published: 'false'}}, restoreOperationId)).toThrow()
    expect(() => assertRunRestoreError({detail: {...detail, blockers: [{code: 'unknown'}]}}, restoreOperationId)).toThrow()
  })

  it('uses the exact Python ASCII canonical representation, including DEL and surrogate pairs', () => {
    expect(canonicalRunRestoreNonce(restoreNonce)).toBe("{\"prepare_request_id\":\"restore-test-01\",\"schema_version\":\"run_restore_operation_request.v1\"}")
    expect(canonicalRunRestoreReview(restoreReview())).toBe("{\"archive_digest\":\"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad\",\"backup_sha256\":\"2222222222222222222222222222222222222222222222222222222222222222\",\"candidate_fingerprint\":\"4444444444444444444444444444444444444444444444444444444444444444\",\"preparation_fingerprint\":\"1111111111111111111111111111111111111111111111111111111111111111\",\"profile\":\"metadata_existing_run_restore.v1\",\"return_fingerprint\":\"5555555555555555555555555555555555555555555555555555555555555555\",\"reviewed_at\":\"2026-12-11 12:00:00\",\"run_id\":\"run\",\"schema_version\":\"run_existing_restore_review.v1\",\"target_fingerprint\":\"3333333333333333333333333333333333333333333333333333333333333333\"}")
    expect(canonicalRunRestoreReview({...restoreReview(), run_id: 'Run Žďár \u007f 🎾'})).toBe("{\"archive_digest\":\"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad\",\"backup_sha256\":\"2222222222222222222222222222222222222222222222222222222222222222\",\"candidate_fingerprint\":\"4444444444444444444444444444444444444444444444444444444444444444\",\"preparation_fingerprint\":\"1111111111111111111111111111111111111111111111111111111111111111\",\"profile\":\"metadata_existing_run_restore.v1\",\"return_fingerprint\":\"5555555555555555555555555555555555555555555555555555555555555555\",\"reviewed_at\":\"2026-12-11 12:00:00\",\"run_id\":\"Run \\u017d\\u010f\\u00e1r \\u007f \\ud83c\\udfbe\",\"schema_version\":\"run_existing_restore_review.v1\",\"target_fingerprint\":\"3333333333333333333333333333333333333333333333333333333333333333\"}")
    const lone = canonicalRunRestoreReview({...restoreReview(), run_id: 'Run \ud800'})
    expect(lone).toContain('"run_id":"Run \\ud800"')
  })
})
