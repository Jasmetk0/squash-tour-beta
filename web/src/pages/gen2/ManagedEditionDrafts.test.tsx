import {cleanup, render, screen, within} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {afterEach, beforeEach, expect, it, vi} from 'vitest'

import type {ManagedTour} from '../../api/gen2ManagedTour'
import {LanguageProvider} from '../../i18n/LanguageContext'
import {ManagedEditionDrafts} from './ManagedEditionDrafts'

const h = (letter: string) => letter.repeat(64)
const position = {run_id:'run-private',branch_id:'branch-private',expected_head:'head-a',
  expected_head_root:h('1'),expected_draft_count:0,expected_drafts_digest:h('2')}
const tour = (snapshot = 'head-a-token', head = 'head-a'): ManagedTour => ({
  snapshot,view:{run_id:'run-private',branch_id:'branch-private',saved_head_revision_id:head,
   draft_version:0,checkpoint_fingerprint:h('3'),tour_fingerprint:h('4'),saved:true,sporting_saved:true,
   schema_version:'calendar_tour_inspection.v1',can_initialize:false,players:[],transition_blockers:[],
   season_transition_blockers:[],saved_completed_seasons:[],edition_evidence:{},state:{
     week:{season_index:0,week:1,calendar:{schema_version:'run_calendar.v1',start_year:2030,weeks_per_year:52,
       season_start_year_week:1,season_count:2}},editions:[],rankings:[],transitions:[],
  }},
})
const stalled = {
  draft:{edition_id:'synthetic-attention',name:'Private cup',ranking_status:'ranked',week:null,
    announcement_week:null,geometry:null,seed:null,qualification_slots:null,main_slots:null,
    point_table:{},prize_money_table:{},prize_money_currency:null,source_package_id:null},
  lifecycle:'draft',public_stage:'hidden',
  findings:[
    {code:'weeks',field:'week',classification:'required_parameter',severity:'critical',
      blocks:['schedule','announce','entries','draw','simulate'],reason:'The play week is required.',repair:'Choose a play week.'},
    {code:'seed',field:'seed',classification:'required_parameter',severity:'critical',
      blocks:['draw','simulate'],reason:'The seed ensures replay.',repair:'Add the approved seed.'},
    {code:'money',field:'prize_money_table',classification:'optional_unknown',severity:'information',
      blocks:[],reason:'The prize is unknown.',repair:'It can be left unknown.'},
  ],
  blocked_operations:['schedule','announce','entries','draw','simulate'],
}
const another = {...stalled,draft:{...stalled.draft,edition_id:'synthetic-neighbor',name:'Another cup'}}
function json(value: unknown, token = 'head-a-token') {
  return new Response(JSON.stringify(value), {headers:{'Content-Type':'application/json','X-Gen2-Managed-Snapshot':token}})
}
function element(current = tour()) {
  return <LanguageProvider><ManagedEditionDrafts tour={current} locked={false} onPosition={vi.fn()} /></LanguageProvider>
}
beforeEach(() => {
  localStorage.clear()
  localStorage.setItem('squash-engine-language-v1','en')
})
afterEach(() => {cleanup(); vi.unstubAllGlobals()})

