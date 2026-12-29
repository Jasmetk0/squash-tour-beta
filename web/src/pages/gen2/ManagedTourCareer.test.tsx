import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {MemoryRouter} from 'react-router-dom'

import { LanguageProvider } from '../../i18n/LanguageContext'
import { ManagedTourCareer } from './ManagedTourCareer'
import type {TourProfile} from '../../api/gen2Managed'
import type {ManagedBranchDirectory} from '../../api/gen2ManagedFork'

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
function page(directory?: ManagedBranchDirectory, onBranchesChanged?: (value:ManagedBranchDirectory) => void, selectedProfile = profile, openingStatus = false) {
  render(<MemoryRouter><LanguageProvider><ManagedTourCareer run={run} branch={branch} profile={selectedProfile}
    directory={directory} openingStatus={openingStatus} onBranchesChanged={onBranchesChanged} /></LanguageProvider></MemoryRouter>)
}

describe('managed synthetic tournament UI', () => {
  beforeEach(() => {
    localStorage.clear()
    localStorage.setItem('squash-engine-language-v1', 'en')
  })
  afterEach(() => {cleanup(); vi.unstubAllGlobals()})

  it('offers all 76 FAX Editions and follows the one that waits for confirmation', async () => {
    const entryPortfolio = Array.from({length:76},(_,i) => ({edition_id:`FAX-V03-E${String(i).padStart(2,'0')}`,label:`Edition ${i}`}))
    const fax: TourProfile = {id:'fax-reference-v03-season-v1',kind:'tour',label:'FAX reference season',edition_id:'entry-portfolio',
      entry_count:0,adoption_schema:'native_qmain_auto_entry.v1',auto_entry:true,entryPortfolio}
    const waiting = entryPortfolio[40].edition_id
    const current = view()
    const week = current.state.week
    vi.stubGlobal('fetch',vi.fn(async () => json({...current,
      entry_portfolio:{saved_slot:[1,1],edition_lists:entryPortfolio.map(row => ({edition_id:row.edition_id,applications:[],draw_outcome:null}))},
      state:{...current.state,editions:[{edition:{edition_id:waiting,name:'Edition 40',week,announcement_week:week},
        submissions:[],field:null,draw:null,tournament_fingerprint:hash('3'),result_confirmed:false}]},
    },'proof')))
    page(undefined,undefined,fax)
    const select = await screen.findByLabelText('Selected Edition')
    expect(select).toHaveValue(waiting)
    expect(select.querySelectorAll('option')).toHaveLength(76)
    expect(screen.getByRole('button',{name:'Review: Confirm tournament result'})).toBeEnabled()
    expect(screen.getByText('Entries of current and coming tournaments (76)')).toBeInTheDocument()
    await userEvent.selectOptions(select,entryPortfolio[2].edition_id)
    expect(screen.getByRole('button',{name:'Review: Confirm tournament result'})).toBeDisabled()
  })

  it.each([['finals-admission','Admit the Finals field'],['finals-draw','Draw the Finals groups']])('does not offer a Finals slot before %s', async (stage,label) => {
    const entryPortfolio = [{edition_id:'FAX-V03-WTF',label:'Finals'}]
    const fax: TourProfile = {id:'fax-reference-v03-season-v1',kind:'tour',label:'FAX reference season',edition_id:'entry-portfolio',
      entry_count:0,adoption_schema:'native_qmain_auto_entry.v1',auto_entry:true,entryPortfolio}
    const current = view()
    const command_id = `native-portfolio:${stage}:1:1`
    vi.stubGlobal('fetch',vi.fn(async () => json({...current,
      next_slot:{number:1,remaining:1,matches:[]},
      pending_auto_entry:{edition_id:'entry-portfolio',stage,command_id,
        data:{schema_version:'native_entry_portfolio_slot.v1',stage,ordinal:1,edition_id:null}},
    },'proof')))
    page(undefined,undefined,fax)
    expect(await screen.findByRole('button',{name:`Review: ${label}`})).toBeEnabled()
    expect(screen.getByRole('button',{name:'Review: Play slot'})).toBeDisabled()
  })

  it('shows a verified opening week before exposing any controls and replaces it with the full view', async () => {
    let finish!: (response:Response) => void
    const full = new Promise<Response>(resolve => {finish = resolve})
    const network = vi.fn((route:string) => {
      if (route === root + '/opening-status') return Promise.resolve(json({
        schema_version:'gen2_managed_tour_opening.v1',run_id:run,branch_id:branch,
        season_index:0,week:2,saved_head_revision_id:'initial-head',pending_draft_entries:1,
      }))
      expect(route).toBe(root)
      return full
    })
    vi.stubGlobal('fetch',network)
    page(undefined,undefined,profile,true)
    expect(await screen.findByText('Verifying history and available actions…')).toBeInTheDocument()
    expect(screen.getByText('Working Draft entries: 1', {exact:false})).toBeInTheDocument()
    expect(screen.queryByRole('button',{name:'Review: Advance week'})).not.toBeInTheDocument()
    finish(json(view(3,true,'later-head'), 'later-server-position'))
    expect(await screen.findByText('S1 · W3 · Saved')).toBeInTheDocument()
    expect(screen.queryByText('initial-head')).not.toBeInTheDocument()
    expect(network.mock.calls).toEqual([[root + '/opening-status',expect.anything()],[root,expect.anything()]])
  })

  it('never displays an opening summary from another Run or from an authority-bearing response', async () => {
    const network = vi.fn((route:string) => route === root + '/opening-status'
      ? json({schema_version:'gen2_managed_tour_opening.v1',run_id:run,branch_id:'foreign',
        season_index:1,week:52,saved_head_revision_id:'foreign-head',pending_draft_entries:0},hash('1'))
      : json(view(2),'ordinary-view-position'))
    vi.stubGlobal('fetch',network)
    page(undefined,undefined,profile,true)
    expect(await screen.findByText('S1 · W2 · Saved')).toBeInTheDocument()
    expect(screen.queryByText('foreign-head')).not.toBeInTheDocument()
    expect(screen.queryByText('Verifying history and available actions…')).not.toBeInTheDocument()
  })

  it('scopes calendar conflict display to Play slot, without proposing or reserving players', async () => {
    const current = view(4)
    const a = {edition_id:'campaign-a',label:'Edition A',entry_count:2,adoption_schema:'native_qmain_adoption.v2',
      qualification_week:4,main_week:4}
    const b = {...a,edition_id:'campaign-b',label:'Edition B'}
    const campaign:TourProfile = {...profile,edition_id:a.edition_id,
      campaign:[{template:'same-week-standard.v1',review_week:2,season_index:0,editions:[a,b]}]}
    const match = (edition_id:string,match_id:string) => ({edition_id,match_id,player_a_id:'alex',player_b_id:'bo'})
    const next_slot = {number:1,remaining:2,matches:[match(a.edition_id,'match-a'),match(b.edition_id,'match-b')],
      conflicts:[{player_id:'alex',match_ids:['match-a','match-b']}],
      blockers:['another-slot-review-required']}
    const network = vi.fn(() => json({...current,next_slot},'opening-position'))
    vi.stubGlobal('fetch',network)
    page(undefined,undefined,campaign)
    expect(await screen.findByRole('button',{name:'Review: Play slot'})).toBeDisabled()
    expect(screen.getByRole('list',{name:'Slot conflicts'})).toHaveTextContent('Alex: match-a, match-b')
    expect(screen.getByRole('list',{name:'This slot is blocked by'})).toHaveTextContent('another-slot-review-required')
    expect(screen.getByText('Edition A: Alex : Bo')).toBeInTheDocument()
    expect(screen.queryAllByRole('checkbox')).toHaveLength(0)
    expect(network.mock.calls).toHaveLength(1)
  })

  it('excludes the paired signed draw entrants even when the ordinary submissions list is empty', async () => {
    const current = view()
    const a = {edition_id:'campaign-a',label:'Edition A',entry_count:2,adoption_schema:'native_qmain_adoption.v2',
      qualification_week:4,main_week:4}
    const b = {...a,edition_id:'campaign-b',label:'Edition B'}
    const campaign:TourProfile = {...profile,edition_id:a.edition_id,
      campaign:[{template:'same-week-standard.v1',review_week:2,season_index:0,editions:[a,b]}]}
    const existing = {edition:{edition_id:a.edition_id,name:a.label}, submissions:[], draw:null,
      canonical_binding:{draw_input:{direct_main_player_ids:['alex'],qualification_player_ids:['bo']},
        schedule:{qualification:[1],main:[2]}}}
    vi.stubGlobal('fetch',vi.fn(() => json({...current,state:{...current.state,editions:[existing]}}, 'opening-position')))
    page(undefined,undefined,campaign)
    await userEvent.selectOptions(await screen.findByRole('combobox',{name:'Selected Edition'}), b.edition_id)
    expect(await screen.findByText('0 / 2')).toBeInTheDocument()
    expect(screen.queryAllByRole('checkbox')).toHaveLength(0)
    expect(screen.getByRole('button',{name:'Review: Adopt ranked field and draw'})).toBeDisabled()
  })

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

  it('decides a complete group tie only with an explicit order, a reason and a review', async () => {
    const finals = 'FAX-V03-WTF'
    const tie_case = {schema_version:'tournament_group_standings_tie_case.v1',group_index:2,player_ids:['alex','bo','retired'],
      reason:'automatic_tie_breaks_exhausted',source_match_results:[['m1',hash('7')]]}
    const base = view(4,true,'saved-groups')
    const waiting = {...base,groups:{[finals]:{standings:null,tie_case,bracket:null}},
      next_slot:{number:7,remaining:1,matches:[],blockers:['group_tie_resolution_required:' + finals]},
      state:{...base.state,editions:[{edition:{edition_id:finals,name:'World Tour Finals'},submissions:[],draw:null,
        tournament_fingerprint:null,result_confirmed:false}]}}
    const order = ['bo','retired','alex'], reason = 'Reviewed by the tournament director'
    let current: unknown = waiting
    let intent: unknown
    vi.stubGlobal('fetch',vi.fn((route:string, init?:RequestInit) => {
      if (route === root) return json(current,'tour-position')
      const payload = JSON.parse(String(init?.body))
      if (route.endsWith('/preview')) {
        intent = payload
        expect(payload).toMatchObject({action:'resolve-group-tie',edition_id:finals,audit_reason:reason,
          data:{case:tie_case,ordered_player_ids:order}})
        return json({schema_version:'calendar_tour_command_preview.v1',run_id:run,branch_id:branch,
          command:payload,preview_fingerprint:hash('3'),impact:{}},'tour-position')
      }
      expect(route).toBe(root + '/execute')
      expect(payload).toEqual({command:intent,expected_preview_fingerprint:hash('3'),explicit_confirmation:true})
      current = {...waiting,saved:false,draft_version:1,next_slot:null,groups:{[finals]:{tie_case:null,bracket:null,
        standings:{groups:[],admin_tie_resolutions:[{case:tie_case,ordered_player_ids:order,admin_reason:reason}]}}}}
      return json({},'draft-position',201)
    }))
    page()
    const user = userEvent.setup()
    const submit = await screen.findByRole('button',{name:'Review the tie decision'})
    expect(screen.getByRole('group',{name:'Complete tie: World Tour Finals, group 2'})).toBeInTheDocument()
    expect(screen.getByRole('button',{name:'Review: Play slot'})).toBeDisabled()
    for (const [index,id] of order.entries()) {
      const place = screen.getByLabelText(`Tied player ${index + 1}`)
      expect(place).toHaveValue('')
      expect(submit).toBeDisabled()
      await user.selectOptions(place,id)
    }
    expect(submit).toBeDisabled()
    await user.type(screen.getByLabelText('Reason for the decision'),reason)
    await user.click(submit)
    expect((await screen.findByRole('list',{name:'Decided order'})).textContent).toBe('BoRetiredAlex')
    await user.click(screen.getByRole('button',{name:'Execute tournament command'}))
    expect(await screen.findByRole('list',{name:'Decided group ties: World Tour Finals'}))
      .toHaveTextContent(`Group 2: Bo, Retired, Alex. Reason: ${reason}`)
    expect(screen.queryByRole('button',{name:'Review the tie decision'})).not.toBeInTheDocument()
  })

  it('asks to save the played matches before a group tie can be decided', async () => {
    const tie_case = {group_index:1,player_ids:['alex','bo'],reason:'automatic_tie_breaks_exhausted',source_match_results:[['m1',hash('7')]]}
    vi.stubGlobal('fetch',vi.fn(() => json({...view(4,false,'saved-opening',1),
      groups:{finals:{standings:null,tie_case,bracket:null}}},'tour-position')))
    page()
    expect(await screen.findByText('Save the played matches before deciding.')).toBeInTheDocument()
    const user = userEvent.setup()
    await user.selectOptions(screen.getByLabelText('Tied player 1'),'alex')
    await user.selectOptions(screen.getByLabelText('Tied player 2'),'bo')
    await user.type(screen.getByLabelText('Reason for the decision'),'Reviewed')
    expect(screen.getByRole('button',{name:'Review the tie decision'})).toBeDisabled()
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
    const row = {revision_id:'saved-opening', root:hash('5'), revision_branch_id:branch, sporting_branch_id:branch, sequence:1,
      kind:'g2_l5_creation', parent_revision_id:null, parent_root:null, is_shared_revision:false, is_branch_head:true}
    const network = vi.fn((route:string, init?:RequestInit) => {
      expect(init?.method).toBe('GET')
      if (route === root) return json(view(), 'opening-position')
      if (route === root + '/saved-revisions?limit=50') return json({
        schema_version:'gen2_saved_history.v1',run_id:run,sporting_branch_id:branch,branch_id:branch,saved_head_revision_id:'saved-opening',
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

const restoreEarlier = {revision_id:'saved-earlier', root:hash('6'), revision_branch_id:branch, sporting_branch_id:branch, sequence:1,
  kind:'g2_l5_creation', parent_revision_id:null, parent_root:null, is_shared_revision:false, is_branch_head:false}
const restoreOldHead = {revision_id:'saved-before-restore', root:hash('7'), revision_branch_id:branch, sporting_branch_id:branch, sequence:2,
  kind:'branch_saved_revision', parent_revision_id:restoreEarlier.revision_id, parent_root:restoreEarlier.root, is_shared_revision:false, is_branch_head:true}
const restoreNewHead = {revision_id:'gen2-restore-example', root:hash('9'), revision_branch_id:branch, sporting_branch_id:branch, sequence:3,
  kind:'branch_restore_saved_revision', parent_revision_id:restoreOldHead.revision_id, parent_root:restoreOldHead.root, is_shared_revision:false, is_branch_head:true}
const restoreEarlierPath = root + '/saved-revisions/' + restoreEarlier.revision_id
const restoreProof = {expected_head_revision_id:restoreOldHead.revision_id, expected_head_root:restoreOldHead.root,
  expected_draft_version:0, expected_target_root:restoreEarlier.root, expected_review_fingerprint:hash('8')}
const restoreTarget = {revision_id:restoreEarlier.revision_id, root:restoreEarlier.root, sequence:restoreEarlier.sequence,
  week:{calendar:clock, season_index:0, week:2}, checkpoint_fingerprint:hash('1'), tour_fingerprint:hash('2')}

function restoreNetwork(reason?:'dirty'|'target'|'snapshot'|'conflict'|'lineage') {
  let committed = false
  return vi.fn((route:string, init?:RequestInit) => {
    const snapshot = committed ? 'restored-position' : 'before-restore-position'
    if (route === root) return json(committed ? view(2,true,restoreNewHead.revision_id,0,hash('2'))
      : view(5,reason !== 'dirty',restoreOldHead.revision_id,reason === 'dirty' ? 1 : 0,hash('a')), snapshot)
    if (route === root + '/saved-revisions?limit=50') {
      const history = committed ? [restoreEarlier,{...restoreOldHead,is_branch_head:false,root:reason === 'lineage' ? hash('f') : restoreOldHead.root},restoreNewHead]
        : [restoreEarlier,restoreOldHead]
      return json({schema_version:'gen2_saved_history.v1',run_id:run,sporting_branch_id:branch,branch_id:branch,
        saved_head_revision_id:history[history.length - 1].revision_id,head_root:history[history.length - 1].root,
        total_count:history.length,saved_revisions:history,next_before_revision_id:null}, snapshot)
    }
    if (route === restoreEarlierPath) return json({schema_version:'gen2_saved_history_detail.v1',run_id:run,branch_id:branch,
      ...restoreEarlier, week:restoreTarget.week}, snapshot)
    if (route === restoreEarlierPath + '/restore-preflight') {
      expect(init?.method).toBe('GET')
      return json({schema_version:'gen2_saved_restore_preflight.v1',run_id:run,branch_id:branch,can_restore:true,
        target_saved_revision:reason === 'target' ? {...restoreTarget, week:{...restoreTarget.week,week:3}} : restoreTarget,
        review:restoreProof}, reason === 'snapshot' ? 'foreign-position' : snapshot)
    }
    expect(route).toBe(restoreEarlierPath + '/restore')
    expect(init?.method).toBe('POST')
    expect(new Headers(init?.headers).get('X-Gen2-Managed-Snapshot')).toBe('before-restore-position')
    expect(JSON.parse(String(init?.body))).toEqual({...restoreProof,explicit_confirmation:true})
    if (reason === 'conflict') return json({detail:'Refresh the current Saved/Draft position'},undefined,409)
    committed = true
    return json({schema_version:'gen2_saved_restore_receipt.v1',run_id:run,branch_id:branch,target_saved_revision:restoreTarget,
      recovery_authority:{kind:'authenticated_saved_parent',revision_id:restoreOldHead.revision_id,root:restoreOldHead.root},
      saved_revision:{...restoreNewHead,run_id:run,branch_id:branch,parent_root:restoreOldHead.root,
        content_hash:restoreNewHead.root,content_hash_algorithm:'g2.l5'},
      working_draft:{status:'clean',change_count:0,draft_version:0,base_saved_revision_id:restoreNewHead.revision_id}},'restored-position',201)
  })
}

describe('reviewed managed Tour Restore', () => {
  beforeEach(() => {
    localStorage.clear()
    localStorage.setItem('squash-engine-language-v1', 'en')
  })
  afterEach(() => {cleanup(); vi.unstubAllGlobals()})

  it.each(['valid','head','parent','owner','sequence','count','cursor','detail'])(
    'checks the Saved lineage across the page boundary (%s)', async scenario => {
      const network = vi.fn((route:string, init?:RequestInit) => {
        expect(init?.method).toBe('GET')
        if (route === root) return json(view(5,true,restoreOldHead.revision_id),'position')
        const base = {schema_version:'gen2_saved_history.v1',run_id:run,branch_id:branch,sporting_branch_id:branch,
          saved_head_revision_id:restoreOldHead.revision_id,head_root:restoreOldHead.root,total_count:scenario === 'count' ? 3 : 2}
        if (route === root + '/saved-revisions?limit=50') return json({...base,
          saved_revisions:[{...restoreOldHead,sequence:scenario === 'sequence' ? 3 : 2}],
          next_before_revision_id:restoreOldHead.revision_id})
        if (route === restoreEarlierPath) return json({schema_version:'gen2_saved_history_detail.v1',
          run_id:run,branch_id:branch,...restoreEarlier,sequence:scenario === 'detail' ? 2 : 1,week:restoreTarget.week})
        expect(route).toBe(root + '/saved-revisions?limit=50&before_revision_id=' + restoreOldHead.revision_id)
        return json({...base,head_root:scenario === 'head' ? hash('f') : base.head_root,
          saved_revisions:[{...restoreEarlier,root:scenario === 'parent' ? hash('f') : restoreEarlier.root,
            sporting_branch_id:scenario === 'owner' ? 'foreign' : branch}],
          next_before_revision_id:scenario === 'cursor' ? restoreEarlier.revision_id : null})
      })
      vi.stubGlobal('fetch',network)
      page()
      const user = userEvent.setup()
      await user.click(await screen.findByRole('button',{name:'Load Saved revisions'}))
      await user.click(await screen.findByRole('button',{name:'Load earlier revisions'}))
      if (scenario === 'valid' || scenario === 'detail') {
        await user.click(await screen.findByRole('button',{name:restoreEarlier.revision_id}))
      }
      if (scenario === 'valid') {
        expect(await screen.findByRole('button',{name:'Review Restore'})).toBeInTheDocument()
      } else {
        expect(await screen.findByRole('alert')).toHaveTextContent(/Saved history|verified lineage/)
        expect(screen.queryByRole('button',{name:'Review Restore'})).not.toBeInTheDocument()
        if (scenario !== 'detail') expect(screen.queryByRole('button',{name:restoreOldHead.revision_id})).not.toBeInTheDocument()
      }
      expect(network.mock.calls.every(([,init]) => init?.method === 'GET')).toBe(true)
    })

  it.each(['g2_l5_creation','g2_l5_compact_snapshot_base'])(
    'allows a different sporting owner at a shortened root only for a compact snapshot (%s)', async kind => {
      const row = {...restoreEarlier,kind,is_branch_head:true,sporting_branch_id:'original'}
      const network = vi.fn((route:string, init?:RequestInit) => {
        expect(init?.method).toBe('GET')
        if (route === root) return json(view(2,true,row.revision_id),'position')
        expect(route).toBe(root + '/saved-revisions?limit=50')
        return json({schema_version:'gen2_saved_history.v1',run_id:run,branch_id:branch,sporting_branch_id:'original',
          saved_head_revision_id:row.revision_id,head_root:row.root,total_count:1,saved_revisions:[row],next_before_revision_id:null})
      })
      vi.stubGlobal('fetch',network)
      page()
      await userEvent.setup().click(await screen.findByRole('button',{name:'Load Saved revisions'}))
      if (kind === 'g2_l5_creation') {
        expect(await screen.findByRole('alert')).toHaveTextContent('Saved history row is invalid')
      } else {
        expect(await screen.findByRole('button',{name:row.revision_id})).toBeInTheDocument()
      }
    })

  async function pickEarlier() {
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button',{name:'Load Saved revisions'}))
    await user.click(await screen.findByRole('button',{name:restoreEarlier.revision_id}))
    return {user, prepare:await screen.findByRole('button',{name:'Review Restore'})}
  }

  it('only writes after the explicit Restore confirmation, then reads the new and preserved former HEAD', async () => {
    const network = restoreNetwork()
    vi.stubGlobal('fetch',network)
    page()
    const {user,prepare} = await pickEarlier()
    expect(network.mock.calls.every(([,init]) => init?.method === 'GET')).toBe(true)
    await user.click(prepare)
    expect(await screen.findByRole('heading',{name:'Restore review'})).toBeInTheDocument()
    expect(screen.getByText('Current Saved revision', {exact:false})).toHaveTextContent(restoreOldHead.revision_id)
    expect(screen.getByText('Target Saved revision', {exact:false})).toHaveTextContent(restoreEarlier.revision_id)
    expect(screen.getByRole('button',{name:'Review: Advance week'})).toBeDisabled()
    await user.click(screen.getByRole('button',{name:'Cancel Restore'}))
    expect(screen.queryByRole('button',{name:'Confirm Restore of this Branch'})).not.toBeInTheDocument()
    expect(network.mock.calls.every(([,init]) => init?.method === 'GET')).toBe(true)
    await user.click(prepare)
    await user.click(await screen.findByRole('button',{name:'Confirm Restore of this Branch'}))
    expect(await screen.findByRole('heading',{name:'S1 · W2 · Saved'})).toBeInTheDocument()
    expect(screen.getByText('Restore created a new Saved revision. The previous history is preserved.')).toBeInTheDocument()
    expect(screen.getByText(restoreNewHead.revision_id)).toBeInTheDocument()
    expect(network.mock.calls.filter(([,init]) => init?.method === 'POST').map(([route]) => route))
      .toEqual([restoreEarlierPath + '/restore'])
    await user.click(screen.getByRole('button',{name:'Load Saved revisions'}))
    expect(await screen.findByRole('button',{name:restoreOldHead.revision_id})).toBeInTheDocument()
  })

  it('never sends Restore for a dirty draft or when merely viewing a revision', async () => {
    const network = restoreNetwork('dirty')
    vi.stubGlobal('fetch',network)
    page()
    const {prepare} = await pickEarlier()
    expect(prepare).toBeDisabled()
    expect(screen.getByText('Save your Working Draft before Restore.')).toBeInTheDocument()
    expect(network.mock.calls.map(([route]) => route)).not.toContain(restoreEarlierPath + '/restore-preflight')
  })

  it.each(['snapshot','target'] as const)('rejects a Restore preview if its %s differs', async reason => {
    const network = restoreNetwork(reason)
    vi.stubGlobal('fetch',network)
    page()
    const {user,prepare} = await pickEarlier()
    await user.click(prepare)
    expect(await screen.findByRole('alert')).toHaveTextContent('Restore')
    expect(screen.queryByRole('button',{name:'Confirm Restore of this Branch'})).not.toBeInTheDocument()
    expect(network.mock.calls.every(([,init]) => init?.method === 'GET')).toBe(true)
  })

  it.each(['conflict','lineage'] as const)('does not present a successful Restore for %s or retry the POST', async reason => {
    const network = restoreNetwork(reason)
    vi.stubGlobal('fetch',network)
    page()
    const {user,prepare} = await pickEarlier()
    await user.click(prepare)
    await user.click(await screen.findByRole('button',{name:'Confirm Restore of this Branch'}))
    expect(await screen.findByText('Reload actual state before any retry.')).toBeInTheDocument()
    expect(screen.queryByRole('button',{name:'Confirm Restore of this Branch'})).not.toBeInTheDocument()
    expect(network.mock.calls.filter(([,init]) => init?.method === 'POST')).toHaveLength(1)
    expect(screen.queryByText(/Restore created a new Saved/)).not.toBeInTheDocument()
  })
})

describe('reviewed native graphical Fork', () => {
  const parentPosition = 'parent-saved-position'
  const forkId = 'fork-authenticated'
  const child = {branch_id:forkId,display_name:'Timeline 2',parent_branch_id:branch,
    from_revision_id:restoreEarlier.revision_id,saved_head_revision_id:'new-fork-saved'}
  const childRoute = `/admin/gen2/runs/${run}/branches/${forkId}/calendar-tour`
  const directory: ManagedBranchDirectory = {run_id:run,primary_branch_id:branch,branches:[{
    branch_id:branch,display_name:'Timeline 1',parent_branch_id:null,from_revision_id:null,
    saved_head_revision_id:restoreOldHead.revision_id,
  }]}
  const allBranches = {...directory, branches:[...directory.branches,child]}
  const parentHistory = [restoreEarlier,restoreOldHead]
  const childHead = {revision_id:child.saved_head_revision_id,root:hash('e'),revision_branch_id:forkId,sporting_branch_id:branch,sequence:1,
    kind:'g2_ledger_fork',parent_revision_id:restoreEarlier.revision_id,parent_root:restoreEarlier.root,is_shared_revision:false,is_branch_head:true}
  function history(rows: typeof parentHistory, pointer: string) {
    return {schema_version:'gen2_saved_history.v1',run_id:run,sporting_branch_id:branch,branch_id:pointer,
      saved_head_revision_id:rows[rows.length-1].revision_id,head_root:rows[rows.length-1].root,total_count:rows.length,
      saved_revisions:rows,next_before_revision_id:null}
  }
  function network(reason?:'dirty'|'foreign-preview'|'wrong-target'|'changed-source'|'bad-parent'|'conflict') {
    let intent: unknown, childInspected = false
    return vi.fn((route: string, init?:RequestInit) => {
      switch (route) {
        case root: return json(view(5,reason !== 'dirty',restoreOldHead.revision_id,reason === 'dirty' ? 1 : 0),
          childInspected ? 'source-reopened-snapshot' : parentPosition)
        case root + '/preview':
          expect(new Headers(init?.headers).get('X-Gen2-Managed-Snapshot')).toBe('source-reopened-snapshot')
          return json({schema_version:'calendar_tour_command_preview.v1',run_id:run,branch_id:branch,
            command:JSON.parse(String(init?.body)),preview_fingerprint:hash('d'),impact:{}},'source-reopened-snapshot')
        case root + '/saved-revisions?limit=50': return json(history(parentHistory,branch),parentPosition)
        case restoreEarlierPath: return json({schema_version:'gen2_saved_history_detail.v1',run_id:run,branch_id:branch,
          ...restoreEarlier,week:restoreTarget.week},parentPosition)
        case root + '/fork/preview':
          intent = JSON.parse(String(init?.body))
          expect(intent).toMatchObject({display_name:child.display_name,target_revision_id:restoreEarlier.revision_id})
          expect(new Headers(init?.headers).get('X-Gen2-Managed-Snapshot')).toBe(parentPosition)
          return json({schema_version:'gen2_managed_fork_preview.v1',run_id:run,branch_id:branch,command:intent,
            new_branch_id:forkId,target_saved_revision:reason === 'wrong-target' ? {...restoreTarget,root:hash('9')} : restoreTarget,
            preview_fingerprint:hash('a')},reason === 'foreign-preview' ? 'foreign' : parentPosition)
        case root + '/fork/execute':
          expect(new Headers(init?.headers).get('X-Gen2-Managed-Snapshot')).toBe(parentPosition)
          expect(JSON.parse(String(init?.body))).toEqual({command:intent,expected_preview_fingerprint:hash('a'),explicit_confirmation:true})
          if (reason === 'conflict') return json({detail:'The current Saved/Draft position changed'},undefined,409)
          return json({schema_version:'gen2_managed_fork_receipt.v1',run_id:run,branch_id:forkId,revision_id:childHead.revision_id,
            root:childHead.root},parentPosition,201)
        case `/admin/gen2/runs/${run}/branches`: return json(reason === 'changed-source'
          ? {...allBranches,branches:[{...directory.branches[0],saved_head_revision_id:'moved'},child]} : allBranches)
        case childRoute:
          childInspected = true
          return json({...view(2,true,childHead.revision_id),branch_id:forkId},'child-position')
        case childRoute + '/saved-revisions?limit=50': return json(history([
          {...restoreEarlier,is_shared_revision:true,root:reason === 'bad-parent' ? hash('f') : restoreEarlier.root},childHead,
        ],forkId),'child-position')
        default: throw new Error('Unexpected request ' + route)
      }
    })
  }
  beforeEach(() => {
    localStorage.clear()
    localStorage.setItem('squash-engine-language-v1','en')
  })
  afterEach(() => {cleanup(); vi.unstubAllGlobals()})

  async function pick() {
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button',{name:'Load Saved revisions'}))
    await user.click(await screen.findByRole('button',{name:restoreEarlier.revision_id}))
    return {user,choose:await screen.findByRole('button',{name:'Prepare a Fork from this revision'})}
  }

  it('proposes the first unused Timeline name and publishes only a confirmed authenticated Fork link', async () => {
    const api = network(), changed = vi.fn()
    vi.stubGlobal('fetch',api)
    page(directory,changed)
    const {user,choose} = await pick()
    await user.click(choose)
    const name = screen.getByLabelText('New Branch name')
    expect(name).toHaveValue('Timeline 2')
    expect(screen.getByRole('button',{name:'Review Restore'})).toBeDisabled()
    expect(screen.getByRole('button',{name:'Review: Advance week'})).toBeDisabled()
    await user.clear(name)
    await user.type(name,'Timeline 1')
    expect(screen.getByRole('button',{name:'Review Fork'})).toBeDisabled()
    expect(api.mock.calls.every(([,init]) => init?.method === 'GET')).toBe(true)
    await user.click(screen.getByRole('button',{name:'Cancel Fork'}))
    expect(api.mock.calls.every(([,init]) => init?.method === 'GET')).toBe(true)
    await user.click(choose)
    await user.click(screen.getByRole('button',{name:'Review Fork'}))
    const confirm = await screen.findByRole('button',{name:'Confirm Fork'})
    expect(api.mock.calls.filter(([,init]) => init?.method === 'POST').map(([route]) => route)).toEqual([root + '/fork/preview'])
    expect(screen.queryByRole('link',{name:'Open newly created Branch'})).not.toBeInTheDocument()
    await user.click(confirm)
    expect(await screen.findByRole('link',{name:'Open newly created Branch'})).toHaveAttribute('href',`/admin/gen2/${run}/${forkId}`)
    expect(await screen.findByRole('heading',{name:'S1 · W5 · Saved'})).toBeInTheDocument()
    expect(changed).toHaveBeenCalledWith(allBranches)
    expect(api.mock.calls.filter(([,init]) => init?.method === 'POST').map(([route]) => route))
      .toEqual([root + '/fork/preview',root + '/fork/execute'])
    await user.click(screen.getByRole('button',{name:'Review: Advance week'}))
    expect(await screen.findByRole('button',{name:'Execute tournament command'})).toBeInTheDocument()
  })

  it('never sends a Fork preview for a dirty draft', async () => {
    const api = network('dirty')
    vi.stubGlobal('fetch',api)
    page(directory)
    const {choose} = await pick()
    expect(choose).toBeDisabled()
    expect(api.mock.calls.every(([,init]) => init?.method === 'GET')).toBe(true)
  })

  it.each(['foreign-preview','wrong-target'] as const)('rejects a %s before confirmation is available', async reason => {
    const api = network(reason)
    vi.stubGlobal('fetch',api)
    page(directory)
    const {user,choose} = await pick()
    await user.click(choose)
    await user.click(screen.getByRole('button',{name:'Review Fork'}))
    expect(await screen.findByRole('alert')).toHaveTextContent('Fork preview does not match')
    expect(screen.queryByRole('button',{name:'Confirm Fork'})).not.toBeInTheDocument()
  })

  it.each(['changed-source','bad-parent','conflict'] as const)('does not open a new Branch or blindly retry after %s', async reason => {
    const api = network(reason), changed = vi.fn()
    vi.stubGlobal('fetch',api)
    page(directory,changed)
    const {user,choose} = await pick()
    await user.click(choose)
    await user.click(screen.getByRole('button',{name:'Review Fork'}))
    await user.click(await screen.findByRole('button',{name:'Confirm Fork'}))
    expect(await screen.findByText(/Fork is unconfirmed/)).toBeInTheDocument()
    expect(screen.queryByRole('link',{name:'Open newly created Branch'})).not.toBeInTheDocument()
    expect(changed).not.toHaveBeenCalled()
    expect(api.mock.calls.filter(([route]) => route.endsWith('/fork/execute'))).toHaveLength(1)
  })
})
