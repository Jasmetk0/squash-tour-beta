import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { LanguageProvider } from '../../i18n/LanguageContext'
import { ManagedTourCareer } from './ManagedTourCareer'
import type {TourProfile} from '../../api/gen2Managed'

const profile: TourProfile = {id:'synthetic-w52-w4-v1', kind:'tour', label:'Synthetic W52 qualification + main draw',
  edition_id:'synthetic-neutral-w52', entry_count:2, adoption_schema:'native_qmain_adoption.v2'}
const run = 'managed-native', branch = 'timeline-1'
const root = `/admin/gen2/runs/${run}/branches/${branch}/calendar-tour`
const hash = (x:string) => x.repeat(64)
const clock = {schema_version:'run_calendar.v1', weeks_per_year:52, season_start_year_week:1, start_year:2030, season_count:2}
function view(week = 2, saved = true, head = 'saved-opening', draft = 0, tour = hash('2')) {
  return {schema_version:'calendar_tour_inspection.v1', run_id:run, branch_id:branch, saved_head_revision_id:head,
    draft_version:draft, checkpoint_fingerprint:hash('1'), tour_fingerprint:tour, saved, can_initialize:false,
    players:[{player_id:'alex',name:'Alex',status:'active'},{player_id:'bo',name:'Bo',status:'active'},
      {player_id:'retired',name:'Retired',status:'retired'}],
    transition_blockers:[], season_transition_blockers:[], saved_completed_seasons:[], edition_evidence:{}, next_slot:null,
    state:{week:{calendar:clock, season_index:0,week}, editions:[], transitions:[], rankings:[
      {week:{season_index:0,week}, policy:{best_n:15,policy_id:'native'}, rows:[
        {rank:1,player_id:'retired',points:4,counted_results:[]},{rank:2,player_id:'alex',points:2,counted_results:[]},
        {rank:3,player_id:'bo',points:1,counted_results:[]},
      ]},
    ]}}
}
function json(value:unknown, snapshot?:string, status=200) {
  return new Response(JSON.stringify(value), {status, headers:{'Content-Type':'application/json',
    ...(snapshot ? {'X-Gen2-Managed-Snapshot':snapshot} : {})}})
}
function page() {
  render(<LanguageProvider><ManagedTourCareer run={run} branch={branch} profile={profile} /></LanguageProvider>)
}

