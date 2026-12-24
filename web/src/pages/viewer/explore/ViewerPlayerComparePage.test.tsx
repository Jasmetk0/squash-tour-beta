import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Link, MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { comparisonBranch, comparisonContext, comparisonPlayer, comparisonRevision, comparisonRoster, comparisonRun } from '../../../test/viewerPublicComparisonFixtures'
import { clearViewerActiveProductRunId, writeViewerActiveProductRunId } from '../../../viewer/activeProductRun'
import { ViewerContextProvider, VIEWER_CONTEXT_STORAGE_KEY } from '../../../viewer/ViewerContext'
import { ViewerMatchPredictorPage } from './ViewerMatchPredictorPage'
import { ViewerH2HPage, ViewerPlayerComparisonPage } from './ViewerPlayerComparePage'
import { PUBLIC_COMPARISON_ROSTER_QUERY } from './ViewerPublicComparisonPage'

const api = vi.hoisted(() => ({
  getViewerOfficialRunContext: vi.fn(),
  getViewerPlayers: vi.fn(),
  getRunPlayerDetail: vi.fn(),
  listRunPlayers: vi.fn(),
  ApiError: class ApiError extends Error { status = 409 },
}))

vi.mock('../../../api/client', () => api)
const locale = vi.hoisted(() => ({ value: 'en' }))
vi.mock('../../../i18n/LanguageContext', () => ({ useLanguage: () => ({ language: locale.value }) }))

function mount(params = 'playerA=player-1&playerB=player-900', h2h = false) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: 0 } } })
  function Page() {
    return <QueryClientProvider client={queryClient}>
      <ViewerContextProvider>
        <MemoryRouter initialEntries={[(h2h ? '/viewer/h2h' : '/viewer/players/compare') + '?' + params]}>
          {h2h ? <ViewerH2HPage /> : <ViewerPlayerComparisonPage />}
        </MemoryRouter>
      </ViewerContextProvider>
    </QueryClientProvider>
  }
  const view = render(<Page />)
  return { ...view, queryClient, rerenderPage: () => view.rerender(<Page />) }
}

beforeEach(() => {
  vi.resetAllMocks()
  writeViewerActiveProductRunId(comparisonRun)
  localStorage.setItem(VIEWER_CONTEXT_STORAGE_KEY, JSON.stringify({ selectedSeason: '2029/30', selectedWeek: 9 }))
  locale.value = 'en'
  api.getViewerOfficialRunContext.mockResolvedValue(comparisonContext())
  api.getViewerPlayers.mockResolvedValue(comparisonRoster([
    comparisonPlayer('player-1', 30), { ...comparisonPlayer('player-900'), status: 'retired' },
  ]))
})
afterEach(() => {
  cleanup()
  expect(api.getRunPlayerDetail).not.toHaveBeenCalled()
  expect(api.listRunPlayers).not.toHaveBeenCalled()
  clearViewerActiveProductRunId()
  localStorage.removeItem(VIEWER_CONTEXT_STORAGE_KEY)
})

