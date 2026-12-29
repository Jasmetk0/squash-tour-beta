import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { LanguageProvider } from '../../i18n/LanguageContext'
import { stagedSource } from '../../test/atpSourceFixture'
import { ATPReferenceApplyPage } from './ATPReferenceApplyPage'

const hash=(s:string)=>s.repeat(64)
const ctx=vi.hoisted(()=>({
  draftVersion:0,
  stateFingerprint:null as string|null,
  savedHead:'r0',
  staged:false,
  sourceFingerprint:'a'.repeat(64),
  previewHead:'r0',
  previewConflicts:[] as string[]
}))
const api=vi.hoisted(()=>({
  getATPReferenceCatalog:vi.fn(),
  listRunContainers:vi.fn(),
  listRunBranches:vi.fn(),
  getBranchWorkingDraft:vi.fn(),
  getRunPackageState:vi.fn(),
  previewATPReference:vi.fn(),
  confirmATPReference:vi.fn(),
  saveRunPackageWorkingDraft:vi.fn()
}))
vi.mock('../../api/client',()=>api)

function mount():void {
  render(<QueryClientProvider client={new QueryClient({
    defaultOptions:{queries:{retry:false}}
  })}><MemoryRouter initialEntries={['/admin/packages/atp-tour-reference']}>
    <LanguageProvider><Routes>
      <Route path="/admin/packages/atp-tour-reference" element={<ATPReferenceApplyPage/>}/>
    </Routes></LanguageProvider>
  </MemoryRouter></QueryClientProvider>)
}
function source(){
  return {
    package_id:'atp_tour_1990_2026_reference_setup',
    package_type:'Setup',source_version:1,source_fingerprint:ctx.sourceFingerprint,
    reference_span:{from:1990,to:2026},provisional_years:[2026],
    usage:'source_reference_only_no_playable_calendar',
    children:[
      {package_id:'atp_tour_1990_2026_category',package_type:'Category',
        source_version:1,source_fingerprint:hash('b'),entity_count:11},
      {package_id:'atp_tour_1990_2026_series',package_type:'Series',
        source_version:1,source_fingerprint:hash('c'),entity_count:164}
    ]
  }
}
function stagedState(){
  return stagedSource(source(),'run/1','branch/1')
}
function preview(){
  return {
    atp_draft_status:ctx.staged?'setup_pending':'clean',
    atp_package_diff:ctx.staged?[{package_id:'atp_tour_1990_2026_category',added:11,updated:0,removed:0,versions:[1]}]:[],
    run_id:'run/1',branch_id:'branch/1',saved_head_revision_id:ctx.previewHead,
    draft_version:ctx.draftVersion,current_state_fingerprint:ctx.stateFingerprint,
    preview_fingerprint:hash('d'),
    document_identity:{package_id:'atp_tour_1990_2026_reference_setup',
      package_type:'Setup',source_version:1,source_fingerprint:hash('a')},
    additions:['atp_tour_1990_2026_category/atp_250'],unchanged:[],updates:[],
    not_included:[],unresolved:[],automatically_resolvable:[],invalid:[],
    conflicts:ctx.previewConflicts
  }
}
describe('ATP reference Apply UI — guarded, explicit Run Save',()=>{
  beforeEach(()=>{
    vi.clearAllMocks()
    localStorage.clear()
    Object.assign(ctx,{draftVersion:0,stateFingerprint:null,savedHead:'r0',
      staged:false,sourceFingerprint:hash('a'),previewHead:'r0',previewConflicts:[]})
    api.getATPReferenceCatalog.mockImplementation(async()=>source())
    api.listRunContainers.mockResolvedValue({run_containers:[{
      run_id:'run/1',display_name:'Custom Run',storage_kind:'custom_local',
      read_only:false,status:'working'
    }]})
    api.listRunBranches.mockImplementation(async()=>({run_branches:[{
      run_id:'run/1',branch_id:'branch/1',display_name:'Main',status:'active',
      read_only:false,saved_head_revision_id:ctx.savedHead
    }]}))
    api.getBranchWorkingDraft.mockImplementation(async()=>({
      run_id:'run/1',branch_id:'branch/1',
      draft_version:ctx.draftVersion,base_saved_revision_id:ctx.savedHead,
      status:ctx.staged?'dirty':'clean'
    }))
    api.getRunPackageState.mockImplementation(async()=>({
      fingerprint:ctx.stateFingerprint,
      state:ctx.staged?stagedState():null
    }))
    api.previewATPReference.mockImplementation(async()=>preview())
    api.confirmATPReference.mockImplementation(async(_run,_branch,request)=>{
      ctx.draftVersion++;ctx.staged=true;ctx.stateFingerprint=hash('e')
      return {state:stagedState(),state_fingerprint:ctx.stateFingerprint,
        draft_version:ctx.draftVersion,already_applied:false,command_id:request.command_id}
    })
    api.saveRunPackageWorkingDraft.mockImplementation(async()=>{
      ctx.staged=false;ctx.savedHead='r1'
      return {run_id:'run/1',branch_id:'branch/1',
        saved_revision:{revision_id:'r1',parent_revision_id:'r0',kind:'run_package_state',
          change_summary:{kind:'run_package_state',run_package_fingerprint:ctx.stateFingerprint}},
        working_draft:{run_id:'run/1',branch_id:'branch/1',
          status:'clean',base_saved_revision_id:'r1',draft_version:ctx.draftVersion+1}}
    })
  })
  async function selectTarget(){
    await screen.findByRole('option',{name:'Custom Run'})
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Target Run'}),'run/1')
    await screen.findByRole('option',{name:'Main'})
    await userEvent.selectOptions(screen.getByRole('combobox',{name:'Target Branch'}),'branch/1')
    await screen.findByText(/Přidávané:/)
  }

  it('shows a non-playable source and keeps all writes behind confirm and Save',async()=>{
    mount()
    expect(await screen.findByText(/11 položek/)).toBeInTheDocument()
    expect(screen.getByText(/164 položek/)).toBeInTheDocument()
    expect(screen.getByText(/2026 předběžný/)).toBeInTheDocument()
    expect(api.previewATPReference).not.toHaveBeenCalled()
    await selectTarget()
    expect(api.previewATPReference).toHaveBeenCalledWith('run/1','branch/1')
    expect(api.confirmATPReference).not.toHaveBeenCalled()
    expect(api.saveRunPackageWorkingDraft).not.toHaveBeenCalled()
    const button=screen.getByRole('button',{name:'Potvrdit do Working Draftu'})
    expect(button).toBeDisabled()
    await userEvent.click(screen.getByRole('checkbox'))
    await waitFor(()=>expect(button).toBeEnabled())
    await userEvent.click(button)
    await waitFor(()=>expect(api.confirmATPReference).toHaveBeenCalledTimes(1))
    expect(api.confirmATPReference.mock.calls[0][2]).toMatchObject({
      expected_head_revision_id:'r0',expected_draft_version:0,
      expected_state_fingerprint:null,expected_preview_fingerprint:hash('d'),
      conflict_resolutions:{}
    })
    expect(api.saveRunPackageWorkingDraft).not.toHaveBeenCalled()
    const saveButton=await screen.findByRole('button',{name:'Uložit Saved Revision'})
    await waitFor(()=>expect(saveButton).toBeEnabled())
    await userEvent.click(saveButton)
    expect(api.saveRunPackageWorkingDraft).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button',{name:'Potvrdit uložení všech změn'}))
    await waitFor(()=>expect(api.saveRunPackageWorkingDraft).toHaveBeenCalledWith(
      'run/1','branch/1',1
    ))
  })

  it('blocks stale Saved Head or mismatched source fingerprint',async()=>{
    ctx.previewHead='old-revision'
    mount();await selectTarget()
    expect(screen.getByRole('checkbox')).toBeDisabled()
    expect(screen.getByRole('button',{name:'Potvrdit do Working Draftu'})).toBeDisabled()
    expect(api.confirmATPReference).not.toHaveBeenCalled()
    expect(api.saveRunPackageWorkingDraft).not.toHaveBeenCalled()
  })

  it.each([
    {lastDigit:'a',blocked:true},
    {lastDigit:'b',blocked:false}
  ])('checks the entire Setup fingerprint at the same Saved Head (blocked=$blocked)',async({lastDigit,blocked})=>{
    const prefix='a'.repeat(63)
    ctx.sourceFingerprint=prefix+'b'
    const response=preview()
    response.document_identity.source_fingerprint=prefix+lastDigit
    api.previewATPReference.mockResolvedValue(response)
    mount();await selectTarget()
    const approval=screen.getByRole('checkbox')
    const confirm=screen.getByRole('button',{name:'Potvrdit do Working Draftu'})
    expect(approval).toHaveProperty('disabled',blocked)
    expect(confirm).toBeDisabled()
    await userEvent.click(approval)
    expect(confirm).toHaveProperty('disabled',blocked)
    if(blocked){
      expect(screen.getByRole('alert')).toHaveTextContent('Náhled neodpovídá')
      await userEvent.click(confirm)
    }
    expect(api.confirmATPReference).not.toHaveBeenCalled()
    expect(api.saveRunPackageWorkingDraft).not.toHaveBeenCalled()
  })

  it.each([
    {previewHead:'old-revision',mismatch:'Branch Saved Head'},
    {previewHead:'r0',mismatch:'Working Draft base'}
  ])('blocks approval when the preview disagrees only with the $mismatch',async({previewHead})=>{
    ctx.previewHead=previewHead
    api.getBranchWorkingDraft.mockResolvedValue({
      run_id:'run/1',branch_id:'branch/1',status:'clean',
      draft_version:ctx.draftVersion,base_saved_revision_id:'old-revision'
    })
    mount();await selectTarget()
    await screen.findByText(/Working Draft: clean \(v0\)/)
    const approval=screen.getByRole('checkbox')
    const confirm=screen.getByRole('button',{name:'Potvrdit do Working Draftu'})
    expect(approval).toBeDisabled()
    await userEvent.click(approval)
    expect(confirm).toBeDisabled()
    await userEvent.click(confirm)
    expect(screen.getByRole('alert')).toHaveTextContent('Náhled neodpovídá')
    expect(api.confirmATPReference).not.toHaveBeenCalled()
    expect(api.saveRunPackageWorkingDraft).not.toHaveBeenCalled()
  })

  it('requires an explicit decision for locally diverged Category data',async()=>{
    ctx.previewConflicts=['atp_tour_1990_2026_category/atp_250:local_divergence']
    mount();await selectTarget()
    const button=screen.getByRole('button',{name:'Potvrdit do Working Draftu'})
    expect(button).toBeDisabled()
    await userEvent.selectOptions(
      screen.getByRole('combobox',{name:'Resolve atp_tour_1990_2026_category/atp_250'}),
      'keep_run'
    )
    await userEvent.click(screen.getByRole('checkbox'))
    await userEvent.click(button)
    await waitFor(()=>expect(api.confirmATPReference).toHaveBeenCalledTimes(1))
    expect(api.confirmATPReference.mock.calls[0][2].conflict_resolutions).toEqual({
      'atp_tour_1990_2026_category/atp_250':'keep_run'
    })
  })
})
