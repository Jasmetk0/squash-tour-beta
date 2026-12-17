import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import { LanguageProvider } from '../../i18n/LanguageContext'
import { ManagedManualCareer } from './ManagedManualCareer'

const scoped = '/admin/gen2/runs/run-roster/branches/branch-roster/standalone-match'
const h = (n: string) => n.repeat(64)
const player = (id: string, name: string) => ({player_id:id, name, country_code:'CZE',
  attributes:{technique:80, movement:79}, provenance:'authored-original'})
const original = [player('pa','Alice'),player('pb','Bea'),player('pc','Cora')]
const current = [player('pa','Renamed Alice'), original[1], original[2]]
const match = (id: string, a: ReturnType<typeof player>, b: ReturnType<typeof player>) => {
  const sets_won = {[a.player_id]:3,[b.player_id]:0}
  const pair = {match_id:id,player_a_id:a.player_id,player_b_id:b.player_id,winner_player_id:a.player_id,sets_won}
  return {
    detail:{match_id:id,input_context:{player_a:{player:a},player_b:{player:b}},result:{...pair,loser_player_id:b.player_id,
      sets:[{set_number:1,winner_player_id:a.player_id,loser_player_id:b.player_id,winner_games:11,loser_games:4}],
      rally_log:{events:[{rally_index:1,set_number:1,winner_player_id:a.player_id,official_resolution:'winner',
        elapsed_seconds:3.2,score_after:{points_a:1,points_b:0}}]},
    }},
    row:{...pair,player_a_name:a.name,player_b_name:b.name,rally_count:1},
  }
}
const first = match('old-match',original[0],original[1])
const next = match('new-match',current[1],current[2])
const state = (players: typeof original, ...matches: Array<typeof first>) => ({
  schema_version:'gen2.manual_roster_state.v2',players,match:matches[matches.length-1]?.detail ?? null,matches:matches.map(m => m.row),
})
const proof = {preview_fingerprint:h('3'),proposed_draft_fingerprint:h('4')}
function view(saved = state(current,first), draft = saved, version = 0, head = 'saved-roster') {
  return {run_id:'run-roster',branch_id:'branch-roster',display_name:'Roster career',saved_head_revision_id:head,
    saved_head_root:h('1'),draft_fingerprint:h(version || head === 'saved-new' ? '4' : '2'),draft_version:version,saved,draft}
}
function json(value: unknown, status = 200) {
  return new Response(JSON.stringify(value), {status, headers: {'Content-Type': 'application/json'}})
}
function mount(network: (url: string, req?: RequestInit) => Response) {
  const mock = vi.fn(network)
  vi.stubGlobal('fetch', mock)
  render(<LanguageProvider><ManagedManualCareer run="run-roster" branch="branch-roster" /></LanguageProvider>)
  return mock
}
beforeEach(() => {
  localStorage.clear()
  localStorage.setItem('squash-engine-language-v1','en')
})
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

it('selects two distinct Saved players, keeps Preview apart from Execute, and requires Save before the next match', async () => {
  const saved = state(current,first)
  const draft = state(current,first,next)
  const bodies: Record<string,unknown>[] = []
  let currentView = view(saved)
  const fetch = mount((url, req) => {
    if (url === scoped) return json(currentView)
    const data = JSON.parse(String(req?.body))
    bodies.push(data)
    if (url === scoped + '/preview') return json(proof)
    if (url === scoped + '/execute') {
      currentView = view(saved,draft,1)
      return json({action:data.command.action,command_id:data.command.command_id,saved_head_revision_id:'saved-roster',
        draft_version:1,preview_fingerprint:h('3'),draft_fingerprint:h('4')})
    }
    if (url === scoped + '/save') return json(view(draft,draft,0,'saved-new'))
    throw new Error(url)
  })
  const user = userEvent.setup()
  const review = await screen.findByRole('button',{name:'Review match'})
  expect(review).toBeDisabled()
  await user.selectOptions(screen.getByLabelText('Player A'),'pb')
  await user.selectOptions(screen.getByLabelText('Player B'),'pb')
  expect(screen.getByText('Choose two different players.')).toBeInTheDocument()
  expect(review).toBeDisabled()
  expect(bodies).toHaveLength(0)
  await user.selectOptions(screen.getByLabelText('Player B'),'pc')
  await user.click(review)
  expect(await screen.findByText('Bea : Cora · Seed 777')).toBeInTheDocument()
  expect(bodies).toHaveLength(1)
  expect(bodies[0]).toMatchObject({action:'play-exhibition',expected_saved_head:'saved-roster',expected_draft_version:0,
    expected_draft_fingerprint:h('2'),data:{player_a_id:'pb',player_b_id:'pc',seed:777}})
  await user.click(screen.getByRole('button',{name:'Confirm and play match'}))
  expect(await screen.findByText('Unsaved result')).toBeInTheDocument()
  expect(bodies[1]).toEqual({command:bodies[0],preview_fingerprint:h('3'),explicit_confirmation:true})
  expect(review).toBeDisabled()
  await user.click(screen.getByRole('button',{name:'Save career'}))
  expect(await screen.findByText('Saved matches: 2.')).toBeInTheDocument()
  expect(review).toBeEnabled()
  expect(fetch.mock.calls.slice(-3).map(([url]) => url)).toEqual([scoped + '/execute',scoped,scoped + '/save'])
})

