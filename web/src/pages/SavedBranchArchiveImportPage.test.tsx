import {act,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {MemoryRouter} from 'react-router-dom'
import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest'
import {SavedBranchArchiveImportPage} from './SavedBranchArchiveImportPage'
import type {SameRunArchiveComparison} from '../api/runBranchArchiveComparison'
import {previewArchiveCopy} from '../api/runArchiveCopyImport'
import type {ArchiveCopyPreview} from '../api/runArchiveCopyContract'
import {RESTORE_PENDING_KEY, parseRestorePending} from './SavedRunArchiveRestorePending'
import {stubRestoreStorageLocks} from '../test/runRestoreStorageLocks'
import type {
  RunRestoreBinding, RunRestoreConfirmRequest, RunRestorePreparation, RunRestoreReturnRequest
} from '../api/runRestoreOperationsContract'
import {
  restoreBindingFixture, restoreConfirmRequest, restoreFile, restoreNonce,
  restorePreparation, restorePrepareRequest, restoreReceipt, restoreReturnPreview,
  restoreSourcePreview
} from '../test/runRestoreFixtures'

const mocks=vi.hoisted(()=>({
  language:'en' as 'en' | 'cs',
  previewSavedBranchImport:vi.fn(),confirmSavedBranchImport:vi.fn(),
  ArchiveRestoreRejected:class extends Error {
    constructor(message:string,readonly status:number,readonly code:string) { super(message) }
  }
}))
vi.mock('../api/runBranchArchiveImportPreview',async importOriginal=>({
  ...await importOriginal<typeof import('../api/runBranchArchiveImportPreview')>(),
  ...mocks,MAX_IMPORT_ARCHIVE_BYTES:128*1024*1024
}))
const restoreMocks=vi.hoisted(()=>({
  prepareRunRestore:vi.fn(),reviewRunRestore:vi.fn(),confirmRunRestore:vi.fn(),
  previewRunRestoreReturn:vi.fn(),returnRunRestoreBackup:vi.fn(),newRunRestoreCommandId:vi.fn()
}))
vi.mock('../api/runRestoreOperations',async importOriginal=>({
  ...await importOriginal<typeof import('../api/runRestoreOperations')>(),...restoreMocks
}))
vi.mock('../api/runArchiveCopyImport',()=>({previewArchiveCopy:vi.fn(),confirmArchiveCopy:vi.fn()}))
vi.mock('../i18n/LanguageContext',()=>({useLanguage:()=>({language:mocks.language})}))
const answer={
  run_id:'run',display_name:'Portable Run',selected_branch_id:'main',
  viewer_branch_id:'main',selected_head_revision_id:'revision',
  archive_digest:'ab'.repeat(32),archive_size_bytes:3,
  branches:[{branch_id:'main'}],history:[{revision_id:'revision'}],
  audit_event_count:2,checkpoint_count:1,
  unresolved_package_references:[],omitted_areas:['working_drafts'],
  conflicts:[],can_restore:true
}
const savedComparison = (): SameRunArchiveComparison => {
  const branch = {display_name:'Timeline 1',status:'active',saved_head_revision_id:'revision',
    revision_count:1,forked_from_branch_id:null,forked_from_saved_revision_id:null}
  const revision = {branch_id:'main',sequence:1,parent_revision_id:null,
    payload_schema_version:'run_saved_revision_v1',content_hash_algorithm:'sha256',
    content_hash:'cd'.repeat(32),kind:'run_created',created_at:'2026-12-11T00:00:00Z'}
  return {
    schema_version:'run_archive_same_run_comparison.v1',run_id:'run',
    archive_display_name:'Portable Run',target_display_name:'Local Run',
    status:'different',archive_scope_complete:false,
    branches:[
      {branch_id:'main',status:'different',reason:'saved_history_differs',
        archive:branch,target:{...branch,saved_head_revision_id:'target-later',revision_count:2},
        revisions:[
          {revision_id:'revision',status:'match',reason:'revision_matches',
            archive:revision,target:revision},
          {revision_id:'target-later',status:'different',reason:'target_only',
            archive:null,target:{...revision,sequence:2,parent_revision_id:'revision'}}
        ]},
      {branch_id:'unchanged',status:'match',reason:'available_history_matches',
        archive:{...branch,saved_head_revision_id:'shared-root'},
        target:{...branch,saved_head_revision_id:'shared-root'},
        revisions:[{revision_id:'shared-root',status:'match',reason:'revision_matches',
          archive:{...revision,branch_id:'unchanged'},target:{...revision,branch_id:'unchanged'}}]},
      {branch_id:'omitted',status:'unknown',reason:'archive_scope_omits_branch',archive:null,
        target:{...branch,saved_head_revision_id:'omitted-root'},
        revisions:[{revision_id:'omitted-root',status:'unknown',reason:'archive_scope_omits_revision',
          archive:null,target:{...revision,branch_id:'omitted'}}]}
    ]
  }
}
const mount=()=>render(<MemoryRouter><SavedBranchArchiveImportPage/></MemoryRouter>)
const select=(name='world.sqbranch')=>{
  const file=new File(['abc'],name)
  fireEvent.change(screen.getByLabelText(mocks.language === 'cs' ? 'Vybrat archiv do 128 MiB' : 'Select an archive up to 128 MiB'),{
    target:{files:[file]}
  })
  return file
}
describe('Admin archive preview and restore',()=>{
  beforeEach(()=>{
    vi.resetAllMocks()
    localStorage.clear()
    stubRestoreStorageLocks()
    vi.spyOn(crypto,'randomUUID').mockReturnValue(restoreNonce as ReturnType<Crypto['randomUUID']>)
    restoreMocks.newRunRestoreCommandId.mockReturnValue(restoreConfirmRequest().command_id)
    restoreMocks.prepareRunRestore.mockResolvedValue(restorePreparation())
    restoreMocks.reviewRunRestore.mockResolvedValue(restorePreparation())
    restoreMocks.confirmRunRestore.mockImplementation(async (binding:RunRestoreBinding,request:RunRestoreConfirmRequest)=>
      restoreReceipt(request,binding))
    restoreMocks.previewRunRestoreReturn.mockResolvedValue(restoreReturnPreview())
    restoreMocks.returnRunRestoreBackup.mockImplementation(async (binding:RunRestoreBinding,request:RunRestoreReturnRequest)=>
      restoreReceipt(request,binding))
    mocks.language = 'en'
    mocks.previewSavedBranchImport.mockResolvedValue(answer)
    mocks.confirmSavedBranchImport.mockResolvedValue(undefined)
  })
  afterEach(()=>{
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })
  it('never contacts the backend before explicit preview or restores before consent',async()=>{
    mount()
    expect(screen.getByRole('button',{name:'Validate archive and conflicts'})).toBeDisabled()
    expect(mocks.previewSavedBranchImport).not.toHaveBeenCalled()
    select()
    expect(mocks.previewSavedBranchImport).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button',{name:'Validate archive and conflicts'}))
    expect(await screen.findByText(/currently has no target identity conflicts/)).toBeInTheDocument()
    expect(screen.getByText(/Original Run/)).toBeInTheDocument()
    expect(screen.getByText(/Portable Run/)).toBeInTheDocument()
    expect(screen.getByRole('button',{name:'Restore Run'})).toBeDisabled()
    expect(mocks.confirmSavedBranchImport).not.toHaveBeenCalled()
    expect(mocks.previewSavedBranchImport).toHaveBeenCalledTimes(1)
  })
  it('shows the actual blocking target conflicts without enabling restore',async()=>{
    mocks.previewSavedBranchImport.mockResolvedValueOnce({
      ...answer,can_restore:false,conflicts:[
        {code:'run_name_exists',identity:'Portable Run',area:'run_containers'}
      ]
    })
    mount()
    select()
    fireEvent.click(screen.getByRole('button',{name:'Validate archive and conflicts'}))
    expect(await screen.findByRole('alert')).toHaveTextContent('Restore is blocked')
    expect(screen.getByText(/run_name_exists/)).toBeInTheDocument()
    expect(screen.queryByRole('button',{name:/confirm|restore/i})).not.toBeInTheDocument()
  })
  it.each(['en','cs'] as const)('shows Saved differences and unknown scope in %s without importing',async language=>{
    mocks.language = language
    const l = language === 'cs' ? {
      review:'Ověřit archiv a konflikty',title:'Porovnání uložených větví stejného Runu',
      table:'Porovnání větví',revisions:'Porovnání revizí',match:'Shoda',different:'Rozdíl',unknown:'Nelze určit',
      archive:'V archivu',target:'V cílovém Runu',scope:'Shoda nehodnotí neuložené změny'
    } : {
      review:'Validate archive and conflicts',title:'Saved Branch comparison for the same Run',
      table:'Branch comparison',revisions:'Revision comparison',match:'Match',different:'Different',unknown:'Unknown',
      archive:'In archive',target:'In target Run',scope:'A match does not assess unsaved edits'
    }
    mocks.previewSavedBranchImport.mockResolvedValueOnce({
      ...answer,can_restore:false,
      conflicts:[{code:'run_identity_exists',identity:'run',area:'runs'}],
      same_run_comparison:savedComparison()
    })
    mount()
    select()
    fireEvent.click(screen.getByRole('button',{name:l.review}))
    const panel = await screen.findByRole('region',{name:l.title})
    expect(panel).toHaveTextContent(l.scope)
    const table = within(panel).getByRole('table',{name:l.table})
    expect(within(table).getByRole('columnheader',{name:l.archive})).toBeInTheDocument()
    expect(within(table).getByRole('columnheader',{name:l.target})).toBeInTheDocument()
    expect(table.querySelector('[data-branch-id="main"] [data-comparison-status]')).toHaveTextContent(l.different)
    expect(table.querySelector('[data-branch-id="unchanged"] [data-comparison-status]')).toHaveTextContent(l.match)
    expect(table.querySelector('[data-branch-id="omitted"] [data-comparison-status]')).toHaveTextContent(l.unknown)
    const detail = panel.querySelector<HTMLDetailsElement>('details[data-branch-id="main"]')
    expect(detail).not.toBeNull()
    if (!detail) throw new Error('Missing revision details')
    await act(async()=>{
      detail.open = true
      fireEvent(detail,new Event('toggle'))
    })
    const revisions = await within(panel).findByRole('table',{name:l.revisions + ' main'})
    expect(revisions.querySelector('[data-revision-id="revision"] [data-comparison-status]')).toHaveTextContent(l.match)
    expect(revisions.querySelector('[data-revision-id="target-later"] [data-comparison-status]')).toHaveTextContent(l.different)
    expect(mocks.confirmSavedBranchImport).not.toHaveBeenCalled()
    expect(screen.queryByRole('checkbox')).not.toBeInTheDocument()
  })

  it('never displays foreign Saved history for a matching Run name',async()=>{
    mocks.previewSavedBranchImport.mockResolvedValueOnce({
      ...answer,can_restore:false,
      conflicts:[{code:'run_name_exists',identity:answer.display_name}],
      same_run_comparison:{...savedComparison(),run_id:'unrelated-run'}
    })
    mount()
    select()
    fireEvent.click(screen.getByRole('button',{name:'Validate archive and conflicts'}))
    expect(await screen.findByRole('alert')).toHaveTextContent('Restore is blocked')
    expect(screen.queryByRole('region',{name:'Saved Branch comparison for the same Run'})).not.toBeInTheDocument()
    expect(screen.queryByText('target-later')).not.toBeInTheDocument()
    expect(mocks.confirmSavedBranchImport).not.toHaveBeenCalled()
  })

  it('rejects invalid files before any request',()=>{
    mount()
    select('foreign.json')
    expect(screen.getByRole('alert')).toHaveTextContent('Select a valid')
    expect(screen.getByRole('button',{name:'Validate archive and conflicts'})).toBeDisabled()
    expect(mocks.previewSavedBranchImport).not.toHaveBeenCalled()
  })
  it('invalidates a reviewed preview when another file is selected',async()=>{
    mount()
    select()
    fireEvent.click(screen.getByRole('button',{name:'Validate archive and conflicts'}))
    expect(await screen.findByText(/currently has no target identity conflicts/)).toBeInTheDocument()
    select('replacement.sqbranch')
    expect(screen.queryByText(/currently has no target identity conflicts/)).not.toBeInTheDocument()
    expect(mocks.previewSavedBranchImport).toHaveBeenCalledTimes(1)
  })
  it('ignores delayed preview replies after explicit cancellation',async()=>{
    let resolve!: (value:typeof answer)=>void
    mocks.previewSavedBranchImport.mockImplementationOnce(()=>new Promise<typeof answer>(r=>{resolve=r}))
    mount()
    select()
    fireEvent.click(screen.getByRole('button',{name:'Validate archive and conflicts'}))
    expect(screen.getByRole('status')).toHaveTextContent('Verifying exact SHA-256')
    fireEvent.click(screen.getByRole('button',{name:'Clear review'}))
    await act(async()=>{resolve(answer)})
    expect(screen.queryByText(/currently has no target identity conflicts/)).not.toBeInTheDocument()
    expect(screen.getByRole('button',{name:'Validate archive and conflicts'})).toBeDisabled()
  })
  it('never presents partial data when backend validation fails',async()=>{
    mocks.previewSavedBranchImport.mockRejectedValueOnce(new Error('Saved owner invalid'))
    mount()
    select()
    fireEvent.click(screen.getByRole('button',{name:'Validate archive and conflicts'}))
    expect(await screen.findByRole('alert')).toHaveTextContent('Saved owner invalid')
    expect(screen.queryByText(/currently has no target identity conflicts/)).not.toBeInTheDocument()
  })
  const giveConsent = () => {
    fireEvent.change(screen.getByLabelText('Operator name'),{target:{value:'Admin'}})
    fireEvent.change(screen.getByLabelText('Restore reason'),{target:{value:'Recovery test'}})
    fireEvent.click(screen.getByRole('checkbox',{name:/I confirm restoration/}))
  }
  it('uses one immutable command for uncertain outcomes and links only after the verified receipt',async()=>{
    mocks.confirmSavedBranchImport.mockRejectedValueOnce(new Error('Connection lost'))
    mount()
    const file = select()
    fireEvent.click(screen.getByRole('button',{name:'Validate archive and conflicts'}))
    await screen.findByRole('button',{name:'Restore Run'})
    giveConsent()
    fireEvent.click(screen.getByRole('button',{name:'Restore Run'}))
    const retry = await screen.findByRole('button',{name:'Retry the same restore'})
    expect(screen.getByLabelText('Restore reason')).toBeDisabled()
    expect(screen.getByLabelText('Select an archive up to 128 MiB')).toBeDisabled()
    expect(screen.queryByRole('link',{name:'Open restored Run'})).not.toBeInTheDocument()
    fireEvent.click(retry)
    expect(await screen.findByRole('link',{name:'Open restored Run'})).toHaveAttribute('href','/admin/runs/run')
    expect(mocks.confirmSavedBranchImport).toHaveBeenCalledTimes(2)
    expect(mocks.confirmSavedBranchImport.mock.calls[1].slice(0,3))
      .toEqual([file,answer,mocks.confirmSavedBranchImport.mock.calls[0][2]])
  })
  it('requires fresh review and new consent after a stale target preview',async()=>{
    mocks.confirmSavedBranchImport.mockRejectedValueOnce(new mocks.ArchiveRestoreRejected(
      'Target changed',409,'stale_import_preview'
    ))
    mount()
    select()
    const review = screen.getByRole('button',{name:'Validate archive and conflicts'})
    fireEvent.click(review)
    await screen.findByRole('button',{name:'Restore Run'})
    giveConsent()
    fireEvent.click(screen.getByRole('button',{name:'Restore Run'}))
    expect(await screen.findByRole('alert')).toHaveTextContent('Review the archive again')
    expect(screen.queryByRole('button',{name:'Restore Run'})).not.toBeInTheDocument()
    fireEvent.click(review)
    expect(await screen.findByRole('button',{name:'Restore Run'})).toBeDisabled()
    expect(mocks.confirmSavedBranchImport).toHaveBeenCalledTimes(1)
  })

  const restorePanel = () => screen.getByRole('region',{name:'Restore existing Run'})
  const restorePrepareLabel = 'Prepare backup and restore review'
  const restoreConsentLabel = 'I confirm replacing this Run from the reviewed archive.'
  function delayed<T>() {
    let resolve!: (value:T)=>void
    let reject!: (reason:Error)=>void
    const promise = new Promise<T>((accept,decline)=>{resolve=accept;reject=decline})
    return {promise,resolve,reject}
  }
  function selectRestoreFile(file=restoreFile()) {
    fireEvent.change(screen.getByLabelText('Select an archive up to 128 MiB'),{target:{files:[file]}})
    return file
  }
  async function reviewSameRunSource() {
    mocks.previewSavedBranchImport.mockResolvedValueOnce(restoreSourcePreview())
    const view = mount()
    const file = selectRestoreFile()
    fireEvent.click(screen.getByRole('button',{name:'Validate archive and conflicts'}))
    const panel = await screen.findByRole('region',{name:'Restore existing Run'})
    return {view,file,panel}
  }
  async function prepareExistingRun() {
    const source = await reviewSameRunSource()
    fireEvent.click(within(source.panel).getByRole('button',{name:restorePrepareLabel}))
    const consent = await within(source.panel).findByRole('checkbox',{name:restoreConsentLabel})
    await waitFor(()=>expect(consent).toBeEnabled())
    return source
  }
  function consentToExistingRestore(panel:HTMLElement) {
    const request = restoreConfirmRequest()
    fireEvent.change(within(panel).getByLabelText('Restore operator name'),{target:{value:request.operator_label}})
    fireEvent.change(within(panel).getByLabelText('Restore reason'),{target:{value:request.audit_reason}})
    fireEvent.click(within(panel).getByRole('checkbox',{name:restoreConsentLabel}))
  }

  it.each(['en','cs'] as const)('never offers full-Run replacement or foreign history for a name-only collision in %s',async language=>{
    mocks.language = language
    const source = restoreSourcePreview()
    mocks.previewSavedBranchImport.mockResolvedValueOnce({
      ...source, conflicts:[{code:'run_name_exists',identity:source.display_name,area:'runs'}],
      same_run_comparison:{...source.same_run_comparison,run_id:'foreign-run'}
    })
    mount()
    select()
    const labels = language === 'cs' ? {
      validate:'Ověřit archiv a konflikty',panel:'Obnova existujícího Runu',
      prepare:'Připravit zálohu a náhled obnovy',comparison:'Porovnání uložených větví stejného Runu',
      copy:'Zkontrolovat kopii'
    } : {
      validate:'Validate archive and conflicts',panel:'Restore existing Run',
      prepare:restorePrepareLabel,comparison:'Saved Branch comparison for the same Run',copy:'Preview copy'
    }
    fireEvent.click(screen.getByRole('button',{name:labels.validate}))
    await screen.findByText(/run_name_exists/)
    expect(screen.queryByRole('region',{name:labels.panel})).not.toBeInTheDocument()
    expect(screen.queryByRole('button',{name:labels.prepare})).not.toBeInTheDocument()
    expect(screen.queryByRole('region',{name:labels.comparison})).not.toBeInTheDocument()
    expect(screen.queryByText('newer')).not.toBeInTheDocument()
    expect(screen.getByRole('button',{name:labels.copy})).toBeEnabled()
    expect(restoreMocks.prepareRunRestore).not.toHaveBeenCalled()
    expect(restoreMocks.reviewRunRestore).not.toHaveBeenCalled()
    expect(restoreMocks.confirmRunRestore).not.toHaveBeenCalled()
  })

  it('prepares an existing same-ID full Run only after explicit action and still requires fresh consent',async()=>{
    const {file,panel} = await reviewSameRunSource()
    expect(restoreMocks.prepareRunRestore).not.toHaveBeenCalled()
    expect(restoreMocks.confirmRunRestore).not.toHaveBeenCalled()
    fireEvent.click(within(panel).getByRole('button',{name:restorePrepareLabel}))
    const consent = await within(panel).findByRole('checkbox',{name:restoreConsentLabel})
    expect(consent).not.toBeChecked()
    expect(within(panel).getByRole('button',{name:'Restore existing Run'})).toBeDisabled()
    expect(restoreMocks.prepareRunRestore).toHaveBeenCalledTimes(1)
    expect(restoreMocks.prepareRunRestore.mock.calls[0].slice(0,2)).toEqual([file,restorePrepareRequest()])
    expect(parseRestorePending(localStorage.getItem(RESTORE_PENDING_KEY)!)).toMatchObject({
      stage:'review',binding:restoreBindingFixture()
    })
    expect(restoreMocks.confirmRunRestore).not.toHaveBeenCalled()
    expect(previewArchiveCopy).not.toHaveBeenCalled()
    expect(mocks.confirmSavedBranchImport).not.toHaveBeenCalled()
  })

  it('blocks stale Copy and file handlers synchronously when preparation starts in the same act',async()=>{
    const pending = delayed<RunRestorePreparation>()
    restoreMocks.prepareRunRestore.mockReturnValueOnce(pending.promise)
    const {file,panel} = await reviewSameRunSource()
    const prepare = within(panel).getByRole('button',{name:restorePrepareLabel})
    const copy = screen.getByRole('button',{name:'Preview copy'})
    const picker = screen.getByLabelText('Select an archive up to 128 MiB')
    act(()=>{
      fireEvent.click(prepare)
      fireEvent.click(copy)
      fireEvent.change(picker,{target:{files:[restoreFile('replacement.sqbranch')]}})
    })
    await waitFor(()=>expect(restoreMocks.prepareRunRestore).toHaveBeenCalledTimes(1))
    expect(restoreMocks.prepareRunRestore.mock.calls[0][0]).toBe(file)
    expect(previewArchiveCopy).not.toHaveBeenCalled()
    expect(picker).toBeDisabled()
    expect(copy).toBeDisabled()
    expect(screen.queryByRole('button',{name:'Clear review'})).not.toBeInTheDocument()
    expect(screen.queryByText(/replacement\.sqbranch/)).not.toBeInTheDocument()
    await act(async()=>{pending.resolve(restorePreparation())})
    await within(panel).findByRole('checkbox',{name:restoreConsentLabel})
    expect(previewArchiveCopy).not.toHaveBeenCalled()
    expect(mocks.previewSavedBranchImport).toHaveBeenCalledTimes(1)
  })

  it('blocks stale restore preparation synchronously while a Copy preview owns the parent lock',async()=>{
    const pending = delayed<ArchiveCopyPreview>()
    vi.mocked(previewArchiveCopy).mockReturnValueOnce(pending.promise)
    const {panel} = await reviewSameRunSource()
    const prepare = within(panel).getByRole('button',{name:restorePrepareLabel})
    const copy = screen.getByRole('button',{name:'Preview copy'})
    act(()=>{
      fireEvent.click(copy)
      fireEvent.click(prepare)
    })
    expect(previewArchiveCopy).toHaveBeenCalledTimes(1)
    expect(restoreMocks.prepareRunRestore).not.toHaveBeenCalled()
    expect(prepare).toBeDisabled()
    expect(screen.getByLabelText('Select an archive up to 128 MiB')).toBeDisabled()
    await act(async()=>{pending.reject(new Error('Copy review stopped'))})
    await within(screen.getByRole('region',{name:'Import as copy'})).findByText('Copy review stopped')
    expect(within(panel).getByRole('button',{name:restorePrepareLabel})).toBeEnabled()
    expect(restoreMocks.prepareRunRestore).not.toHaveBeenCalled()
  })

  it('keeps lost-confirm source controls locked and replays persisted JSON after remount without a File',async()=>{
    let retainedAtPost:string|null = null
    restoreMocks.confirmRunRestore.mockImplementationOnce(async()=>{
      retainedAtPost = localStorage.getItem(RESTORE_PENDING_KEY)
      throw new Error('Connection lost after commit')
    })
    const {view,panel} = await prepareExistingRun()
    consentToExistingRestore(panel)
    fireEvent.click(within(panel).getByRole('button',{name:'Restore existing Run'}))
    await waitFor(()=>expect(within(panel).getByRole('button',{name:'Retry the original command'})).toBeEnabled())
    expect(retainedAtPost).not.toBeNull()
    const retained = parseRestorePending(retainedAtPost!)
    if (retained.stage !== 'confirm') throw new Error('Confirmation must be durable before its POST.')
    const exactBody = JSON.stringify(retained.request)
    expect(retained.binding).toEqual(restoreBindingFixture())
    expect(JSON.stringify(restoreMocks.confirmRunRestore.mock.calls[0][1])).toBe(exactBody)
    expect(screen.getByLabelText('Select an archive up to 128 MiB')).toBeDisabled()
    expect(screen.queryByRole('button',{name:'Clear review'})).not.toBeInTheDocument()
    expect(screen.getByRole('button',{name:'Preview copy'})).toBeDisabled()
    expect(screen.queryByRole('link',{name:'Open restored Run'})).not.toBeInTheDocument()
    view.unmount()
    mount()
    const resumed = restorePanel()
    const retry = within(resumed).getByRole('button',{name:'Retry the original command'})
    expect(screen.getByLabelText('Select an archive up to 128 MiB')).toBeDisabled()
    expect(within(resumed).queryByRole('checkbox')).not.toBeInTheDocument()
    expect(screen.queryByText(/world\.sqbranch/)).not.toBeInTheDocument()
    expect(restoreMocks.prepareRunRestore).toHaveBeenCalledTimes(1)
    expect(restoreMocks.reviewRunRestore).not.toHaveBeenCalled()
    expect(restoreMocks.confirmRunRestore).toHaveBeenCalledTimes(1)
    fireEvent.click(retry)
    expect(await within(resumed).findByRole('link',{name:'Open restored Run'})).toHaveAttribute('href','/admin/runs/run')
    expect(restoreMocks.confirmRunRestore).toHaveBeenCalledTimes(2)
    expect(restoreMocks.confirmRunRestore.mock.calls[1][0]).toEqual(retained.binding)
    expect(JSON.stringify(restoreMocks.confirmRunRestore.mock.calls[1][1])).toBe(exactBody)
    expect(restoreMocks.prepareRunRestore).toHaveBeenCalledTimes(1)
    expect(restoreMocks.reviewRunRestore).not.toHaveBeenCalled()
  })

  it('revokes an unconfirmed restore when the source changes, including its stale submit handler',async()=>{
    const {panel} = await prepareExistingRun()
    consentToExistingRestore(panel)
    const confirm = within(panel).getByRole('button',{name:'Restore existing Run'})
    expect(confirm).toBeEnabled()
    const form = confirm.closest('form')
    if (!form) throw new Error('Expected the actual recovery confirmation form.')
    const picker = screen.getByLabelText('Select an archive up to 128 MiB')
    act(()=>{
      fireEvent.change(picker,{target:{files:[restoreFile('different-source.sqbranch')]}})
      fireEvent.submit(form)
    })
    await waitFor(()=>expect(within(panel).queryByRole('checkbox',{name:restoreConsentLabel})).not.toBeInTheDocument())
    expect(screen.getByText(/different-source\.sqbranch/)).toBeInTheDocument()
    expect(within(panel).queryByRole('button',{name:'Restore existing Run'})).not.toBeInTheDocument()
    expect(within(panel).getByRole('button',{name:'Refresh restore review'})).toBeEnabled()
    expect(restoreMocks.prepareRunRestore).toHaveBeenCalledTimes(1)
    expect(restoreMocks.reviewRunRestore).not.toHaveBeenCalled()
    expect(restoreMocks.confirmRunRestore).not.toHaveBeenCalled()
    expect(mocks.confirmSavedBranchImport).not.toHaveBeenCalled()
  })

})
