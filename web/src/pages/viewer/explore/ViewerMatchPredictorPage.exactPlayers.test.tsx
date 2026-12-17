import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, useLocation, useNavigate } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { comparisonContext, comparisonPlayer, comparisonRevision, comparisonRoster, comparisonRun } from '../../../test/viewerPublicComparisonFixtures'
import { clearViewerActiveProductRunId, writeViewerActiveProductRunId } from '../../../viewer/activeProductRun'
import { ViewerContextProvider, VIEWER_CONTEXT_STORAGE_KEY, useViewerContext } from '../../../viewer/ViewerContext'
import { ViewerMatchPredictorPage } from './ViewerMatchPredictorPage'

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

function Navigation() {
  const loc = useLocation()
  const navigate = useNavigate()
  const context = useViewerContext()
  return <>
    <output aria-label="Current URL">{loc.pathname}{loc.search}</output>
    <output aria-label="Current Viewer week">{context.selectedSeason} W{context.selectedWeek}</output>
    <button type="button" onClick={() => navigate(-1)}>Back</button>
    <button type="button" onClick={() => navigate(1)}>Forward</button>
    <button type="button" onClick={() => context.setViewerContext('2029/30', 4)}>Past week</button>
  </>
}

const pair = 'playerA=player-1&playerB=player-900'
function mount(params = pair) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: 0 } } })
  function App() {
    return <QueryClientProvider client={client}>
      <ViewerContextProvider>
        <MemoryRouter initialEntries={['/viewer/predictions/match-predictor' + (params ? '?' + params : '')]}>
          <Navigation />
          <ViewerMatchPredictorPage />
        </MemoryRouter>
      </ViewerContextProvider>
    </QueryClientProvider>
  }
  const view = render(<App />)
  return { ...view, client, rerenderPage: () => view.rerender(<App />) }
}
function setClock(season: string, week: number) {
  localStorage.setItem(VIEWER_CONTEXT_STORAGE_KEY, JSON.stringify({ selectedSeason: season, selectedWeek: week }))
}
function card(label: string) { return within(screen.getByLabelText(label)) }
function expectHiddenPair() {
  for (const name of ['Player A', 'Player B', 'Input Comparison']) {
    expect(screen.queryByRole('heading', { name })).not.toBeInTheDocument()
  }
  expect(screen.queryByText('Age difference')).not.toBeInTheDocument()
}

beforeEach(() => {
  vi.resetAllMocks()
  writeViewerActiveProductRunId(comparisonRun)
  setClock('2029/30', 9)
  locale.value = 'en'
  api.getViewerOfficialRunContext.mockResolvedValue(comparisonContext())
  api.getViewerPlayers.mockResolvedValue(comparisonRoster())
})
afterEach(() => {
  cleanup()
  expect(api.getRunPlayerDetail).not.toHaveBeenCalled()
  expect(api.listRunPlayers).not.toHaveBeenCalled()
  clearViewerActiveProductRunId()
  localStorage.removeItem(VIEWER_CONTEXT_STORAGE_KEY)
})

