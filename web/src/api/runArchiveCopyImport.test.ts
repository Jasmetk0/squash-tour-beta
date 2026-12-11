import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest'
import {ArchiveRestoreRejected,assertSavedBranchImportPreview} from './runBranchArchiveImportPreview'
import {assertArchiveCopyPreview,assertArchiveCopyReceipt,type ArchiveCopyPreview} from './runArchiveCopyContract'
import {confirmArchiveCopy,previewArchiveCopy} from './runArchiveCopyImport'
import {
  archiveCopySource,archiveCopyReview,archiveCopyReceipt,copyArchiveFile,
  copyAudit,copyRequest,copySourceDigest
} from '../test/archiveCopyFixtures'

const fetchMock = vi.fn()
const response = (value: unknown, status = 200) =>
  new Response(JSON.stringify(value),{status,headers:{'Content-Type':'application/json'}})

const badReviews: [string,(review: ArchiveCopyPreview) => unknown][] = [
  ['source digest',r => ({...r,source:{...r.source,archive_digest:'00'.repeat(32)}})],
  ['source identity',r => ({...r,source:{...r.source,run_id:'foreign'}})],
  ['command identity',r => ({...r,command_id:'another-command'})],
  ['truncated creation timestamp',r => ({...r,created_at:'2026'})],
  ['source scope',r => ({...r,plan:{...r.plan,source_scope:'custom_saved_branches'}})],
  ['foreign branch',r => ({...r,plan:{...r.plan,identities:r.plan.identities.map(entry =>
    entry.source_id === 'alternative' ? {...entry,source_id:'foreign'} : entry)}})],
  ['duplicate mapping',r => ({...r,plan:{...r.plan,identities:[...r.plan.identities,r.plan.identities[0]]}})],
  ['reused source identity',r => ({...r,plan:{...r.plan,identities:r.plan.identities.map(entry =>
    entry.source_id === 'head' ? {...entry,target_id:'head'} : entry)}})],
  ['incomplete history',r => ({...r,plan:{...r.plan,identities:r.plan.identities.filter(entry => entry.source_id !== 'initial')}})],
  ['changed Viewer',r => ({...r,candidate:{...r.candidate,viewer_branch_id:'copy-main'}})],
  ['changed HEAD',r => ({...r,candidate:{...r.candidate,saved_head_revision_id:'copy-boundary'}})],
  ['reused copy boundary',r => ({...r,candidate:{...r.candidate,boundary_revision_id:'copy-head'}})],
  ['unsafe revision count',r => ({...r,candidate:{...r.candidate,revision_count:Number.MAX_SAFE_INTEGER+1}})],
  ['mismatched name',r => ({...r,candidate:{...r.candidate,display_name:'Unreviewed copy'}})],
  ['missing origin digest',r => ({...r,candidate:{...r.candidate,origin_manifest_digest:null}})],
  ['conflicting eligibility',r => ({...r,target_conflicts:[{code:'run_name_exists',identity:r.target_display_name}]})]
]

