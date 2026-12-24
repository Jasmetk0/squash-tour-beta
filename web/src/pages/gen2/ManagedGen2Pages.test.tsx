import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { LanguageProvider } from '../../i18n/LanguageContext'
import { ManagedGen2CatalogPage, ManagedGen2CareerPage, ManagedGen2EntryLink } from './ManagedGen2Pages'
import { ManagedManualCareer } from './ManagedManualCareer'
import {pendingManagedCreationKey} from './managedCreationRecovery'

const cap = {enabled: true, profiles: [{id: 'manual-v1', kind: 'manual', label: 'Empty native career'}]}
const run = {display_name: 'Native test', profile_id: 'manual-v1', run_id: 'run-native', branch_id: 'branch-native'}
const hash = (digit: string) => digit.repeat(64)
const empty = {players: [], match: null}
const initial = {run_id: run.run_id, branch_id: run.branch_id, display_name: run.display_name, saved_head_revision_id: 'saved-initial',
  saved_head_root: hash('1'), draft_version: 0, draft_fingerprint: hash('2'), saved: empty, draft: empty}
const manual = '/admin/gen2/runs/run-native/branches/branch-native/standalone-match'

function json(value: unknown, status = 200) {
  return new Response(JSON.stringify(value), {status, headers: {'Content-Type': 'application/json'}})
}

type Transport = (url: string, init?: RequestInit) => Response | Promise<Response>
function mockNetwork(fn: Transport) {
  const mock = vi.fn(fn)
  vi.stubGlobal('fetch', mock)
  return mock
}
function page(element: JSX.Element, path = '/admin/gen2') {
  return render(<QueryClientProvider client={new QueryClient({defaultOptions:{queries:{retry:false}}})}>
    <MemoryRouter initialEntries={[path]}><LanguageProvider>
      <Routes>
        <Route path="/admin/gen2/:nativeRunId/:nativeBranchId" element={element} />
        <Route path="*" element={element} />
      </Routes>
    </LanguageProvider></MemoryRouter>
  </QueryClientProvider>)
}

