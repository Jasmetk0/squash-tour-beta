import {act,fireEvent,render,screen,within} from '@testing-library/react'
import {MemoryRouter} from 'react-router-dom'
import {beforeEach,describe,expect,it,vi} from 'vitest'
import {SavedBranchArchiveImportPage} from './SavedBranchArchiveImportPage'
import type {SameRunArchiveComparison} from '../api/runBranchArchiveComparison'

const mocks=vi.hoisted(()=>({
  language:'en' as 'en' | 'cs',
  previewSavedBranchImport:vi.fn(),confirmSavedBranchImport:vi.fn(),
  ArchiveRestoreRejected:class extends Error {
    constructor(message:string,readonly status:number,readonly code:string) { super(message) }
  }
}))
vi.mock('../api/runBranchArchiveImportPreview',()=>({
  ...mocks,MAX_IMPORT_ARCHIVE_BYTES:128*1024*1024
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
    mocks.language = 'en'
    mocks.previewSavedBranchImport.mockResolvedValue(answer)
    mocks.confirmSavedBranchImport.mockResolvedValue(undefined)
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
})