describe('Player Compare and top-level H2H alias: shared Saved public source', () => {
  it('compares precise encoded IDs via one revision-bound GET and renders status, age and exact hrefs', async () => {
    const a = 'P/1', b = 'P #2'
    api.getViewerPlayers.mockResolvedValue(comparisonRoster([
      comparisonPlayer(a, 21), { ...comparisonPlayer(b, 23), status: 'retired' },
    ]))
    mount(new URLSearchParams({ playerA: a, playerB: b }).toString())
    expect(await screen.findByRole('heading', { name: 'Comparison Summary' })).toBeInTheDocument()
    expect(within(screen.getByLabelText('Player A')).getByRole('link', { name: 'Player ' + a }))
      .toHaveAttribute('href', '/viewer/runs/run%20a%2Fsaved/players/P%2F1/career')
    expect(within(screen.getByLabelText('Player B')).getByRole('link', { name: 'Player ' + b }))
      .toHaveAttribute('href', '/viewer/runs/run%20a%2Fsaved/players/P%20%232/career')
    expect(screen.getByLabelText('Player B')).toHaveTextContent('StatusRetired')
    expect(screen.getByLabelText('Comparison Summary differences')).toHaveTextContent('Age difference-2')
    expect(api.getViewerPlayers).toHaveBeenCalledExactlyOnceWith(comparisonRun, comparisonRevision)
    expect(screen.queryByText(/Quality band|Technique|Power Rating/)).not.toBeInTheDocument()
  })

  it.each(['playerA=dup&playerB=dup', 'playerA=only'])('does not show incomplete pairs (%s)', async params => {
    mount(params)
    expect(await screen.findByRole('alert')).toHaveTextContent('Choose two different, valid player IDs.')
    expect(screen.queryByRole('heading', { name: 'Comparison Summary' })).not.toBeInTheDocument()
  })

  it('confirms form edits before rendering and clears the active comparison', async () => {
    api.getViewerPlayers.mockResolvedValue(comparisonRoster([
      comparisonPlayer('player-1'), comparisonPlayer('player-900'), comparisonPlayer('player-901'),
    ]))
    mount('')
    await screen.findByRole('list', { name: 'Sample public players' })
    const a = screen.getByLabelText('First player ID'), b = screen.getByLabelText('Second player ID')
    fireEvent.change(a, { target: { value: 'player-1' } })
    fireEvent.change(b, { target: { value: 'player-900' } })
    expect(screen.queryByRole('heading', { name: 'Comparison Summary' })).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Compare players' }))
    await screen.findByRole('heading', { name: 'Comparison Summary' })
    fireEvent.change(b, { target: { value: 'player-901' } })
    expect(screen.queryByRole('heading', { name: 'Comparison Summary' })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Player player-900' })).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Compare players' }))
    expect(await screen.findByRole('link', { name: 'Player player-901' })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Clear comparison' }))
    expect(a).toHaveValue('')
    expect(b).toHaveValue('')
    expect(screen.queryByRole('heading', { name: 'Comparison Summary' })).not.toBeInTheDocument()
    expect(api.getViewerPlayers).toHaveBeenCalledTimes(1)
  })

  it.each([
    ['foreign Product Run', () => comparisonRoster(undefined, { product_run_id: 'foreign' })],
    ['wrong count', () => comparisonRoster(undefined, { active_player_count: 7 })],
    ['private sporting state', () => comparisonRoster([{ ...comparisonPlayer('private'), potential_ovr: 160 }])],
    ['private raw rating', () => comparisonRoster([{ ...comparisonPlayer('private'), current_ovr: 73 }])],
    ['invented country', () => comparisonRoster([{ ...comparisonPlayer('bad'), country_code: '??' }])],
    ['foreign extra field', () => comparisonRoster([{ ...comparisonPlayer('private'), quality_band: 'Elite' } as ReturnType<typeof comparisonPlayer>])],
  ])('does not render %s in discovery or a comparison', async (_title, supplied) => {
    for (const params of ['', 'playerA=player-1&playerB=player-900']) {
      api.getViewerPlayers.mockResolvedValue(supplied())
      const page = mount(params)
      expect(await screen.findByRole('alert')).toHaveTextContent('contains invalid public data')
      expect(screen.queryByRole('heading', { name: 'Comparison Summary' })).not.toBeInTheDocument()
      expect(screen.queryByRole('list', { name: 'Sample public players' })).not.toBeInTheDocument()
      expect(screen.queryByText(/Player private|Elite/)).not.toBeInTheDocument()
      page.unmount()
    }
  })

  it('does not show a partial pair on a failed exact Saved projection', async () => {
    api.getViewerPlayers.mockRejectedValue(new Error('Revision changed on the server'))
    mount()
    expect(await screen.findByRole('alert')).toHaveTextContent('The exact Saved player roster is unavailable.')
    expect(screen.queryByRole('heading', { name: 'Player A' })).not.toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Player B' })).not.toBeInTheDocument()
    expect(screen.queryByText('Age difference')).not.toBeInTheDocument()
  })

  it('hides both profiles and comparison while the exact Saved roster is being rechecked', async () => {
    const { queryClient } = mount()
    await screen.findByRole('heading', { name: 'Comparison Summary' })
    let complete!: (value: ReturnType<typeof comparisonRoster>) => void
    api.getViewerPlayers.mockImplementation(() => new Promise(resolve => { complete = resolve }))
    const final = queryClient.invalidateQueries({
      queryKey: [PUBLIC_COMPARISON_ROSTER_QUERY, comparisonRun, comparisonBranch, comparisonRevision],
    })
    await waitFor(() => expect(api.getViewerPlayers).toHaveBeenCalledTimes(2))
    expect(await screen.findByText('Loading the verified Saved player roster…')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Player player-1' })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Player player-900' })).not.toBeInTheDocument()
    expect(screen.queryByText('Age difference')).not.toBeInTheDocument()
    await act(async () => { complete(comparisonRoster()); await final })
    expect(await screen.findByRole('heading', { name: 'Comparison Summary' })).toBeInTheDocument()
  })

  it('reuses one immutable exact Saved roster across Predictor and Compare without another GET', async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const suffix = '?playerA=player-1&playerB=player-900'
    render(<QueryClientProvider client={client}>
      <ViewerContextProvider>
        <MemoryRouter initialEntries={['/viewer/predictions' + suffix]}>
          <Link to={'/viewer/players/compare' + suffix}>Go to compare</Link>
          <Routes>
            <Route path="/viewer/predictions" element={<ViewerMatchPredictorPage />} />
            <Route path="/viewer/players/compare" element={<ViewerPlayerComparisonPage />} />
          </Routes>
        </MemoryRouter>
      </ViewerContextProvider>
    </QueryClientProvider>)
    await screen.findByRole('heading', { name: 'Input Comparison' })
    fireEvent.click(screen.getByRole('link', { name: 'Go to compare' }))
    expect(await screen.findByRole('heading', { name: 'Comparison Summary' })).toBeInTheDocument()
    expect(api.getViewerPlayers).toHaveBeenCalledExactlyOnceWith(comparisonRun, comparisonRevision)
  })

  it('requires a new bound roster after a same-Run same-week Saved revision changes', async () => {
    const { queryClient } = mount()
    await screen.findByRole('heading', { name: 'Comparison Summary' })
    api.getViewerOfficialRunContext.mockResolvedValue(comparisonContext({ saved_head_revision_id: 'new-head' }))
    let complete!: (value: ReturnType<typeof comparisonRoster>) => void
    api.getViewerPlayers.mockImplementation(() => new Promise(resolve => { complete = resolve }))
    const refresh = queryClient.invalidateQueries({ queryKey: ['viewer-official-run-context', comparisonRun] })
    await waitFor(() => expect(api.getViewerPlayers).toHaveBeenCalledWith(comparisonRun, 'new-head'))
    expect(screen.queryByRole('heading', { name: 'Comparison Summary' })).not.toBeInTheDocument()
    await act(async () => { complete(comparisonRoster()); await refresh })
    expect(await screen.findByRole('heading', { name: 'Comparison Summary' })).toBeInTheDocument()
  })

  it('keeps the H2H alias read-only, scoped to public profiles, with no claimed historical H2H', async () => {
    mount(undefined, true)
    expect(await screen.findByRole('heading', { name: 'Comparison Summary' })).toBeInTheDocument()
    expect(screen.getByText(/No historical head-to-head record or predicted odds/)).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    expect(api.getViewerPlayers).toHaveBeenCalledExactlyOnceWith(comparisonRun, comparisonRevision)
  })

  it('localizes already loaded ages, an exact 0 difference and stored name without another GET', async () => {
    api.getViewerPlayers.mockResolvedValue(comparisonRoster([
      { ...comparisonPlayer('player-1', 0), name: 'Original Name' },
      { ...comparisonPlayer('player-900', 0), name: 'Druhé Jméno' },
    ]))
    const page = mount()
    await screen.findByRole('link', { name: 'Original Name' })
    locale.value = 'cs'
    page.rerenderPage()
    expect(screen.getByRole('heading', { name: 'Porovnání hráčů' })).toBeInTheDocument()
    expect(screen.getByLabelText('ID prvního hráče')).toHaveValue('player-1')
    expect(screen.getByRole('heading', { name: 'Hráč A' })).toBeInTheDocument()
    expect(screen.getByLabelText('Souhrn porovnání rozdíly')).toHaveTextContent('Rozdíl věku0')
    expect(screen.getByRole('link', { name: 'Original Name' })).toBeInTheDocument()
    expect(screen.queryByText('Power Rating difference')).not.toBeInTheDocument()
    expect(api.getViewerPlayers).toHaveBeenCalledTimes(1)
  })
})
