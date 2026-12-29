/** Read-only ATP 1990–2026 source manifest and bounded Run Apply review. */
export const ATP_REFERENCE_SETUP_ID = 'atp_tour_1990_2026_reference_setup'
export const ATP_REFERENCE_CHILD_IDS = [
  'atp_tour_1990_2026_category',
  'atp_tour_1990_2026_series'
] as const

export type ATPReferenceChild = {
  package_id: string
  package_type: 'Category' | 'Series'
  source_version: number
  source_fingerprint: string
  entity_count: number
}
export type ATPReferenceCatalog = {
  package_id: string
  package_type: 'Setup'
  source_version: number
  source_fingerprint: string
  reference_span: { from: number; to: number }
  provisional_years: number[]
  usage: string
  children: ATPReferenceChild[]
}
export type ATPPackageChange = {
  package_id:string
  added:number
  updated:number
  removed:number
  versions:number[]
}
export type ATPReferencePreview = {
  atp_draft_status?: 'clean'|'setup_pending'|'package_changes'|'other_component'|'no_net_change'
  atp_package_diff?: ATPPackageChange[]
  run_id: string
  branch_id: string
  saved_head_revision_id: string
  draft_version: number
  current_state_fingerprint: string | null
  preview_fingerprint: string
  document_identity: {
    package_type: 'Setup'
    package_id: string
    source_version: number
    source_fingerprint: string
  }
  additions: string[]
  unchanged: string[]
  updates: string[]
  not_included: string[]
  unresolved: string[]
  automatically_resolvable: string[]
  invalid: string[]
  conflicts: string[]
}
export type ATPReferenceConfirm = {
  command_id: string
  expected_head_revision_id: string
  expected_draft_version: number
  expected_state_fingerprint: string | null
  expected_preview_fingerprint: string
  conflict_resolutions: Record<string,'keep_run'|'use_source'>
}
type SourceIdentity = Omit<ATPReferenceChild,'entity_count'|'package_type'> & {package_type:string}
export type ATPSetupIdentity = SourceIdentity & {
  package_type:'Setup'
  children:Array<SourceIdentity & {entity_count:number}>
}
const fingerprint = (x:unknown):x is string =>
  typeof x === 'string' && /^[0-9a-f]{64}$/.test(x)
const record = (x:unknown):x is Record<string,unknown> =>
  Boolean(x && typeof x==='object' && !Array.isArray(x))
const strings = (x:unknown):x is string[] =>
  Array.isArray(x) && x.every(y=>typeof y==='string')

export function validATPReviewLists(value:unknown):boolean {
  return record(value)&&['additions','unchanged','updates','not_included','unresolved',
    'automatically_resolvable','invalid','conflicts'].every(key=>strings(value[key]))
}

export function validATPSaveChanges(value:unknown):value is ATPPackageChange[] {
  if(!Array.isArray(value)||!value.length)return false
  const seen=new Set<string>()
  return value.every(row=>{
    if(!record(row)||typeof row.package_id!=='string'||!row.package_id.trim()||seen.has(row.package_id)||
      !Array.isArray(row.versions)||new Set(row.versions).size!==row.versions.length||
      !row.versions.every(v=>Number.isSafeInteger(v)&&v>0))return false
    seen.add(row.package_id)
    const counts=[row.added,row.updated,row.removed]
    return counts.every(n=>typeof n==='number'&&Number.isSafeInteger(n)&&n>=0)&&
      (row.versions.length>0||counts.some(n=>n!==0))
  })
}

/** Match the reviewed Setup and its frozen children, allowing unrelated versions. */
export function appliedATPSource(state:unknown,source:ATPSetupIdentity,run:string,branch:string):boolean {
  if(!record(state)||state.run_id!==run||state.branch_id!==branch||!Array.isArray(state.package_versions))
    return false
  const versions=state.package_versions.filter(record)
  function exact(expected:SourceIdentity){
    const matches=versions.filter(v=>v.package_id===expected.package_id&&v.source_version===expected.source_version)
    if(matches.length!==1)return
    const actual=matches[0]
    if(actual.package_type===expected.package_type&&actual.source_fingerprint===expected.source_fingerprint)
      return actual
  }
  const setup=exact(source)
  const frozen=setup?.frozen_child_versions,selected=setup?.applied_entity_ids
  if(!strings(frozen)||frozen.length!==source.children.length||!strings(selected)||!Array.isArray(state.entities))
    return false
  // Generic Apply can select part of a Setup while recording all its child hashes.
  const expected=new Set<string>()
  for(const [i,child] of source.children.entries()){
    const ids=exact(child)?.applied_entity_ids
    if(frozen[i]!==child.package_id+'@'+child.source_version+':'+child.source_fingerprint ||
       !strings(ids)||ids.length!==child.entity_count||new Set(ids).size!==ids.length)return false
    for(const id of ids){
      if(!id.trim())return false
      expected.add(child.package_id+'/'+id)
    }
  }
  if(selected.length!==expected.size||new Set(selected).size!==expected.size||
     !selected.every(id=>expected.has(id)))return false
  const installed=new Set<string>()
  for(const entity of state.entities){
    if(!record(entity)||typeof entity.source_package_id!=='string'||typeof entity.source_entity_id!=='string')
      return false
    const id=entity.source_package_id+'/'+entity.source_entity_id
    if(installed.has(id))return false
    installed.add(id)
  }
  return selected.every(id=>installed.has(id))
}

