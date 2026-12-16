import { fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { SavedPlayerIdentityPage } from './SavedPlayerIdentityPage'

const api=vi.hoisted(()=>({
  getSavedPlayerProfile:vi.fn(), getSavedPlayerSportingProfile:vi.fn(),
  getHistoricalSavedPlayerSportingProfile:vi.fn(), listSavedRevisionHistory:vi.fn(),
}))
const context=vi.hoisted(()=>({time:{mode:'present',viewCheckpointId:null},language:'en',fork:false}))
vi.mock('../api/client',()=>({...api,ApiError:class ApiError extends Error{}}))
vi.mock('../admin/AdminBranchContext',()=>({useAdminBranch:()=>({
  selectedBranch:{
    run_id:'run-a',branch_id:'branch-a',saved_head_revision_id:'head-a',
    status:'active',read_only:false,forked_from_branch_id:context.fork?'original':null,
  },
  isLoading:false,error:null
})}))
vi.mock('../admin/AdminTimeContext',()=>({useAdminTime:()=>context.time}))
vi.mock('../i18n/LanguageContext',()=>({useLanguage:()=>({language:context.language})}))
vi.mock('../components/FollowStar',()=>({FollowStar:()=> <span data-testid="follow-star">star</span>}))
vi.mock('./SavedPlayerMatchesPanel',()=>({SavedPlayerMatchesPanel:()=> <div data-testid="saved-matches">Real saved matches panel</div>}))
function mount(entry='/admin/runs/run-a/people/p1'){
  const client=new QueryClient({defaultOptions:{queries:{retry:false}}})
  const ui=()=> <QueryClientProvider client={client}>
    <MemoryRouter initialEntries={[entry]}><Routes>
      <Route path="/admin/runs/:runId/people/:playerId" element={<SavedPlayerIdentityPage/>}/>
    </Routes></MemoryRouter>
  </QueryClientProvider>
  const view=render(ui())
  return {...view,refresh:()=>view.rerender(ui())}
}
const profile={
  schema_version:'saved_player_profile.v1',run_id:'run-a',branch_id:'branch-a',
  saved_revision_id:'head-a',player_id:'p1',source:'selected_branch_saved_revision',
  identity:{player_id:'p1',display_name:'Sample Player',country_code:'CZE',identity_source:'initial_world'},
  ranking_status:'unpublished',ranking_week_ordinal:null,rank:null,points:null,
  titles:0,final_appearances:0,total_tournament_results:0,tournament_results:[]
}
const attributesProfile = {
  schema_version: 'saved_player_sporting_profile.v1',
  run_id: 'run-a', branch_id: 'branch-a', saved_revision_id: 'head-a', player_id: 'p1',
  sporting: null,
}
const groups = Object.entries({ Technical: 10, Move: 9, Tactics: 9, Mental: 10, Physical: 9, Creativity: 10 })
  .map(([name, count]) => ({
    name, attributes: Array.from({ length: count }, (_, index) => [`${name} attribute ${index}`, index]),
  }))
const sporting = {
  ovr: 123, potential_ovr: 145, current_form: 120, match_sharpness: 15, long_term_fatigue: 0, groups,
}

describe('Saved player profile',()=>{
  beforeEach(()=>{
    vi.clearAllMocks()
    context.time.mode='present'
    context.language='en'
    context.fork=false
    api.getSavedPlayerProfile.mockResolvedValue(profile)
    api.getSavedPlayerSportingProfile.mockResolvedValue(attributesProfile)
  })
  it('starts read-only with overview; career/matches open on explicit tab',async()=>{
    mount()
    expect(await screen.findByRole('heading',{name:'Sample Player'})).toBeInTheDocument()
    expect(screen.getByRole('tab',{name:'Overview'})).toHaveAttribute('aria-selected','true')
    expect(screen.queryByTestId('saved-matches')).not.toBeInTheDocument()
    expect(api.getSavedPlayerSportingProfile).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('tab',{name:'Attributes'}))
    expect(await screen.findByText('This revision has no saved sporting state for the player yet.')).toBeInTheDocument()
    expect(api.getSavedPlayerSportingProfile).toHaveBeenCalledWith('run-a', 'branch-a', 'head-a', 'p1')
    fireEvent.click(screen.getByRole('tab',{name:'Career & results'}))
    expect(screen.getByTestId('saved-matches')).toBeInTheDocument()
  })
  it('shows all saved attributes and derived values for the same player and revision', async () => {
    api.getSavedPlayerSportingProfile.mockResolvedValue({ ...attributesProfile, sporting })
    mount('/admin/runs/run-a/people/p1?tab=attributes')
    expect(await screen.findByText('Potential OVR')).toBeInTheDocument()
    expect(screen.getByText('123')).toBeInTheDocument()
    expect(screen.getAllByRole('rowheader')).toHaveLength(57)
    expect(screen.getByRole('heading', { name: 'Creativity' })).toBeInTheDocument()
    expect(screen.getByRole('row', { name: 'Technical attribute 0 0' })).toBeInTheDocument()
  })
  it('opens verified fork attributes when the overview has no published player identity', async () => {
    context.fork = true
    api.getSavedPlayerProfile.mockResolvedValue({ ...profile, identity: null })
    api.getSavedPlayerSportingProfile.mockResolvedValue({ ...attributesProfile, sporting })
    mount()
    fireEvent.click(await screen.findByRole('button', { name: 'Attributes' }))
    expect(await screen.findByRole('row', { name: 'Technical attribute 0 0' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Set an attribute from this week' })).toBeInTheDocument()
  })
  it('suppresses attributes from a foreign Saved Revision', async () => {
    api.getSavedPlayerSportingProfile.mockResolvedValue({
      ...attributesProfile, sporting, saved_revision_id: 'foreign',
    })
    mount('/admin/runs/run-a/people/p1?tab=attributes')
    expect(await screen.findByRole('alert')).toHaveTextContent('selected player or Saved Revision')
    expect(screen.queryByText('Potential OVR')).not.toBeInTheDocument()
  })
  it('loads older Saved revisions on demand and shows the exact chosen player scope', async () => {
    api.getSavedPlayerSportingProfile.mockResolvedValue({ ...attributesProfile, sporting })
    const older = { revision_id: 'older', sequence: 1, revision_branch_id: 'source-branch' }
    api.listSavedRevisionHistory
      .mockResolvedValueOnce({
        run_id: 'run-a', branch_id: 'branch-a', next_before_sequence: 2,
        saved_revisions: [{ revision_id: 'head-a', sequence: 2, revision_branch_id: 'branch-a' }],
      })
      .mockResolvedValueOnce({
        run_id: 'run-a', branch_id: 'branch-a', next_before_sequence: null, saved_revisions: [older],
      })
    api.getHistoricalSavedPlayerSportingProfile.mockResolvedValue({
      ...attributesProfile, saved_revision_id: 'older', revision_branch_id: 'source-branch',
      sporting: { ...sporting, ovr: 87 },
    })
    mount('/admin/runs/run-a/people/p1?tab=attributes')
    expect(await screen.findByText('123')).toBeInTheDocument()
    expect(api.listSavedRevisionHistory).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: 'Choose Saved Revision' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Load older revisions' }))
    expect(await screen.findByRole('option', { name: 'Revision 1' })).toBeInTheDocument()
    expect(api.listSavedRevisionHistory).toHaveBeenLastCalledWith('run-a', 'branch-a', { limit: 20, beforeSequence: 2 })

    const select = screen.getByRole('combobox', { name: 'Saved Revision' })
    fireEvent.change(select, { target: { value: 'older' } })
    expect(await screen.findByText('87')).toBeInTheDocument()
    expect(screen.queryByText('123')).not.toBeInTheDocument()
    expect(api.getHistoricalSavedPlayerSportingProfile).toHaveBeenCalledWith('run-a', 'branch-a', 'older', 'p1')
    fireEvent.change(select, { target: { value: '' } })
    expect(await screen.findByText('123')).toBeInTheDocument()
  })
  it('rejects historical facts with a mismatched revision owner', async () => {
    api.listSavedRevisionHistory.mockResolvedValueOnce({
      run_id: 'run-a', branch_id: 'branch-a', next_before_sequence: null,
      saved_revisions: [{ revision_id: 'older', sequence: 1, revision_branch_id: 'expected-owner' }],
    })
    api.getHistoricalSavedPlayerSportingProfile.mockResolvedValue({
      ...attributesProfile, saved_revision_id: 'older', revision_branch_id: 'wrong-owner', sporting,
    })
    mount('/admin/runs/run-a/people/p1?tab=attributes')
    fireEvent.click(await screen.findByRole('button', { name: 'Choose Saved Revision' }))
    expect(await screen.findByRole('option', { name: 'Revision 1' })).toBeInTheDocument()
    fireEvent.change(screen.getByRole('combobox', { name: 'Saved Revision' }), { target: { value: 'older' } })
    expect(await screen.findByRole('alert')).toHaveTextContent('Saved Revision owner')
    expect(screen.queryByText('Potential OVR')).not.toBeInTheDocument()
  })
  it('restores the career tab from a match-detail return URL', async () => {
    mount('/admin/runs/run-a/people/p1?tab=career&careerSeason=2&careerPage=1')
    expect(await screen.findByRole('heading', {name: 'Sample Player'})).toBeInTheDocument()
    expect(screen.getByRole('tab', {name: 'Career & results'})).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByTestId('saved-matches')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('tab', {name: 'Overview'}))
    expect(screen.getByRole('tab', {name: 'Overview'})).toHaveAttribute('aria-selected', 'true')
  })
  it('shows recorded career totals on the verified overview without loading matches',async()=>{
    api.getSavedPlayerProfile.mockResolvedValue({...profile,titles:3,final_appearances:5})
    mount()
    const summary=await screen.findByRole('region',{name:'Saved profile summary'})
    expect(summary).toHaveTextContent('Recorded titles3')
    expect(summary).toHaveTextContent('Recorded final appearances5')
    expect(summary).toHaveTextContent('earlier unknown history is not zero')
    expect(screen.queryByTestId('saved-matches')).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button',{name:'Open career'}))
    expect(screen.getByRole('tab',{name:'Career & results'})).toHaveAttribute('aria-selected','true')
    expect(screen.getByTestId('saved-matches')).toBeInTheDocument()
    expect(api.getSavedPlayerProfile).toHaveBeenCalledTimes(1)
  })
  it('hides current HEAD finals and match reads during a scoped historical career selection',async()=>{
    api.getSavedPlayerProfile.mockResolvedValue({...profile,titles:1,final_appearances:1,
      total_tournament_results:1,tournament_results:[{
        event_id:'later-event',event_name:'Later Open',season:'2005/06',week:12,finish:'champion'
      }]})
    const qs=new URLSearchParams({tab:'career',
      career_scope:JSON.stringify(['run-a','branch-a','head-a','p1']),career_asof:'0'})
    mount('/admin/runs/run-a/people/p1?'+qs.toString())
    expect(await screen.findByRole('heading',{name:'Sample Player'})).toBeInTheDocument()
    expect(screen.getByText(/Current Saved HEAD finals and matches are hidden/)).toBeInTheDocument()
    expect(screen.queryByText('Later Open')).not.toBeInTheDocument()
    expect(screen.queryByTestId('saved-matches')).not.toBeInTheDocument()
    expect(screen.queryByRole('heading',{name:'Tournament history'})).not.toBeInTheDocument()
  })
  it('ignores a historical career parameter owned by another player',async()=>{
    const qs=new URLSearchParams({tab:'career',
      career_scope:JSON.stringify(['run-a','branch-a','head-a','p2']),career_asof:'0'})
    mount('/admin/runs/run-a/people/p1?'+qs.toString())
    expect(await screen.findByRole('heading',{name:'Sample Player'})).toBeInTheDocument()
    expect(screen.getByTestId('saved-matches')).toBeInTheDocument()
    expect(screen.queryByText(/Current Saved HEAD finals and matches are hidden/)).not.toBeInTheDocument()
  })
  it('refuses historical mode instead of querying the current profile',()=>{
    context.time.mode='checkpoint'
    mount()
    expect(screen.getByText(/Historical player profile for this checkpoint is not supported/)).toBeInTheDocument()
    expect(api.getSavedPlayerProfile).not.toHaveBeenCalled()
  })
  it('keeps the published ranking ordinal without fabricating a 2000-based season or W61 date',async()=>{
    api.getSavedPlayerProfile.mockResolvedValue({
      ...profile,ranking_status:'ranked',ranking_week_ordinal:78,rank:3,points:42,
    })
    mount()
    expect(await screen.findByText('Latest publication · week index: 78')).toBeInTheDocument()
    expect(screen.queryByText(/2001\/02/)).not.toBeInTheDocument()
    expect(screen.queryByText(/W18/)).not.toBeInTheDocument()
  })
  it('does not render foreign-branch profile',async()=>{
    api.getSavedPlayerProfile.mockResolvedValue({...profile,saved_revision_id:'foreign'})
    mount()
    expect(await screen.findByRole('alert')).toHaveTextContent('Profile does not match')
    expect(screen.queryByRole('tab',{name:'Career & results'})).not.toBeInTheDocument()
  })
  it('hides a formerly verified profile when a later Retry fails',async()=>{
    api.getSavedPlayerProfile.mockResolvedValueOnce(profile)
    api.getSavedPlayerProfile.mockRejectedValueOnce(new Error('offline'))
    mount()
    expect(await screen.findByRole('heading',{name:'Sample Player'})).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button',{name:'Retry profile read'}))
    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(screen.queryByRole('heading',{name:'Sample Player'})).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button',{name:'Retry profile read'}))
    expect(await screen.findByRole('heading',{name:'Sample Player'})).toBeInTheDocument()
    expect(api.getSavedPlayerProfile).toHaveBeenCalledTimes(3)
  })
  it('recovers an unavailable Saved profile via explicit read-only Retry',async()=>{
    api.getSavedPlayerProfile.mockRejectedValueOnce(new Error('offline'))
    mount()
    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(screen.queryByText('Sample Player')).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button',{name:'Retry profile read'}))
    expect(await screen.findByRole('heading',{name:'Sample Player'})).toBeInTheDocument()
    expect(api.getSavedPlayerProfile).toHaveBeenCalledTimes(2)
  })
  it('preserves true zero ranking points rather than replacing it with missing data',async()=>{
    api.getSavedPlayerProfile.mockResolvedValue({
      ...profile,ranking_status:'ranked',ranking_week_ordinal:0,rank:1,points:0
    })
    mount()
    expect(await screen.findByText(/0.*points/)).toBeInTheDocument()
  })

  it('does not refetch Saved player history merely for a language change',async()=>{
    const view=mount()
    expect(await screen.findByRole('heading',{name:'Sample Player'})).toBeInTheDocument()
    fireEvent.click(screen.getByRole('tab',{name:'Career & results'}))
    const reads=api.getSavedPlayerProfile.mock.calls.length
    context.language='cs'
    view.refresh()
    expect(screen.getByRole('tab',{name:'Kariéra a výsledky'})).toHaveAttribute('aria-selected','true')
    expect(api.getSavedPlayerProfile).toHaveBeenCalledTimes(reads)
  })
})
