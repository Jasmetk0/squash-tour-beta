import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { expectNoForbiddenViewerActions } from '../../../test/viewerTestUtils'
import { ViewerContextProvider } from '../../../viewer/ViewerContext'
import { ViewerH2HSubroutePage } from './ViewerH2HSubroutePage'

const mocks = vi.hoisted(() => ({
  run: 'h2h saved' as string | null, actual: 'h2h saved', branch: 'verified-h2h',
  roster: vi.fn(), oldSources: vi.fn(),
}))
vi.mock('../../../viewer/useActiveViewerProductRunId', () => ({
  useActiveViewerProductRunId: () => mocks.run,
}))
vi.mock('../../../viewer/useViewerOfficialRunContext', () => ({
  useViewerOfficialRunContext: () => ({
    data: { product_run_id: mocks.actual, official_branch_id: mocks.branch },
    isFetching: false, isPending: false, isError: false,
  }),
}))
vi.mock('../../../api/client', () => ({ getViewerPlayers: mocks.roster }))
vi.mock('./useViewerDeferredSourceQueries', () => ({ useViewerDeferredSourceQueries: mocks.oldSources }))
vi.mock('./ViewerSelectedPublishedH2HPage', () => ({
  ViewerSelectedPublishedH2HPage: () => <p>Separate selected publication route</p>,
}))

function mount(kind: 'rivalries' | 'most-played' | 'finals-rivalries') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(<QueryClientProvider client={client}><MemoryRouter><ViewerContextProvider>
    <ViewerH2HSubroutePage kind={kind} />
  </ViewerContextProvider></MemoryRouter></QueryClientProvider>)
}

beforeEach(() => {
  Object.assign(mocks, { run: 'h2h saved', actual: 'h2h saved', branch: 'verified-h2h' })
  mocks.roster.mockReset().mockResolvedValue({ players: [], player_count: 77 })
  mocks.oldSources.mockReset().mockReturnValue({
    metadata: {}, hasAnySourceMetadata: false, isLoadingMetadata: false, hasMetadataError: false,
  })
})
afterEach(cleanup)

describe('deferred H2H leaderboards', () => {
  it.each([
    ['most-played', 'Most Played Matchups', /No matchup list is shown/],
    ['finals-rivalries', 'Finals Rivalries', /No finals rivalry list is shown/],
  ] as const)('does not fetch unqualified statistics for %s', (kind, title, copy) => {
    mount(kind)
    expect(screen.getByRole('heading', { name: title })).toBeVisible()
    expect(screen.getByText('verified-h2h')).toBeVisible()
    expect(screen.getByText(copy)).toBeVisible()
    expect(screen.getByRole('link', { name: 'Open active run players' })).toHaveAttribute('href', '/viewer/runs/h2h%20saved/players')
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    expect(mocks.roster).not.toHaveBeenCalled()
    expect(mocks.oldSources).not.toHaveBeenCalled()
    expectNoForbiddenViewerActions()
  })

  it('does not use a foreign Saved context for navigation or source data', () => {
    mocks.actual = 'another run'
    mount('most-played')
    expect(screen.getByText('Saved Viewer Branch is unavailable or does not match this Product Run.')).toBeVisible()
    expect(screen.queryByText('verified-h2h')).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Open active run players' })).not.toBeInTheDocument()
    expect(mocks.roster).not.toHaveBeenCalled()
    expect(mocks.oldSources).not.toHaveBeenCalled()
  })

  it('fails closed without a selected Product Run', () => {
    mocks.run = null
    mount('finals-rivalries')
    expect(screen.getByText('No Product Run is selected yet.')).toBeVisible()
    expect(screen.getByRole('link', { name: 'Open run browser' })).toBeVisible()
    expect(screen.queryByRole('link', { name: 'Open active run players' })).not.toBeInTheDocument()
    expect(mocks.roster).not.toHaveBeenCalled()
    expect(mocks.oldSources).not.toHaveBeenCalled()
    expectNoForbiddenViewerActions()
  })

  it('leaves the distinct selected-publication route available', () => {
    mount('rivalries')
    expect(screen.getByText('Separate selected publication route')).toBeVisible()
    expect(mocks.oldSources).not.toHaveBeenCalled()
  })
})
