import { cleanup, render, screen, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ViewerContextProvider } from '../../../viewer/ViewerContext'
import { ViewerCountriesDeferredPage } from './ViewerCountriesDeferredPage'

const mocks = vi.hoisted(() => ({
  run: 'product-a' as string | null,
  contextRun: 'product-a',
  branch: 'saved-a',
  pending: false,
  failed: false,
  legacy: vi.fn(),
}))

vi.mock('../../../viewer/useActiveViewerProductRunId', () => ({
  useActiveViewerProductRunId: () => mocks.run,
}))
vi.mock('../../../viewer/useActiveViewerRunId', () => ({
  useActiveViewerRunId: () => 'legacy-decoy',
}))
vi.mock('../../../viewer/useViewerOfficialRunContext', () => ({
  useViewerOfficialRunContext: () => ({
    data: { product_run_id: mocks.contextRun, official_branch_id: mocks.branch },
    isPending: mocks.pending, isFetching: mocks.pending, isError: mocks.failed,
  }),
}))
vi.mock('../../../api/client', () => ({
  getRunStatusSummary: mocks.legacy,
  listEvents: mocks.legacy,
  listRaceSnapshots: mocks.legacy,
  listRankingSnapshots: mocks.legacy,
  listRunNations: mocks.legacy,
}))
vi.mock('./ViewerAllCountriesPage', () => ({ ViewerAllCountriesPage: () => <div>All country data</div> }))
vi.mock('./ViewerHostingNationsPage', () => ({ ViewerHostingNationsPage: () => <div>Hosting country data</div> }))

function mount(kind: 'ranking' | 'talent-pipeline' | 'records') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(<QueryClientProvider client={client}><MemoryRouter>
    <ViewerContextProvider><ViewerCountriesDeferredPage kind={kind} /></ViewerContextProvider>
  </MemoryRouter></QueryClientProvider>)
}

beforeEach(() => {
  Object.assign(mocks, {
    run: 'product-a', contextRun: 'product-a', branch: 'saved-a', pending: false, failed: false,
  })
  mocks.legacy.mockReset().mockResolvedValue({
    nations: [], total: 99, events: [], snapshots: [],
    history_counts: { events: 0, ranking_snapshots: 0, race_snapshots: 0 },
  })
})
afterEach(cleanup)

describe('deferred country features use the Saved Product Run boundary', () => {
  it.each([
    ['ranking', 'Country Ranking', /No country ranking table/],
    ['talent-pipeline', 'Talent Pipeline', /No talent pipeline table/],
    ['records', 'Country Records', /No country records table/],
  ] as const)('shows exact verified context but no unproven %s data', (kind, title, copy) => {
    mount(kind)
    const source = screen.getByRole('article', { name: `${title} saved source` })
    expect(within(source).getByText('product-a')).toBeVisible()
    expect(within(source).getByText('saved-a')).toBeVisible()
    expect(within(source).getByText(copy)).toBeVisible()
    expect(within(source).getByRole('link', { name: 'Open active run countries' })).toHaveAttribute('href', '/viewer/runs/product-a/countries')
    expect(within(source).getByRole('link', { name: 'Open public country directory' })).toHaveAttribute('href', '/viewer/countries/all')
    expect(within(source).queryByRole('table')).not.toBeInTheDocument()
    expect(screen.queryByText('legacy-decoy')).not.toBeInTheDocument()
    expect(mocks.legacy).not.toHaveBeenCalled()
  })

  it('does not expose foreign branch data while switching Product Runs', () => {
    mocks.run = 'product-b'
    mount('records')
    expect(screen.getByText('Saved Viewer Branch is unavailable or does not match this Product Run.')).toBeVisible()
    expect(screen.queryByText('saved-a')).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Open active run countries' })).not.toBeInTheDocument()
    expect(mocks.legacy).not.toHaveBeenCalled()
  })

  it('does not fall back to a legacy Run when no Product Run is selected', () => {
    mocks.run = null
    mount('talent-pipeline')
    expect(screen.getByText('No data is available for this run yet.')).toBeVisible()
    expect(screen.getByRole('link', { name: 'Open run browser' })).toBeVisible()
    expect(mocks.legacy).not.toHaveBeenCalled()
  })

  it('withholds previous data while context is refreshing or fails', () => {
    mocks.pending = true
    let screenView = mount('ranking')
    expect(screen.getByRole('status')).toHaveTextContent('Verifying Saved Viewer Branch')
    expect(screen.queryByText('saved-a')).not.toBeInTheDocument()
    screenView.unmount()

    mocks.pending = false
    mocks.failed = true
    screenView = mount('ranking')
    expect(screenView.queryByText('saved-a')).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Open active run countries' })).not.toBeInTheDocument()
    expect(mocks.legacy).not.toHaveBeenCalled()
  })
})