describe('managed synthetic tournament UI', () => {
  beforeEach(() => {
    localStorage.clear()
    localStorage.setItem('squash-engine-language-v1', 'en')
  })
  afterEach(() => {cleanup(); vi.unstubAllGlobals()})

  it('only submits a reviewed exact server snapshot and reads the refreshed Saved HEAD', async () => {
    let current = view()
    let snapshot = 'opening-position'
    let intent: Record<string, unknown> | undefined
    const network = vi.fn((route: string, init?: RequestInit) => {
      if (route === root) return json(current, snapshot)
      expect(route).toMatch(new RegExp('^' + root + '/(preview|execute|save)$'))
      const payload = JSON.parse(String(init?.body))
      const headers = new Headers(init?.headers)
      expect(headers.get('X-Gen2-Managed-Snapshot')).toBe(snapshot)
      expect(headers.get('X-Squash-Gen2-Intent')).toBe('managed-v1')
      if (route.endsWith('/preview')) {
        intent = payload
        expect(payload).toMatchObject({action:'create-edition', expected_saved_head:'saved-opening',
          data:{schema_version:profile.adoption_schema, edition_id:profile.edition_id, player_ids:['alex','bo']}})
        return json({schema_version:'calendar_tour_command_preview.v1', run_id:run, branch_id:branch,
          command:payload, preview_fingerprint:hash('3'), impact:{}}, snapshot)
      }
      if (route.endsWith('/execute')) {
        expect(payload).toEqual({command:intent, expected_preview_fingerprint:hash('3'), explicit_confirmation:true})
        current = view(2, false, 'saved-opening', 1, hash('4')); snapshot = 'draft-position'
        return json({command_id:intent?.command_id}, snapshot,201)
      }
      expect(payload).toEqual({expected_draft_version:1, expected_calendar_tour_fingerprint:hash('4')})
      current = view(2,true,'saved-field',0,hash('4')); snapshot = 'saved-position'
      return json({schema_version:'calendar_tour_save_receipt.v1', run_id: run, branch_id:branch,
        saved_revision:{run_id:run,branch_id:branch,revision_id:'saved-field',parent_revision_id:'saved-opening'}},snapshot,201)
    })
    vi.stubGlobal('fetch',network)
    page()
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button',{name:'Review: Adopt ranked field and draw'}))
    expect(await screen.findByRole('button',{name:'Execute tournament command'})).toBeEnabled()
    expect(network.mock.calls.map(([url]) => url)).not.toContain(root + '/execute')
    await user.click(screen.getByRole('button',{name:'Execute tournament command'}))
    expect(await screen.findByRole('heading', {name:'S1 · W2 · Working Draft'})).toBeInTheDocument()
    await user.click(screen.getByRole('button',{name:'Save tournament career'}))
    expect(await screen.findByText('saved-field')).toBeInTheDocument()
    expect(screen.getByRole('heading',{name:'Saved ranking'})).toBeInTheDocument()
  })

  it('requires an explicit Save of completed play before offering independent confirmation', async () => {
    const finished = {
      edition:{edition_id:profile.edition_id,name:'Synthetic event'},
      tournament_fingerprint:hash('6'), result_confirmed:false, submissions:[], draw:null,
    }
    const current = view(4, false, 'saved-opening', 3, hash('4'))
    const played = {...current, state:{...current.state, editions:[finished]}}
    const saved = {...played, saved:true, draft_version:0, saved_head_revision_id:'saved-play'}
    let didSave = false
    const network = vi.fn((route:string) => {
      if (route === root) return json(didSave ? saved : played, 'tour-position')
      expect(route).toBe(root + '/save')
      didSave = true
      return json({schema_version:'calendar_tour_save_receipt.v1', run_id:run, branch_id:branch,
        saved_revision:{run_id:run,branch_id:branch,revision_id:'saved-play',parent_revision_id:'saved-opening'}},'saved-position',201)
    })
    vi.stubGlobal('fetch',network)
    page()
    const result = await screen.findByRole('button',{name:'Review: Confirm tournament result'})
    expect(result).toBeDisabled()
    expect(screen.getByText('Save the played matches before confirming the result.')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button',{name:'Save tournament career'}))
    expect(await screen.findByRole('heading',{name:'S1 · W4 · Saved'})).toBeInTheDocument()
    expect(result).toBeEnabled()
    expect(network.mock.calls.map(([url]) => url)).not.toContain(root + '/preview')
  })

  it('only previews a real season transition at a Saved, clear year end with another configured season', async () => {
    const current = view(52)
    let preview: Record<string,unknown> | undefined
    const network = vi.fn((route:string, init?:RequestInit) => {
      if (route === root) return json(current, 'saved-year-end')
      expect(route).toBe(root + '/preview')
      expect(new Headers(init?.headers).get('X-Gen2-Managed-Snapshot')).toBe('saved-year-end')
      const command = JSON.parse(String(init?.body))
      preview = command
      return json({schema_version:'calendar_tour_command_preview.v1', run_id:run, branch_id:branch,
        command, preview_fingerprint:hash('3'), impact:{target_week:{calendar:clock,season_index:1,week:1}}}, 'saved-year-end')
    })
    vi.stubGlobal('fetch',network)
    page()
    const user = userEvent.setup()
    const transition = await screen.findByRole('button',{name:'Review: Transition season'})
    expect(transition).toBeEnabled()
    expect(screen.getByRole('button',{name:'Review: Advance week'})).toBeDisabled()
    expect(preview).toBeUndefined()
    await user.click(transition)
    expect(await screen.findByRole('heading',{name:'Tournament command review'})).toBeInTheDocument()
    expect(screen.getByText('S2 · W1')).toBeInTheDocument()
    expect(preview).toMatchObject({action:'season-transition', expected_saved_head:'saved-opening', edition_id:null, data:{}})
    expect(network.mock.calls.map(([url]) => url)).not.toContain(root + '/execute')
  })

  it.each(['dirty','blockers','slot','end-of-horizon'])('disables season transition if %s', async reason => {
    const current = view(52, reason !== 'dirty')
    const season = current.state.week
    const altered = {
      ...current,
      ...reason === 'blockers' ? {season_transition_blockers:['required_saved_closure']} : {},
      ...reason === 'slot' ? {next_slot:{number:1,remaining:1,matches:[]}} : {},
      state:{...current.state,week:reason === 'end-of-horizon' ? {...season,season_index:1} : season},
    }
    vi.stubGlobal('fetch',vi.fn(() => json(altered,'opening-position')))
    page()
    expect(await screen.findByRole('button',{name:'Review: Transition season'})).toBeDisabled()
  })

  it('keeps Saved history read-only and refuses revision detail from a different branch', async () => {
    const row = {revision_id:'saved-opening', root:hash('5'), revision_branch_id:branch, sequence:0,
      kind:'gen2_native_creation', parent_revision_id:null, is_shared_revision:false, is_branch_head:true}
    const network = vi.fn((route:string, init?:RequestInit) => {
      expect(init?.method).toBe('GET')
      if (route === root) return json(view(), 'opening-position')
      if (route === root + '/saved-revisions?limit=50') return json({
        schema_version:'gen2_saved_history.v1',run_id:run,branch_id:branch,saved_head_revision_id:'saved-opening',
        head_root:hash('5'),total_count:1,saved_revisions:[row],next_before_revision_id:null,
      })
      return json({schema_version:'gen2_saved_history_detail.v1',run_id:run,branch_id:'other-branch',
        ...row, week:{season_index:0,week:2}})
    })
    vi.stubGlobal('fetch',network)
    page()
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button',{name:'Load Saved revisions'}))
    await user.click(await screen.findByRole('button',{name:'saved-opening'}))
    expect(await screen.findByRole('alert')).toHaveTextContent('verified lineage')
    expect(screen.queryByText(/saved-opening · S1/)).not.toBeInTheDocument()
  })

  it('fails closed without an authenticated managed Tour snapshot header', async () => {
    vi.stubGlobal('fetch',vi.fn(() => json(view())))
    page()
    expect(await screen.findByRole('alert')).toHaveTextContent('snapshot proof is unavailable')
    expect(screen.queryByRole('button',{name:'Review: Advance week'})).not.toBeInTheDocument()
  })
})
