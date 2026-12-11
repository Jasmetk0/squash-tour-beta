import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { PlayersPage } from './PlayersPage'

const api=vi.hoisted(()=>({getSavedPlayersInventory:vi.fn()}))
const context=vi.hoisted(()=>({
  branch:{run_id:'run-a',branch_id:'a',display_name:'Timeline A',saved_head_revision_id:'head-a',forked_from_branch_id:null as string|null},
  time:{mode:'present',viewCheckpointId:null}
}))
vi.mock('../api/client',()=>api)
vi.mock('../admin/AdminBranchContext',()=>({
  useAdminBranch:()=>({selectedBranch:context.branch,isLoading:false,error:null})
}))
vi.mock('../admin/AdminTimeContext',()=>({useAdminTime:()=>context.time}))
vi.mock('../i18n/LanguageContext',()=>({useLanguage:()=>({language:'en'})}))
const player=(id:string)=>({
  player_id:id,display_name:'Player '+id,country_code:'CZE',
  identity_source:'initial_world',age:null,status:'active',
  ovr:null,potential_ovr:null,ranking_status:'unpublished',rank:null
})
function mount():void {
  render(<QueryClientProvider client={new QueryClient({defaultOptions:{queries:{retry:false}}})}>
    <MemoryRouter initialEntries={['/admin/runs/run-a/players']}><Routes>
      <Route path="/admin/runs/:runId/players" element={<PlayersPage/>}/>
    </Routes></MemoryRouter>
  </QueryClientProvider>)
}
type Filters={offset:number;limit:number;search:string;country_code:string;status_filter:string;include_prepared:boolean}
const response=(filters:Filters,head='head-a')=>({
  schema_version:'saved_players_inventory.v1',run_id:'run-a',branch_id:'a',
  saved_revision_id:head,source:'selected_branch_saved_revision',time_context:'present',
  ranking_week_ordinal:null, ...filters,total:1001,has_more:filters.offset+filters.limit<1001,
  players:[player('p'+filters.offset)]
})
describe('Canonical Run Players',()=>{
  beforeEach(()=>{
    vi.clearAllMocks()
    context.branch.saved_head_revision_id='head-a'
    context.branch.forked_from_branch_id=null
    context.time.mode='present'
    api.getSavedPlayersInventory.mockImplementation(async (_r:string,_b:string,head:string,filters:Filters)=>response(filters,head))
  })
  it('uses Branch HEAD and real server pagination, never legacy API',async()=>{
    mount()
    expect(await screen.findByRole('link',{name:/Player p0/})).toHaveAttribute('href','/admin/runs/run-a/people/p0')
    expect(screen.getAllByText('—').length).toBeGreaterThan(1)
    expect(screen.queryByText('NR')).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button',{name:'Next →'}))
    await waitFor(()=>expect(screen.getByRole('link',{name:/Player p50/})).toBeInTheDocument())
    expect(api.getSavedPlayersInventory).toHaveBeenLastCalledWith('run-a','a','head-a',expect.objectContaining({offset:50,limit:50}))
    fireEvent.change(screen.getByRole('textbox',{name:'Player search'}),{target:{value:'Olivia'}})
    await waitFor(()=>expect(api.getSavedPlayersInventory).toHaveBeenLastCalledWith('run-a','a','head-a',expect.objectContaining({offset:0,search:'Olivia'})))
  })
  it('opens a fork player in the same Branch when the link is reloaded',async()=>{
    context.branch.forked_from_branch_id='original'
    mount()
    expect(await screen.findByRole('link',{name:/Player p0/}))
      .toHaveAttribute('href','/admin/runs/run-a/people/p0?branch=a')
  })
  it('shows the exact saved ranking week index without assuming a 61-week calendar',async()=>{
    api.getSavedPlayersInventory.mockImplementation(async (_r:string,_b:string,_h:string,filters:Filters)=>({
      ...response(filters),ranking_week_ordinal:78,
    }))
    mount()
    expect(await screen.findByText(/Ranking publication · week index 78/)).toBeInTheDocument()
    expect(screen.queryByText(/Ranking W18/)).not.toBeInTheDocument()
  })
  it('rejects a foreign Saved Revision response instead of displaying stale player',async()=>{
    api.getSavedPlayersInventory.mockImplementation(async (_r:string,_b:string,_h:string,filters:Filters)=>response(filters,'foreign'))
    mount()
    expect(await screen.findByRole('alert')).toHaveTextContent('Response does not belong')
    expect(screen.queryByRole('link',{name:/Player p0/})).not.toBeInTheDocument()
  })
  it('disables present-time fetch and shows no fake historical roster',async()=>{
    context.time.mode='checkpoint'
    mount()
    expect(screen.getByText(/Historical player projection is not supported/)).toBeInTheDocument()
    expect(api.getSavedPlayersInventory).not.toHaveBeenCalled()
  })
  it('filters by server ranking status and labels the page counts rather than Run totals',async()=>{
    api.getSavedPlayersInventory.mockImplementation(async (_r:string,_b:string,head:string,filters:Filters&{ranking_status_filter?:string})=>({
      ...response(filters,head),players:[{...player('p0'),ranking_status:filters.ranking_status_filter||'unpublished',
        rank:filters.ranking_status_filter==='ranked'?12:null}]
    }))
    mount()
    const overview=await screen.findByRole('region',{name:'Loaded page overview'})
    expect(overview).toHaveTextContent('Counts cover this loaded page only, not the entire Run.')
    fireEvent.change(screen.getByLabelText('Ranking status filter'),{target:{value:'ranked'}})
    await screen.findByText('#12')
    expect(api.getSavedPlayersInventory).toHaveBeenLastCalledWith('run-a','a','head-a',expect.objectContaining({ranking_status_filter:'ranked',offset:0}))
    expect(screen.getByRole('region',{name:'Loaded page overview'})).toHaveTextContent('Ranked1 / 1')
    fireEvent.click(screen.getByRole('button',{name:'Reset filters'}))
    expect(screen.getByLabelText('Ranking status filter')).toHaveValue('')
  })
  it('does not display a response for a different echoed filter',async()=>{
    api.getSavedPlayersInventory.mockImplementation(async (_r:string,_b:string,head:string,filters:Filters)=>({
      ...response(filters,head),search:'foreign-filter'
    }))
    mount()
    expect(await screen.findByRole('alert')).toHaveTextContent('Response does not belong')
    expect(screen.queryByRole('region',{name:'Loaded page overview'})).not.toBeInTheDocument()
  })
  it('requires explicit reveal before showing prepared prospects',async()=>{
    mount()
    await screen.findByRole('link',{name:/Player p0/})
    expect(api.getSavedPlayersInventory).toHaveBeenCalledWith('run-a','a','head-a',expect.objectContaining({include_prepared:false}))
    fireEvent.click(screen.getByRole('checkbox',{name:/explicitly reveal saved prepared prospects/}))
    await waitFor(()=>expect(api.getSavedPlayersInventory).toHaveBeenLastCalledWith('run-a','a','head-a',expect.objectContaining({include_prepared:true})))
  })
})