describe('reviewed metadata copy API boundary',()=>{
  beforeEach(()=>{
    fetchMock.mockReset()
    vi.stubGlobal('fetch',fetchMock)
    vi.stubGlobal('crypto',{subtle:{digest:vi.fn(async () =>
      Uint8Array.from(copySourceDigest.match(/../g)!.map(part => Number.parseInt(part,16))).buffer)}})
  })
  afterEach(()=>vi.unstubAllGlobals())

  it.each(['run_identity_exists','run_name_exists'])('allows copy independently of cold %s conflicts',code=>{
    const source = archiveCopySource()
    source.can_restore = false
    source.conflicts = [{code,identity:code === 'run_name_exists' ? source.display_name : source.run_id,area:'runs'}]
    expect(assertSavedBranchImportPreview(source,3,copySourceDigest)).toEqual(source)
    expect(assertArchiveCopyPreview(archiveCopyReview(),source,copyRequest).can_copy).toBe(true)
  })

  it('accepts only known server copy adapters, with missing adapter limited to legacy metadata',()=>{
    for (const copy_adapter of [undefined,'metadata_only_archive_copy.v1','standalone_match_archive_copy.v1','standalone_match_archive_copy.v2']) {
      const review = {...archiveCopyReview(),copy_adapter}
      expect(assertArchiveCopyPreview(review,archiveCopySource(),copyRequest)).toEqual(review)
    }
    for (const copy_adapter of [null,'arbitrary_sporting.v1','standalone_match_archive_copy.v3',['standalone_match_archive_copy.v2']]) {
      expect(()=>assertArchiveCopyPreview(
        {...archiveCopyReview(),copy_adapter},archiveCopySource(),copyRequest
      )).toThrow(/copy review/)
    }
  })

  it.each(badReviews)('rejects a copy review with %s',(_label,alter)=>{
    expect(()=>assertArchiveCopyPreview(alter(archiveCopyReview()),archiveCopySource(),copyRequest))
      .toThrow(/copy review/)
  })

  it('binds an edited name and fixed creation time, including a Viewer-selected boundary HEAD',()=>{
    const source = archiveCopySource()
    const reviewed = archiveCopyReview('My copy')
    const request = {...copyRequest,targetDisplayName:'My copy',createdAt:reviewed.created_at}
    expect(assertArchiveCopyPreview(reviewed,source,request)).toEqual(reviewed)
    expect(()=>assertArchiveCopyPreview(reviewed,source,{...request,targetDisplayName:'Other'})).toThrow()
    expect(()=>assertArchiveCopyPreview(reviewed,source,{...request,createdAt:'2026-12-11T13:00:00Z'})).toThrow()
    source.selected_branch_id = source.viewer_branch_id
    source.selected_head_revision_id = 'initial'
    source.branches[0].role = 'included'
    source.branches[1].role = 'selected'
    expect(assertSavedBranchImportPreview(source,3,copySourceDigest)).toEqual(source)
    reviewed.candidate.selected_branch_id = reviewed.candidate.viewer_branch_id
    reviewed.candidate.saved_head_revision_id = reviewed.candidate.boundary_revision_id
    expect(assertArchiveCopyPreview(reviewed,source,request)).toEqual(reviewed)
  })

  it('uploads the exact file for explicit copy preview and reuses the requested command time and name',async()=>{
    const file = copyArchiveFile()
    const reviewed = archiveCopyReview('Reviewed & separate')
    const request = {...copyRequest,targetDisplayName:reviewed.target_display_name,createdAt:reviewed.created_at}
    fetchMock.mockResolvedValueOnce(response(reviewed))
    expect(await previewArchiveCopy(file,archiveCopySource(),request)).toEqual(reviewed)
    expect(fetchMock).toHaveBeenCalledOnce()
    const [url,init] = fetchMock.mock.calls[0] as [string,RequestInit]
    const parsed = new URL(url)
    expect(parsed.pathname).toBe('/admin/run-archives/import/copy/preview')
    expect(Object.fromEntries(parsed.searchParams)).toEqual({
      command_id:request.commandId,target_display_name:request.targetDisplayName,created_at:request.createdAt
    })
    expect(init).toMatchObject({method:'POST',body:file,headers:{'Content-Type':'application/octet-stream'}})
  })

  it('omits a name and timestamp only for the initial proposal and surfaces unsupported source errors',async()=>{
    fetchMock.mockResolvedValueOnce(response({detail:{
      code:'unsupported_copy_content',message:'Sporting components are not supported for copy'
    }},409))
    await expect(previewArchiveCopy(copyArchiveFile(),archiveCopySource(),copyRequest))
      .rejects.toMatchObject({code:'unsupported_copy_content',status:409})
    const endpoint = new URL(fetchMock.mock.calls[0][0] as string)
    expect(Object.fromEntries(endpoint.searchParams)).toEqual({command_id:copyRequest.commandId})
    expect(fetchMock).toHaveBeenCalledOnce()
  })

  it('rejects changed source bytes and cancellation before sending a copy request',async()=>{
    const source = {...archiveCopySource(),archive_digest:'00'.repeat(32)}
    await expect(previewArchiveCopy(copyArchiveFile(),source,copyRequest)).rejects.toThrow(/file changed/)
    const controller = new AbortController()
    controller.abort()
    await expect(previewArchiveCopy(copyArchiveFile(),archiveCopySource(),copyRequest,controller.signal))
      .rejects.toMatchObject({name:'AbortError'})
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('sends one immutable confirmed request and verifies exact retry after a lost response',async()=>{
    const file = copyArchiveFile()
    const reviewed = archiveCopyReview()
    fetchMock.mockRejectedValueOnce(new Error('Connection lost'))
    fetchMock.mockResolvedValueOnce(response(archiveCopyReceipt(reviewed),201))
    await expect(confirmArchiveCopy(file,reviewed,copyAudit)).rejects.toThrow(/Connection lost/)
    expect(await confirmArchiveCopy(file,reviewed,copyAudit)).toEqual(archiveCopyReceipt(reviewed))
    const [first,second] = fetchMock.mock.calls as [string,RequestInit][]
    expect(second[0]).toBe(first[0])
    expect(first[1].body).toBe(file)
    expect(second[1].body).toBe(file)
    const endpoint = new URL(first[0])
    expect(endpoint.pathname).toBe('/admin/run-archives/import/copy/confirm')
    expect(Object.fromEntries(endpoint.searchParams)).toEqual({
      command_id:reviewed.command_id,target_display_name:reviewed.target_display_name,
      created_at:reviewed.created_at,expected_source_archive_digest:reviewed.source.archive_digest,
      expected_candidate_archive_digest:reviewed.candidate.archive_digest,
      expected_plan_fingerprint:reviewed.plan.plan_fingerprint,
      expected_preview_fingerprint:reviewed.preview_fingerprint,
      explicit_confirmation:'true',operator_label:copyAudit.operatorLabel,audit_reason:copyAudit.auditReason
    })
  })

  it('does not confirm a blocked review or missing audit, and never accepts a foreign receipt',async()=>{
    const reviewed = archiveCopyReview()
    await expect(confirmArchiveCopy(copyArchiveFile(),{...reviewed,can_copy:false},copyAudit)).rejects.toThrow(/eligible/)
    await expect(confirmArchiveCopy(copyArchiveFile(),reviewed,{...copyAudit,auditReason:''})).rejects.toThrow(/audit/)
    expect(fetchMock).not.toHaveBeenCalled()
    const receipt = archiveCopyReceipt(reviewed)
    for (const invalid of [
      {...receipt,created_at:'2026-12-12T12:00:00Z'}, {...receipt,source_archive_digest:'00'.repeat(32)},
      {...receipt,origin_manifest_digest:'00'.repeat(32)}, {...receipt,run_id:'run'},
      {...receipt,copied_revision_ids:['copy-initial','copy-head']},
      {...receipt,copied_branch_ids:['copy-main','copy-main']}
    ]) expect(()=>assertArchiveCopyReceipt(invalid,reviewed)).toThrow(/receipt/)
    fetchMock.mockResolvedValueOnce(response({...receipt,preview_fingerprint:'00'.repeat(32)},201))
    await expect(confirmArchiveCopy(copyArchiveFile(),reviewed,copyAudit)).rejects.toThrow(/Retry the same copy/)
  })

  it('preserves a definitive server conflict code without automatically submitting again',async()=>{
    fetchMock.mockResolvedValueOnce(response({detail:{code:'stale_copy_preview',message:'Target changed'}},409))
    await expect(confirmArchiveCopy(copyArchiveFile(),archiveCopyReview(),copyAudit))
      .rejects.toBeInstanceOf(ArchiveRestoreRejected)
    expect(fetchMock).toHaveBeenCalledOnce()
  })
})