export function validATPReferenceReceipt(
  result:unknown,source:ATPSetupIdentity,
  preview:Pick<ATPReferencePreview,'run_id'|'branch_id'|'draft_version'|'current_state_fingerprint'>,
  command:string,
):boolean {
  if(!record(result)||result.command_id!==command||typeof result.already_applied!=='boolean'||
     !fingerprint(result.state_fingerprint)||!Number.isSafeInteger(result.draft_version)||
     !appliedATPSource(result.state,source,preview.run_id,preview.branch_id))return false
  const unchanged=result.state_fingerprint===preview.current_state_fingerprint
  // Replaying the same command after a lost reply can also set already_applied on a +1 receipt.
  return unchanged ? result.already_applied&&result.draft_version===preview.draft_version :
    result.draft_version===preview.draft_version+1
}

export function validATPSaveReceipt(
  result:unknown,run:string,branch:string,head:string,version:number,packageFingerprint:string,
):boolean {
  if(!record(result)||result.run_id!==run||result.branch_id!==branch||
     !record(result.saved_revision)||!record(result.working_draft))return false
  const revision=result.saved_revision.revision_id,draft=result.working_draft
  const summary=result.saved_revision.change_summary
  return typeof revision==='string'&&revision.trim()!==''&&revision!==head&&
    result.saved_revision.parent_revision_id===head&&result.saved_revision.kind==='run_package_state'&&
    record(summary)&&summary.kind==='run_package_state'&&summary.run_package_fingerprint===packageFingerprint&&
    draft.run_id===run&&draft.branch_id===branch&&draft.status==='clean'&&draft.base_saved_revision_id===revision&&
    draft.draft_version===version+1
}

/** Fail closed when response identity or its child sources are inconsistent. */
export function validATPCatalog(input:unknown):input is ATPReferenceCatalog {
  if(!record(input)||input.package_id!==ATP_REFERENCE_SETUP_ID||
     input.package_type!=='Setup'||input.source_version!==1||
     !fingerprint(input.source_fingerprint)||input.usage!=='source_reference_only_no_playable_calendar'||
     !record(input.reference_span)||input.reference_span.from!==1990||
     input.reference_span.to!==2026||!Array.isArray(input.provisional_years)||
     input.provisional_years.length!==1||input.provisional_years[0]!==2026||
     !Array.isArray(input.children)||input.children.length!==2)return false
  return input.children.every((item,i)=>{
    const child=record(item)?item:{}
    return child.package_id===ATP_REFERENCE_CHILD_IDS[i] &&
      child.package_type===(i===0?'Category':'Series') &&
      child.source_version===1 && fingerprint(child.source_fingerprint) &&
      typeof child.entity_count==='number' && Number.isSafeInteger(child.entity_count) &&
      child.entity_count>0
  })
}

/** Only exact, fresh, server-sourced Run/Branch previews can enable confirm. */
export function reviewedATPReference(
  catalog:ATPReferenceCatalog, preview:ATPReferencePreview,
  runId:string, branchId:string
):boolean {
  if(!validATPCatalog(catalog) || !record(preview))return false
  const doc=preview.document_identity
  return record(doc) && preview.run_id===runId && preview.branch_id===branchId &&
    Boolean(preview.saved_head_revision_id) &&
    Number.isSafeInteger(preview.draft_version) && preview.draft_version>=0 &&
    (preview.current_state_fingerprint===null||fingerprint(preview.current_state_fingerprint)) &&
    fingerprint(preview.preview_fingerprint) &&
    doc.package_type==='Setup' && doc.package_id===catalog.package_id &&
    doc.source_version===catalog.source_version &&
    doc.source_fingerprint===catalog.source_fingerprint &&
    validATPReviewLists(preview)
}