it('derives only the selected operation, distinguishes persisted and working drafts, and focuses the exact repair without writing', async () => {
  const net = vi.fn(() => json({position,saved:[stalled],working:[stalled,another]}))
  vi.stubGlobal('fetch',net)
  render(element())
  const user = userEvent.setup()
  await user.click(screen.getByRole('button',{name:'Open internal Edition Drafts'}))
  const attention = await screen.findByRole('region',{name:'Edition Draft attention'})
  expect(within(attention).getByRole('heading',{name:'Private cup · Saved'})).toBeInTheDocument()
  expect(within(attention).getByRole('heading',{name:'Another cup · Working Draft'})).toBeInTheDocument()
  expect(within(attention).getAllByText('The prize is unknown.')).toHaveLength(2)
  expect(within(attention).queryByRole('button',{name:/Repair prize_money_table/})).not.toBeInTheDocument()
  await user.click(within(attention).getByRole('button',{name:'Fill in prize_money_table · Another cup'}))
  expect(screen.getByLabelText('Prize money currency')).toHaveFocus()
  expect(screen.getByLabelText('Draft identifier')).toHaveValue('synthetic-neighbor')
  expect(net).toHaveBeenCalledOnce()
  const operation = within(attention).getByLabelText('Affected operation')
  await user.selectOptions(operation,'announce')
  expect(within(attention).queryByText('The seed ensures replay.')).not.toBeInTheDocument()
  expect(within(attention).queryByText('The prize is unknown.')).not.toBeInTheDocument()
  await user.selectOptions(operation,'simulate')
  const target = within(attention).getByRole('button',{name:'Repair seed · Another cup'})
  await user.click(target)
  expect(screen.getByLabelText('Seed')).toHaveFocus()
  expect(screen.getByLabelText('Draft identifier')).toHaveValue('synthetic-neighbor')
  expect(screen.getByLabelText('Draft name')).toHaveValue('Another cup')
  expect(net).toHaveBeenCalledOnce()
  expect(net.mock.calls[0]).toEqual(['/admin/gen2/runs/run-private/branches/branch-private/calendar-tour/edition-drafts',
    expect.objectContaining({method:'GET',credentials:'same-origin'})])
})

it('can start a deferred Edition without a write and ranks blockers ahead of optional unknowns', async () => {
  const critical = {...stalled, findings:[...stalled.findings].reverse()}
  const optional = {...another, findings:another.findings.filter(f => f.classification === 'optional_unknown'),
    blocked_operations:[]}
  const net = vi.fn(() => json({position,saved:[optional,critical],working:[optional,critical]}))
  vi.stubGlobal('fetch',net)
  render(element())
  await userEvent.setup().click(screen.getByRole('button',{name:'Set up an Edition later'}))
  const attention = await screen.findByRole('region',{name:'Edition Draft attention'})
  expect(screen.getByLabelText('Draft name')).toHaveFocus()
  const headings = within(attention).getAllByRole('heading',{level:5})
  expect(headings.map(row => row.textContent)).toEqual(['Private cup · Saved','Another cup · Saved'])
  expect(within(attention).getAllByRole('listitem')[0]).toHaveTextContent('Required input')
  expect(net).toHaveBeenCalledOnce()
  expect(net.mock.calls[0]).toEqual([expect.any(String),expect.objectContaining({method:'GET'})])
})

it('never shows stale findings after exact Saved position changes, or accepts a different branch payload', async () => {
  let serve = true
  const net = vi.fn(() => serve ? json({position,saved:[stalled],working:[stalled]})
    : json({position:{...position,expected_head:'head-b',branch_id:'branch-other'},saved:[another],working:[another]},'head-b-token'))
  vi.stubGlobal('fetch',net)
  const {rerender} = render(element())
  const user = userEvent.setup()
  await user.click(screen.getByRole('button',{name:'Open internal Edition Drafts'}))
  expect(await screen.findByRole('heading',{name:'Private cup · Saved'})).toBeInTheDocument()
  serve = false
  rerender(element(tour('head-b-token','head-b')))
  expect(screen.queryByText('Private cup')).not.toBeInTheDocument()
  expect(await screen.findByRole('alert')).toHaveTextContent('Refresh the exact Run and Saved/Draft position first')
  expect(screen.queryByText('Another cup')).not.toBeInTheDocument()
  expect(net).toHaveBeenCalledTimes(2)
})

it('rejects a response claiming operations inconsistent with its exact findings', async () => {
  const malformed = {...stalled,blocked_operations:['announce']}
  vi.stubGlobal('fetch',vi.fn(() => json({position,saved:[],working:[malformed]})))
  render(element())
  const user = userEvent.setup()
  await user.click(screen.getByRole('button',{name:'Open internal Edition Drafts'}))
  expect(await screen.findByRole('alert')).toHaveTextContent('Edition Draft operation scopes are inconsistent')
  expect(screen.queryByRole('region',{name:'Edition Draft attention'})).not.toBeInTheDocument()
})