it('preserves the rest of the authored DTO during review and never rewrites names in old results', async () => {
  const calls: unknown[] = []
  mount((url, req) => {
    if (url === scoped) return json(view())
    if (url === scoped + '/preview') {
      calls.push(JSON.parse(String(req?.body)))
      return json(proof)
    }
    if (url === scoped + '/matches/old-match') return json({
      run_id:'run-roster',branch_id:'branch-roster',match:first.detail,saved:true,
    })
    throw new Error(url)
  })
  const user = userEvent.setup()
  await user.click(await screen.findByRole('button',{name:'Edit Renamed Alice'}))
  expect(screen.getByRole('button',{name:'Review player change'})).toBeDisabled()
  await user.clear(screen.getByLabelText('Player name'))
  await user.type(screen.getByLabelText('Player name'),'Next Alice')
  await user.clear(screen.getByLabelText('Technique'))
  await user.type(screen.getByLabelText('Technique'),'91')
  await user.click(screen.getByRole('button',{name:'Review player change'}))
  expect(await screen.findByRole('button',{name:'Confirm player change'})).toBeInTheDocument()
  expect(calls).toEqual([expect.objectContaining({action:'update-roster-player',
    data:{player:{...current[0],name:'Next Alice',attributes:{...current[0].attributes,technique:91}}}})])
  expect(screen.getByRole('button',{name:'View match 1'})).toBeDisabled()
  await user.click(screen.getByRole('button',{name:'Cancel command review'}))
  await user.click(screen.getByRole('button',{name:'View match 1'}))
  const result = screen.getByRole('heading',{name:'Match result'}).closest('article')!
  expect(within(result).getByText('Alice 3 : 0 Bea')).toBeInTheDocument()
  expect(within(result).queryByText(/Renamed Alice/)).not.toBeInTheDocument()
})

it('rejects a history mutation or a detail from a different branch', async () => {
  const draft = state(current,first)
  draft.matches = [{...first.row,player_a_name:'Renamed Alice'}]
  mount(url => url === scoped ? json(view(state(current,first),draft,1)) : json({},404))
  expect(await screen.findByRole('alert')).toHaveTextContent('verified Saved prefix')
  expect(screen.queryByRole('heading',{name:'Roster'})).not.toBeInTheDocument()
  cleanup()

  mount(url => url === scoped ? json(view(state(current,first,next))) : json({
    run_id:'run-roster',branch_id:'branch-foreign',match:first.detail,saved:true,
  }))
  const user = userEvent.setup()
  await user.click(await screen.findByRole('button',{name:'View match 1'}))
  expect(await screen.findByRole('alert')).toHaveTextContent('differs from the selected history')
  expect(screen.getByText('Bea 3 : 0 Cora')).toBeInTheDocument()
})

it('fences manual actions during a history commit and recertifies same-head reload after an uncertain response', async () => {
  const parent = {revision_id:'saved-initial',root:h('0'),kind:'empty',revision_branch_id:'branch-roster',
    parent_revision_id:null,parent_root:null,sequence:1,is_branch_head:false,is_shared_revision:false}
  const head = {revision_id:'saved-roster',root:h('1'),kind:'saved',revision_branch_id:'branch-roster',
    parent_revision_id:parent.revision_id,parent_root:parent.root,sequence:2,is_branch_head:true,is_shared_revision:false}
  const directory = {run_id:'run-roster',primary_branch_id:'branch-roster',branches:[{
    branch_id:'branch-roster',display_name:'Timeline 1',parent_branch_id:null,from_revision_id:null,saved_head_revision_id:head.revision_id,
  }]}
  let fail: (response: Response) => void = () => { throw new Error('No pending confirmation') }
  const commit = new Promise<Response>(resolve => {fail = resolve})
  const fetch = vi.fn((url: string) => {
    if (url === scoped) return json(view())
    if (url === '/admin/gen2/runs/run-roster/branches') return json(directory)
    if (url === scoped + '/saved-revisions') return json({...view(),saved_revisions:[parent,head]})
    if (url === scoped + '/saved-revisions/saved-initial/restore-preflight') return json({...view(),
      source_saved_revision:head,target_saved_revision:parent,review:{expected_review_fingerprint:h('3')},
    })
    if (url === scoped + '/saved-revisions/saved-initial/restore') return commit
    throw new Error(url)
  })
  vi.stubGlobal('fetch',fetch)
  render(<LanguageProvider><ManagedManualCareer run="run-roster" branch="branch-roster"
    primaryBranch="branch-roster" historyEnabled directory={directory}/></LanguageProvider>)
  const user = userEvent.setup()
  await user.selectOptions(await screen.findByLabelText('Player A'),'pa')
  await user.selectOptions(screen.getByLabelText('Player B'),'pb')
  await user.click(screen.getByRole('button',{name:'Load manual Saved revisions'}))
  await user.click(await screen.findByRole('button',{name:'saved-initial'}))
  await user.click(screen.getByRole('button',{name:'Review manual Restore'}))
  await user.click(await screen.findByRole('button',{name:'Confirm manual Restore'}))
  await waitFor(() => {
    expect(screen.getByRole('button',{name:'Review match'})).toBeDisabled()
    expect(screen.getByRole('button',{name:'View match 1'})).toBeDisabled()
  })
  fail(json({detail:'The Saved position must be reloaded'},409))
  expect(await screen.findByRole('alert')).toHaveTextContent('must be reloaded')
  const history = screen.getByRole('button',{name:'Load manual Saved revisions'})
  expect(history).toBeDisabled()
  const reload = screen.getByRole('button',{name:'Reload career state'})
  await waitFor(() => expect(reload).toBeEnabled())
  await user.click(reload)
  await waitFor(() => expect(screen.getByRole('button',{name:'Load manual Saved revisions'})).toBeEnabled())
  await user.click(screen.getByRole('button',{name:'Load manual Saved revisions'}))
  expect(await screen.findByRole('button',{name:'saved-initial'})).toBeInTheDocument()
  expect(fetch.mock.calls.map(([url]) => url)).toContain('/admin/gen2/runs/run-roster/branches')
})