describe('Match Predictor verified public Saved profiles (mocked read boundaries)', () => {
  it('resolves exact IDs beyond the discovery display sample, with canonical links and public age only', async () => {
    const filler = Array.from({ length: 60 }, (_, i) => comparisonPlayer('filler-' + i))
    api.getViewerPlayers.mockResolvedValue(comparisonRoster([
      comparisonPlayer('player-1', 30), ...filler, comparisonPlayer('player-900'),
    ]))
    mount()
    expect(await screen.findByRole('heading', { name: 'Input Comparison' })).toBeInTheDocument()
    expect(card('Player B').getByRole('link', { name: 'Player player-900' }))
      .toHaveAttribute('href', '/viewer/runs/run%20a%2Fsaved/players/player-900/career')
    expect(card('Player A').getByRole('link', { name: 'EGY' }))
      .toHaveAttribute('href', '/viewer/runs/run%20a%2Fsaved/countries/EGY')
    expect(screen.getByLabelText('Input Comparison differences')).toHaveTextContent('Age difference+5')
    expect(api.getViewerOfficialRunContext).toHaveBeenCalledExactlyOnceWith(comparisonRun)
    expect(api.getViewerPlayers).toHaveBeenCalledExactlyOnceWith(comparisonRun, comparisonRevision)
    expect(screen.getByText('2029/30 · W9')).toBeInTheDocument()
    expect(screen.getByText(/No match-win probability, odds or simulated result is calculated/)).toBeInTheDocument()
    expect(screen.queryByText(/Power Rating difference|Technique difference|Quality band/)).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Open H2H comparison' }))
      .toHaveAttribute('href', '/viewer/h2h?' + pair)
  })

  it.each([
    'playerA=equal&playerB=equal',
    'playerA=only',
    'playerA=%20player-1&playerB=player-900',
    'playerA=' + 'x'.repeat(257) + '&playerB=player-900',
    pair + '&playerA=second-value',
    pair + '&a=conflicting-alias',
  ])('does not render a partial/ambiguous pair (%s)', async query => {
    mount(query)
    expect(await screen.findByRole('alert')).toHaveTextContent('Choose two different, valid player IDs.')
    expectHiddenPair()
  })

  it('does not show the other player when a single exact ID is absent', async () => {
    mount('playerA=player-1&playerB=P404')
    expect(await screen.findByRole('alert')).toHaveTextContent('One or both player IDs are absent from this Saved roster.')
    expectHiddenPair()
    expect(screen.queryByRole('link', { name: 'Player player-1' })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Open H2H comparison' })).toHaveAttribute('href', '/viewer/h2h')
  })

  it('uses the single verified roster for saved discovery, preserving no-rating display', async () => {
    mount('')
    const sample = within(await screen.findByRole('list', { name: 'Sample public players' }))
    expect(sample.getByRole('link', { name: 'player-1' }))
      .toHaveAttribute('href', '/viewer/runs/run%20a%2Fsaved/players/player-1/career')
    expect(screen.getByText(/Enter two player IDs/)).toBeInTheDocument()
    expect(screen.queryByText(/Technique|Quality band|Power Rating/)).not.toBeInTheDocument()
  })

  it('retains explicit form apply, URL aliases and unrelated parameters without another roster request', async () => {
    api.getViewerPlayers.mockResolvedValue(comparisonRoster([
      comparisonPlayer('player-1'), comparisonPlayer('player-900'), comparisonPlayer('player-901'),
    ]))
    mount('keep=one&keep=two&player_a=player-1&b=player-900')
    await screen.findByRole('link', { name: 'Player player-900' })
    fireEvent.change(screen.getByLabelText('Player B ID'), { target: { value: 'player-901' } })
    expect(screen.getByText(/Apply the edited player IDs/)).toBeInTheDocument()
    expectHiddenPair()
    expect(api.getViewerPlayers).toHaveBeenCalledTimes(1)
    fireEvent.click(screen.getByRole('button', { name: 'Show player attributes' }))
    expect(await screen.findByRole('link', { name: 'Player player-901' })).toBeInTheDocument()
    expect(screen.getByLabelText('Current URL')).toHaveTextContent('keep=one&keep=two&playerA=player-1&playerB=player-901')
    fireEvent.click(screen.getByRole('button', { name: 'Back' }))
    expect(await screen.findByRole('link', { name: 'Player player-900' })).toBeInTheDocument()
    expect(screen.getByLabelText('Player B ID')).toHaveValue('player-900')
    fireEvent.click(screen.getByRole('button', { name: 'Forward' }))
    expect(await screen.findByRole('link', { name: 'Player player-901' })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Clear player IDs' }))
    expect(screen.getByLabelText('Player A ID')).toHaveValue('')
    expect(screen.getByLabelText('Player B ID')).toHaveValue('')
    expect(screen.getByLabelText('Current URL')).toHaveTextContent('keep=one&keep=two')
    expect(screen.getByLabelText('Current URL')).not.toHaveTextContent('playerA=')
    expectHiddenPair()
    expect(api.getViewerPlayers).toHaveBeenCalledTimes(1)
  })

  it('does not load latest public profiles at another selected week until the user changes context', async () => {
    setClock('2029/30', 4)
    mount()
    expect(await screen.findByText(/Latest player profiles are not shown in a historical view/)).toBeInTheDocument()
    expect(api.getViewerPlayers).not.toHaveBeenCalled()
    expect(screen.getByLabelText('Current Viewer week')).toHaveTextContent('2029/30 W4')
    fireEvent.click(screen.getByRole('button', { name: 'Use latest Saved week' }))
    await screen.findByRole('heading', { name: 'Input Comparison' })
    expect(screen.getByLabelText('Current Viewer week')).toHaveTextContent('2029/30 W9')
    fireEvent.click(screen.getByRole('button', { name: 'Past week' }))
    expectHiddenPair()
    expect(api.getViewerPlayers).toHaveBeenCalledTimes(1)
  })

  it.each(['2028/29', '2029/2031', '29/30'])('withholds profiles if selected season cannot be tied to the Saved clock (%s)', async season => {
    setClock(season, 9)
    mount()
    expect(await screen.findByText(/Latest player profiles are not shown in a historical view/)).toBeInTheDocument()
    expect(api.getViewerPlayers).not.toHaveBeenCalled()
    expectHiddenPair()
  })

  it('blocks stale data while a switched Product Run is loading and uses the new revision', async () => {
    mount()
    expect(await screen.findByRole('link', { name: 'Player player-900' })).toBeInTheDocument()
    const foreign = 'run b'
    api.getViewerOfficialRunContext.mockResolvedValue(comparisonContext({
      product_run_id: foreign, official_branch_id: 'branch b', saved_head_revision_id: 'r-b',
    }))
    let finish!: (value: ReturnType<typeof comparisonRoster>) => void
    api.getViewerPlayers.mockImplementation(() => new Promise(resolve => { finish = resolve }))
    act(() => writeViewerActiveProductRunId(foreign))
    await waitFor(() => expect(api.getViewerPlayers).toHaveBeenCalledWith(foreign, 'r-b'))
    expectHiddenPair()
    expect(screen.queryByRole('link', { name: 'Player player-900' })).not.toBeInTheDocument()
    await act(async () => finish(comparisonRoster([
      comparisonPlayer('player-1', 26), comparisonPlayer('player-900', 26),
    ], { product_run_id: foreign, viewer_branch_id: 'branch b' })))
    expect(await screen.findByRole('link', { name: 'Player player-900' }))
      .toHaveAttribute('href', '/viewer/runs/run%20b/players/player-900/career')
    expect(screen.getByLabelText('Input Comparison differences')).toHaveTextContent('Age difference0')
  })

  it.each([
    ['foreign roster branch', () => comparisonRoster(undefined, { viewer_branch_id: 'foreign' })],
    ['wrong saved week', () => comparisonRoster(undefined, { week: 5 })],
    ['null record', () => ({ ...comparisonRoster([comparisonPlayer('player-1')]), players: [null] })],
    ['duplicate identity', () => comparisonRoster([comparisonPlayer('player-1'), comparisonPlayer('player-1')])],
    ['bad public clock', () => comparisonRoster(undefined, { season_index: Number.NaN })],
    ['private extra property', () => comparisonRoster([{ ...comparisonPlayer('private'), hidden_traits: { potential_ceiling: 199 } } as ReturnType<typeof comparisonPlayer>])],
    ['non-redacted rating', () => comparisonRoster([{ ...comparisonPlayer('private'), current_ovr: 137 }])],
  ])('rejects %s without disclosure or partial results', async (_title, supplied) => {
    api.getViewerPlayers.mockResolvedValue(supplied())
    mount()
    expect(await screen.findByRole('alert')).toHaveTextContent('contains invalid public data')
    expectHiddenPair()
    expect(screen.queryByText('Player private')).not.toBeInTheDocument()
    expect(screen.queryByText('137')).not.toBeInTheDocument()
  })

  it('fails closed without a Saved revision, and does not issue GET without a Product Run', async () => {
    api.getViewerOfficialRunContext.mockResolvedValueOnce(comparisonContext({ saved_head_revision_id: undefined }))
    const view = mount()
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not verify the exact Saved Viewer Branch revision and week.')
    expect(api.getViewerPlayers).not.toHaveBeenCalled()
    view.unmount()
    act(() => clearViewerActiveProductRunId())
    vi.clearAllMocks()
    mount()
    expect(screen.getByText('Select a Product Run first.', { exact: false })).toBeInTheDocument()
    expect(api.getViewerOfficialRunContext).not.toHaveBeenCalled()
    expect(api.getViewerPlayers).not.toHaveBeenCalled()
  })

  it('localizes a verified Saved result without another API request, keeping the same names/IDs', async () => {
    const page = mount()
    await screen.findByRole('link', { name: 'Player player-900' })
    locale.value = 'cs'
    page.rerenderPage()
    expect(screen.getByRole('heading', { name: 'Prediktor zápasu' })).toBeInTheDocument()
    expect(screen.getByLabelText('ID hráče A')).toHaveValue('player-1')
    expect(screen.getByLabelText('Porovnání vstupů rozdíly')).toHaveTextContent('Rozdíl věku+5')
    expect(screen.getByRole('link', { name: 'Player player-900' })).toBeInTheDocument()
    expect(screen.getByText(/Neodhadujeme pravděpodobnost výhry/)).toBeInTheDocument()
    expect(api.getViewerPlayers).toHaveBeenCalledTimes(1)
  })
})