describe('opt-in managed native Admin UI', () => {
  beforeEach(() => {
    localStorage.clear()
    sessionStorage.clear()
    localStorage.setItem('squash-engine-language-v1', 'en')
  })
  afterEach(() => { cleanup(); vi.unstubAllGlobals() })

  it('does not advertise native creation on a stock server', async () => {
    const network = mockNetwork(() => json({detail: 'Not Found'}, 404))
    page(<ManagedGen2EntryLink />)
    await waitFor(() => expect(network).toHaveBeenCalledOnce())
    expect(network.mock.calls[0][0]).toBe('/admin/gen2/capabilities')
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
    expect(sessionStorage.getItem(pendingManagedCreationKey)).toBeNull()
  })

  it('checks a preview, retries a lost confirmation with identical scope, then offers exact open', async () => {
    const confirmBodies: unknown[] = []
    const network = mockNetwork((url, init) => {
      if (url.endsWith('/capabilities')) return json(cap)
      if (url.endsWith('/runs/pending')) return json({pending: []})
      if (url.endsWith('/runs')) return json({runs: []})
      if (url.endsWith('/runs/preview')) return json({...JSON.parse(String(init?.body)), preview_fingerprint: hash('3')})
      if (url.endsWith('/runs/confirm')) {
        confirmBodies.push(JSON.parse(String(init?.body)))
        expect(sessionStorage.getItem(pendingManagedCreationKey)).toBe(init?.body)
        expect(new Headers(init?.headers).get('X-Squash-Gen2-Intent')).toBe('managed-v1')
        expect(init?.credentials).toBe('same-origin')
        return confirmBodies.length === 1 ? json({detail: 'Connection interrupted'}, 503) : json(run, 201)
      }
      throw new Error('Unexpected request ' + url)
    })
    page(<ManagedGen2CatalogPage />)
    const user = userEvent.setup()
    await user.type(await screen.findByLabelText('Run name'), 'Native test')
    expect(screen.queryByRole('link', {name:'Standard Run creation'})).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', {name:'Review career creation'}))
    expect(await screen.findByRole('button', {name:'Confirm career creation'})).toBeEnabled()
    expect(confirmBodies).toHaveLength(0)
    await user.click(screen.getByRole('button', {name:'Confirm career creation'}))
    expect(await screen.findByText(/outcome is unconfirmed/)).toBeInTheDocument()
    expect(screen.getByLabelText('Run name')).toBeDisabled()
    await user.click(screen.getByRole('button', {name:'Confirm career creation'}))
    expect(await screen.findByRole('link', {name: 'Open newly created career'})).toHaveAttribute('href', '/admin/gen2/run-native/branch-native')
    expect(confirmBodies).toHaveLength(2)
    expect(confirmBodies[1]).toEqual(confirmBodies[0])
    expect(confirmBodies[0]).toMatchObject({display_name:'Native test', profile_id:'manual-v1', preview_fingerprint:hash('3')})
    expect(sessionStorage.getItem(pendingManagedCreationKey)).toBeNull()
    expect(network.mock.calls.every(([url]) => url.startsWith('/admin/gen2/'))).toBe(true)
  })

  it('restores a pending request after remount without sending it and can explicitly cancel it', async () => {
    const pending = {display_name:'Native test', profile_id:'manual-v1', preview_fingerprint:hash('3'), command_id:'request-1'}
    sessionStorage.setItem(pendingManagedCreationKey, JSON.stringify(pending))
    const network = mockNetwork((url, init) => {
      if (url.endsWith('/capabilities')) return json(cap)
      if (url.endsWith('/runs/pending')) return json({pending: []})
      if (url.endsWith('/runs')) return json({runs: []})
      if (url.endsWith('/runs/reservations/request-1/cancel')) {
        expect(init?.method).toBe('POST')
        expect(init?.body).toBe('{}')
        expect(sessionStorage.getItem(pendingManagedCreationKey)).toBe(JSON.stringify(pending))
        return json({status:'cancelled'})
      }
      throw new Error('Unexpected request ' + url)
    })
    page(<ManagedGen2CatalogPage />)
    const user = userEvent.setup()
    const cancellation = await screen.findByRole('button', {name:'Cancel unfinished creation'})
    expect(screen.getByLabelText('Run name')).toHaveValue('Native test')
    expect(network.mock.calls.some(([, init]) => init?.method === 'POST')).toBe(false)
    await user.click(cancellation)
    expect(await screen.findByText('Unfinished creation cancelled.')).toBeInTheDocument()
    expect(sessionStorage.getItem(pendingManagedCreationKey)).toBeNull()
    expect(screen.getByLabelText('Run name')).toBeEnabled()
  })

  it('does not offer to execute a stored confirmation for an unadvertised profile', async () => {
    const pending = {display_name:'Native test',profile_id:'different-profile',preview_fingerprint:hash('3'),command_id:'request-1'}
    sessionStorage.setItem(pendingManagedCreationKey, JSON.stringify(pending))
    const network = mockNetwork(url => url.endsWith('/capabilities') ? json(cap)
      : url.endsWith('/runs/pending') ? json({pending:[]}) : json({runs:[]}))
    page(<ManagedGen2CatalogPage />)
    expect(await screen.findByRole('alert')).toHaveTextContent('Further creation is blocked in this tab')
    expect(screen.queryByRole('button', {name:'Confirm career creation'})).not.toBeInTheDocument()
    expect(sessionStorage.getItem(pendingManagedCreationKey)).toBe(JSON.stringify(pending))
    expect(network.mock.calls.every(([, init]) => init?.method === 'GET')).toBe(true)
  })

  it('recovers the exact server reservation from a new tab, with no automatic POST', async () => {
    const pending = {display_name:'Native test',profile_id:'manual-v1',preview_fingerprint:hash('d'),command_id:'older-tab'}
    let completed = false
    const network = mockNetwork((url, init) => {
      if (url.endsWith('/capabilities')) return json(cap)
      if (url.endsWith('/runs/pending')) return json({pending:completed ? [] : [pending]})
      if (url.endsWith('/runs')) return json({runs:completed ? [run] : []})
      if (url.endsWith('/runs/confirm')) {
        expect(JSON.parse(String(init?.body))).toEqual(pending)
        expect(JSON.parse(sessionStorage.getItem(pendingManagedCreationKey)!)).toEqual(pending)
        completed = true
        return json(run,201)
      }
      throw new Error('Unexpected request ' + url)
    })
    page(<ManagedGen2CatalogPage />)
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button',{name:'Review pending creation for Native test'}))
    expect(screen.getByLabelText('Run name')).toHaveValue('Native test')
    expect(network.mock.calls.every(([, init]) => init?.method === 'GET')).toBe(true)
    expect(sessionStorage.getItem(pendingManagedCreationKey)).toBeNull()
    await user.click(screen.getByRole('button',{name:'Confirm career creation'}))
    expect(await screen.findByRole('link',{name:'Open newly created career'})).toHaveAttribute('href','/admin/gen2/run-native/branch-native')
    expect(await screen.findByText('No pending creations.')).toBeInTheDocument()
    expect(sessionStorage.getItem(pendingManagedCreationKey)).toBeNull()
  })

  it('allows explicit cancellation but not a retry of an unavailable server configuration', async () => {
    const pending = {display_name:'Unavailable example',profile_id:'retired-config',preview_fingerprint:hash('d'),command_id:'older-profile'}
    let cancelled = false
    const network = mockNetwork((url, init) => {
      if (url.endsWith('/capabilities')) return json(cap)
      if (url.endsWith('/runs/pending')) return json({pending:cancelled ? [] : [pending]})
      if (url.endsWith('/runs')) return json({runs:[]})
      if (url.endsWith('/runs/reservations/older-profile/cancel')) {
        expect(init?.method).toBe('POST')
        expect(init?.body).toBe('{}')
        cancelled = true
        return json({status:'cancelled'})
      }
      throw new Error('Unexpected request ' + url)
    })
    page(<ManagedGen2CatalogPage />)
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button',{name:'Review pending creation for Unavailable example'}))
    expect(screen.queryByRole('button',{name:'Confirm career creation'})).not.toBeInTheDocument()
    expect(network.mock.calls.every(([, init]) => init?.method === 'GET')).toBe(true)
    await user.click(screen.getByRole('button',{name:'Cancel unfinished creation'}))
    expect(await screen.findByText('No pending creations.')).toBeInTheDocument()
    expect(cancelled).toBe(true)
  })

  it('does not request reservations from a disabled direct catalogue page', async () => {
    const network = mockNetwork(() => json({detail:'Not Found'},404))
    page(<ManagedGen2CatalogPage />)
    expect(await screen.findByText(/not enabled on this server/)).toBeInTheDocument()
    expect(screen.getByRole('link', {name:'Standard Run creation'})).toHaveAttribute('href','/admin/runs/new')
    expect(network.mock.calls.map(([url]) => url)).toEqual(['/admin/gen2/capabilities'])
  })

  it('does not substitute an available Branch for the requested Branch', async () => {
    const network = mockNetwork(url => url.endsWith('/capabilities') ? json(cap) : json({runs:[run]}))
    page(<ManagedGen2CareerPage />, '/admin/gen2/run-native/another-branch')
    expect(await screen.findByRole('alert')).toHaveTextContent('exact career and Branch are unavailable')
    expect(network.mock.calls.map(([url]) => url)).not.toContain(manual)
    expect(network.mock.calls).toHaveLength(2)
  })

  it('authoring does not execute before confirmation, nor modify the Saved roster before explicit Save', async () => {
    let current = initial
    let previewCommand: Record<string, unknown> | undefined
    const network = mockNetwork((url, init) => {
      if (url === manual) return json(current)
      if (url === manual + '/preview') {
        previewCommand = JSON.parse(String(init?.body))
        return json({preview_fingerprint: hash('3'), proposed_draft_fingerprint: hash('4')})
      }
      if (url === manual + '/execute') {
        const payload = JSON.parse(String(init?.body))
        expect(payload).toEqual({command:previewCommand, preview_fingerprint:hash('3'), explicit_confirmation:true})
        const [authored] = [payload.command.data.player]
        current = {...initial, draft_version:1, draft_fingerprint:hash('4'), draft:{players:[authored as never], match:null}}
        return json({action:payload.command.action, command_id:payload.command.command_id, preview_fingerprint:hash('3'),
          draft_version:1, draft_fingerprint:hash('4'), saved_head_revision_id:initial.saved_head_revision_id}, 201)
      }
      if (url === manual + '/save') {
        expect(JSON.parse(String(init?.body))).toEqual({expected_saved_head:'saved-initial',
          expected_draft_version:1, expected_draft_fingerprint:hash('4')})
        current = {...current, saved_head_revision_id:'saved-roster', draft_version:0, saved:current.draft}
        return json(current, 201)
      }
      throw new Error('Unexpected request ' + url)
    })
    page(<ManagedManualCareer run={run.run_id} branch={run.branch_id} />)
    const user = userEvent.setup()
    await user.type(await screen.findByLabelText('Player name'), 'Alex')
    await user.click(screen.getByRole('button', {name:'Review player'}))
    expect(await screen.findByRole('button', {name:'Confirm player'})).toBeEnabled()
    expect(network.mock.calls.map(([url]) => url)).not.toContain(manual + '/execute')
    await user.click(screen.getByRole('button', {name:'Confirm player'}))
    expect(await screen.findByText('Saved players: 0. Draft players: 1.')).toBeInTheDocument()
    expect(screen.queryByRole('button', {name:'Review match'})).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', {name:'Save career'}))
    expect(await screen.findByText('Saved players: 1. Draft players: 1.')).toBeInTheDocument()
    expect(screen.getByText('saved-roster')).toBeInTheDocument()
  })
})