const reviewedSource = {
  ...stalled.draft, name:'Reviewed cup', source_package_id:'generated-exact-source', seed:891,
  week:{...tour().view.state!.week,week:4},announcement_week:{...tour().view.state!.week,week:3},
  geometry:{main_entrants:8,qualification_entrants:4,qualifier_spots:2,main_seed_count:null},
  qualification_slots:[1],main_slots:[2,3,4],point_table:{champion:100,finalist:60},
}
const schedulable = {...stalled,draft:reviewedSource,findings:[],blocked_operations:[]}
const promotion = {state:'ready_to_schedule',source_fingerprint:h('5'),draft_digest:h('6'),draft:reviewedSource,
  entry_count:10,adoption_schema:'native_qmain_adoption.v2'}

it.each([false,true])('validates exact Schedule proof before offering confirmation (changed dates: %s)', async wrong => {
  const net = vi.fn((url: string, init?: RequestInit) => {
    if (url.endsWith('/edition-drafts')) return json({position,saved:[schedulable],working:[schedulable],promotion})
    if (url.endsWith('/preview')) {
      const command = JSON.parse(String(init?.body))
      expect(command.data).toEqual({schema_version:'native_edition_draft_promotion.v1',edition_id:reviewedSource.edition_id,
        expected_draft_digest:h('6'),source_fingerprint:h('5')})
      expect(command.expected_saved_head).toBe('head-a')
      expect(new Headers(init?.headers).get('X-Gen2-Managed-Snapshot')).toBe('head-a-token')
      return json({schema_version:'calendar_tour_command_preview.v1',run_id:position.run_id,branch_id:position.branch_id,
        command,preview_fingerprint:h('d'),impact:{scheduled_edition_id:reviewedSource.edition_id,
          scheduled_source_fingerprint:h('5'),scheduled_announcement_week:reviewedSource.announcement_week,
          scheduled_play_week:wrong ? {...reviewedSource.week,week:5} : reviewedSource.week,
          entries_open:false,draw_created:false,manual_save_required:true}})
    }
    throw Error('Unexpected request ' + url)
  })
  vi.stubGlobal('fetch',net)
  render(element())
  const user = userEvent.setup()
  await user.click(screen.getByRole('button',{name:'Open internal Edition Drafts'}))
  expect(screen.queryByRole('button',{name:'Confirm Edition schedule'})).not.toBeInTheDocument()
  await user.click(await screen.findByRole('button',{name:'Review Edition schedule'}))
  if (wrong) {
    expect(await screen.findByRole('alert')).toHaveTextContent('Schedule preview does not match')
    expect(screen.queryByRole('button',{name:'Confirm Edition schedule'})).not.toBeInTheDocument()
  } else {
    expect(await screen.findByRole('button',{name:'Confirm Edition schedule'})).toBeInTheDocument()
    expect(screen.getByText('Scheduling does not open entries or create a draw.')).toBeInTheDocument()
  }
  expect(net.mock.calls.filter(([url]) => url.endsWith('/execute'))).toHaveLength(0)
})

it('loads only the frozen source into the editable form without automatically saving or scheduling', async () => {
  const net = vi.fn((_url: string, _init?: RequestInit) => json({position,saved:[],working:[],
    promotion:{...promotion,state:'source_available',draft_digest:null}}))
  vi.stubGlobal('fetch',net)
  render(element())
  const user = userEvent.setup()
  await user.click(screen.getByRole('button',{name:'Open internal Edition Drafts'}))
  await user.click(await screen.findByRole('button',{name:'Load reviewed source into Draft'}))
  expect(screen.getByLabelText('Draft identifier')).toHaveValue(reviewedSource.edition_id)
  expect(screen.getByLabelText('Draft name')).toHaveValue(reviewedSource.name)
  expect(screen.getByLabelText('Announcement week')).toHaveValue(3)
  expect(screen.getByLabelText('Play week')).toHaveValue(4)
  expect(screen.queryByRole('button',{name:'Review Edition schedule'})).not.toBeInTheDocument()
  expect(net.mock.calls.every(([,init]) => init?.method === 'GET')).toBe(true)
})
