import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, it, vi } from 'vitest'

import type {TourView} from '../../api/calendarTour'
import {LanguageProvider} from '../../i18n/LanguageContext'
import {ManagedPastEntries} from './ManagedPastEntries'

const view = {run_id:'run',branch_id:'branch',saved_head_revision_id:'head-7',
  state:{week:{season_index:1,week:30}}} as unknown as TourView
// Newest first, as the server returns them.
const finished = Array.from({length:25},(_,i) => ({edition_id:'edition-' + (25-i),name:'Open ' + (25-i),season_index:1,
  week:25-i,main:120,qualification:30,draw_outcome:i === 3 ? 'insufficient_applications' : 'drawn'}))
const applicants = Array.from({length:150},(_,i) => ({player_id:'p' + i,display_name:i === 1 ? null : 'Player ' + i,
  origin:i < 120 ? 'main' : 'qualification',status:i === 0 ? 'provisional' : 'confirmed'}))
const scope = {run_id:'run',branch_id:'branch',saved_head_revision_id:'head-7'}
afterEach(() => {
  cleanup()
  localStorage.clear()
  vi.unstubAllGlobals()
})

function start(change:(value:Record<string,unknown>) => object = value => value, locked = false) {
  const network = vi.fn((path:string, init?:RequestInit) => {
    expect(init?.method ?? 'GET').toBe('GET')
    const url = new URL(path,'http://127.0.0.1')
    const base = '/admin/gen2/runs/run/branches/branch/calendar-tour/entry-lists'
    expect(url.searchParams.get('expected_revision_id')).toBe('head-7')
    let value:Record<string,unknown>
    if (url.pathname === base) {
      const selected = url.searchParams.get('season_index')
      const season = selected === null ? null : Number(selected)
      const rows = season === 0 ? [] : finished
      const before = url.searchParams.get('before_edition_id')
      const offset = before === null ? 0 : rows.findIndex(row => row.edition_id === before) + 1
      const editions = rows.slice(offset,offset + 20)
      value = {...scope,schema_version:'gen2_entry_lists.v1',season_index:season,total_count:rows.length,offset,editions,
        next_before_edition_id:offset + editions.length < rows.length ? editions[editions.length - 1].edition_id : null}
    } else {
      const edition = finished.find(row => url.pathname === base + '/' + row.edition_id)
      const offset = Number(url.searchParams.get('offset'))
      const applications = applicants.slice(offset,offset + 100)
      value = {...scope,schema_version:'gen2_entry_list.v1',edition,offset,total_count:applicants.length,applications,
        next_offset:offset + applications.length < applicants.length ? offset + applications.length : null}
    }
    return new Response(JSON.stringify(change(value)),{headers:{'Content-Type':'application/json'}})
  })
  vi.stubGlobal('fetch',network)
  localStorage.setItem('squash-engine-language-v1','en')
  const panel = (busy:boolean) => <LanguageProvider><ManagedPastEntries view={view} count={101} locked={busy}/></LanguageProvider>
  const {container,rerender} = render(panel(locked))
  return {network,unlock:() => rerender(panel(false)),toggle:() => userEvent.click(container.querySelector('summary')!)}
}

it('asks for nothing until opened, then pages through tournaments and their applicants', async () => {
  const user = userEvent.setup()
  const {network,toggle} = start()
  expect(screen.getByText('Entries of finished tournaments (101)')).toBeTruthy()
  expect(network).not.toHaveBeenCalled()
  await toggle()
  expect(await screen.findByText('1–20 / 25')).toBeTruthy()
  expect(network).toHaveBeenCalledTimes(1)
  expect(screen.getByText(/Open 25 · S2 · W25 · Main: 120 · Qualification: 30/)).toBeTruthy()
  expect(screen.getAllByText(/Too few applications; no draw\./)).toHaveLength(1)
  expect(screen.queryByRole('button',{name:'Newer tournaments'})).toBeNull()

  await user.click(screen.getByRole('button',{name:'Older tournaments'}))
  expect(await screen.findByText('21–25 / 25')).toBeTruthy()
  expect(screen.queryByRole('button',{name:'Older tournaments'})).toBeNull()
  await user.click(screen.getByRole('button',{name:'Show applicants: Open 5'}))
  const list = await screen.findByRole('region',{name:'Applicants: Open 5'})
  expect(within(list).getByText('1–100 / 150')).toBeTruthy()
  expect(within(list).getByText('Player 0 · Main Entry · Provisional')).toBeTruthy()
  expect(within(list).getByText('p1 · Main Entry')).toBeTruthy()
  await user.click(within(list).getByRole('button',{name:'Next players'}))
  expect(await screen.findByText('101–150 / 150')).toBeTruthy()
  expect(screen.getByText('Player 149 · Qualification Entry')).toBeTruthy()

  await user.click(screen.getByRole('button',{name:'Newer tournaments'}))
  expect(await screen.findByText('1–20 / 25')).toBeTruthy()
  expect(screen.queryByRole('region',{name:/Applicants/})).toBeNull()
  await user.selectOptions(screen.getByRole('combobox'),'0')
  expect(await screen.findByText('No finished tournament in this season yet.')).toBeTruthy()
})

it('loads after another operation ends and retries a failed read when opened again', async () => {
  let broken = true
  const {network,toggle,unlock} = start(value => broken ? {...value,run_id:'other'} : value,true)
  await toggle()
  expect(network).not.toHaveBeenCalled()
  unlock()
  expect(await screen.findByRole('alert')).toBeTruthy()
  expect(network).toHaveBeenCalledTimes(1)
  broken = false
  await toggle()
  await toggle()
  expect(await screen.findByText('1–20 / 25')).toBeTruthy()
  expect(screen.queryByRole('alert')).toBeNull()
  await userEvent.setup().selectOptions(screen.getByRole('combobox'),'1')
  expect(await screen.findByText('1–20 / 25')).toBeTruthy()
  expect(network).toHaveBeenCalledTimes(3)
})

it.each([
  ['another revision',{saved_head_revision_id:'head-8'}],
  ['a missing row',{editions:finished.slice(0,19)}],
  ['a repeated row',{editions:[...finished.slice(0,19),finished[0]]}],
  ['another season',{season_index:0}],
])('rejects a page with %s', async (_,wrong) => {
  const {toggle} = start(value => ({...value,...wrong}))
  await toggle()
  expect((await screen.findByRole('alert')).textContent).toBe('Entry lists do not match the current Saved revision')
  expect(screen.queryByText(/Open 25/)).toBeNull()
})