describe('scoped managed Tour Branch navigation', () => {
  const tour = {...run,profile_id:'synthetic-w52-w4-v1',status:'ready'}
  const capability = {enabled:true,profiles:[{id:tour.profile_id,kind:'tour',label:'Generated synthetic configuration',
    edition_id:'synthetic-neutral-w52',entry_count:2,adoption_schema:'native_qmain_adoption.v2'}]}
  const directory = `/admin/gen2/runs/${run.run_id}/branches`
  const fork = 'fork-verified'
  const primaryEntry = {branch_id:run.branch_id,display_name:'Timeline 1',parent_branch_id:null,
    from_revision_id:null,saved_head_revision_id:'saved-initial'}
  const forkEntry = {branch_id:fork,display_name:'Timeline 2',parent_branch_id:run.branch_id,
    from_revision_id:'saved-initial',saved_head_revision_id:'fork-saved'}
  beforeEach(() => {
    localStorage.clear()
    localStorage.setItem('squash-engine-language-v1','en')
  })
  afterEach(() => {cleanup(); vi.unstubAllGlobals()})

  it('only opens a linked authenticated fork through its exact managed Tour path', async () => {
    const transport = mockNetwork(url => {
      if (url.endsWith('/capabilities')) return json(capability)
      if (url.endsWith('/runs')) return json({runs:[tour]})
      if (url === directory) return json({run_id:run.run_id,primary_branch_id:run.branch_id,branches:[primaryEntry,forkEntry]})
      return json({detail:'Only testing exact scoped reads'},404)
    })
    page(<ManagedGen2CareerPage />,`/admin/gen2/${run.run_id}/${fork}`)
    expect(await screen.findByText('Timeline 2 (current Branch)')).toBeInTheDocument()
    expect(screen.getByRole('link',{name:'Open Timeline 1'})).toHaveAttribute('href',`/admin/gen2/${run.run_id}/${run.branch_id}`)
    await waitFor(() => expect(transport.mock.calls.map(([url]) => url)).toContain(directory + '/' + fork + '/calendar-tour'))
    expect(transport.mock.calls.every(([,init]) => init?.method === 'GET')).toBe(true)
  })

  it('does not open a route-authorized-looking branch when the directory belongs to another Run', async () => {
    const transport = mockNetwork(url => {
      if (url.endsWith('/capabilities')) return json(capability)
      if (url.endsWith('/runs')) return json({runs:[tour]})
      if (url === directory) return json({run_id:'foreign-run',primary_branch_id:run.branch_id,branches:[primaryEntry,forkEntry]})
      throw new Error('Unverified route: ' + url)
    })
    page(<ManagedGen2CareerPage />,`/admin/gen2/${run.run_id}/${fork}`)
    expect(await screen.findByRole('alert')).toHaveTextContent('exact career and Branch are unavailable')
    expect(screen.queryByText('Timeline 2 (current Branch)')).not.toBeInTheDocument()
    expect(transport.mock.calls.some(([url]) => url.includes('/calendar-tour'))).toBe(false)
  })
})
