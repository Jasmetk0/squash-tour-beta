import {describe, expect, it} from 'vitest'

import {matchesImportReview, type ArchiveImportPreview, type ArchiveImportReceipt} from './gen2ManagedArchives'

const digest = 'a'.repeat(64)
const fingerprint = 'b'.repeat(64)
const heads: Record<string, [string, string]> = {first: ['r1', 'c'.repeat(64)], fork: ['r2', 'd'.repeat(64)]}
const preview: ArchiveImportPreview = {
  mode:'independent_copy', preview_fingerprint:fingerprint, format:'gen2_l5_full_archive.v1', scope:'full_saved_run',
  run_id:'previous-copy', sporting_run_id:'original', primary_branch_id:'first', display_name:'W52 previous copy',
  target_display_name:'W52 independent copy', archive_digest:digest, archive_size_bytes:1024,
  payload_schema_version:'calendar_tour_authority.v5', expected_branch_heads:heads,
  branches:Object.entries(heads).map(([id, [revision, root]]) => ({
    branch_id:id, display_name:id, status:'active', role:'included', revision_count:id === 'first' ? 2 : 3,
    head_revision_id:revision, head_root:root, parent_branch_id:id === 'first' ? null : 'first',
    from_revision_id:id === 'first' ? null : 'r1',
  })),
  revision_count:5, blob_count:10, omitted_branch_ids:[], omitted_areas:[], compact_source:null,
  conflicts:[], can_import:true, suggested_display_name:null, same_run_diff:null,
}
const provenance = {
  schema_version:'gen2_l5_independent_copy.v1', local_run_id:'second-copy', sporting_run_id:'original',
  source_local_run_id:preview.run_id, source_archive_format:preview.format, source_archive_digest:digest,
  source_primary_branch_id:preview.primary_branch_id, source_branch_heads:heads,
  rng_identity_policy:'preserve_sporting_run_id_no_implicit_reseed',
  history_rewrite_policy:'immutable_historical_hashes_preserved',
}
const receipt: ArchiveImportReceipt = {
  command_id:'import', preview_fingerprint:fingerprint, archive_digest:digest, mode:'independent_copy',
  run_id:'second-copy', sporting_run_id:'original', branch_id:'first', display_name:preview.target_display_name,
  restored_branch_ids:['fork','first'], revision_count:5, safety_backup:null,
  independent_copy_provenance:provenance,
}

describe('Portable copy from a previously copied W52 Run', () => {
  it('distinguishes the local source, immutable sporting identity and new local Run', () => {
    expect(matchesImportReview(receipt, preview, 'import')).toBe(true)
    for (const id of ['previous-copy', 'original']) {
      expect(matchesImportReview({...receipt,run_id:id,independent_copy_provenance:{
        ...provenance,local_run_id:id,
      }},preview,'import')).toBe(false)
    }
  })

  it.each([
    {schema_version:'other'}, {local_run_id:'other'}, {sporting_run_id:'previous-copy'},
    {source_local_run_id:'original'}, {source_primary_branch_id:'fork'}, {source_archive_format:'compact'},
    {source_archive_digest:fingerprint}, {rng_identity_policy:'reseed'}, {history_rewrite_policy:'rewrite'},
    {source_branch_heads:undefined}, {source_branch_heads:{first:heads.first}},
    {source_branch_heads:{...heads, extra:heads.fork}}, {source_branch_heads:{...heads, fork:heads.first}},
    {source_branch_heads:{...heads, fork:['r2',heads.first[1]]}},
  ])('refuses different source evidence %j', difference => {
    const invalid = {...provenance,...difference} as typeof provenance
    expect(matchesImportReview({...receipt, independent_copy_provenance:invalid}, preview, 'import')).toBe(false)
  })
})
