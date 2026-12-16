import { describe, expect, it, vi } from 'vitest'

import {
  getViewerCountries, getViewerOfficialRankingHistoryDetail, getViewerPlayers, getViewerRunCalendar,
  getViewerTournamentHistory, getViewerTournamentResult, listRunContainers, listViewerOfficialRankingHistory,
} from '../api/client'
import topbar from '../components/ViewerTopbar.tsx?raw'
import roster from '../pages/ViewerRunPlayersCountriesPage.tsx?raw'
import home from '../pages/viewer/ViewerHomePage.tsx?raw'
import browser from '../pages/viewer/ViewerRunBrowserPage.tsx?raw'
import no1 from '../pages/viewer/deferred/ViewerNo1PublishedHistoryPage.tsx?raw'
import titles from '../pages/viewer/deferred/ViewerPublishedTitleLeadersPage.tsx?raw'
import tournaments from '../pages/viewer/deferred/ViewerPublishedTournamentStatsPage.tsx?raw'
import countries from '../pages/viewer/deferred/ViewerSavedCountryStatsPage.tsx?raw'
import prediction from '../pages/viewer/deferred/ViewerPredictionDeferredPage.tsx?raw'
import matches from '../pages/viewer/deferred/ViewerSavedMatchCenterPage.tsx?raw'
import archive from '../pages/viewer/deferred/ViewerTourArchivePage.tsx?raw'
import dispatcher from '../pages/viewer/deferred/ViewerTourDeferredPage.tsx?raw'
import ranking from '../pages/viewer/rankings/currentOfficialRanking.ts?raw'
import { localActions } from './viewerLocalActions'
import { viewerSource } from './viewerSource'
import { expectLocalViewerActions, navigationCopy, sourceForWriteCheck } from './viewerSourceControls'
import {
  expectPublishedProductRun, expectRankingHelper, expectSharedProductRun, expectTourDispatcher, expectTourProductRun,
  sourceWithoutRankingValidators,
} from './viewerSourceReaders'

const actions = (name: string) => (source: string) => expectLocalViewerActions(viewerSource(name, source))
const edits = (name: string) => (source: string) => sourceForWriteCheck(viewerSource(name, source))
const imports = (name: string) => (source: string) => sourceWithoutRankingValidators(viewerSource(name, source))

type Check = readonly [source: string, inspect: (source: string) => void]
const guards = {
  runControl: [browser, actions('ViewerRunBrowserPage.tsx')],
  runQuery: [browser, edits('ViewerRunBrowserPage.tsx')],
  playerControl: [roster, actions('ViewerRunPlayersCountriesPage.tsx')],
  playerQuery: [roster, edits('ViewerRunPlayersCountriesPage.tsx')],
  homeImports: [home, imports('ViewerHomePage.tsx')],
  no1Imports: [no1, imports('deferred/ViewerNo1PublishedHistoryPage.tsx')],
  ranking: [ranking, source => expectRankingHelper(viewerSource('currentOfficialRanking.ts', source))],
  publishedNo1: [no1, source => expectPublishedProductRun(source, { name: 'ViewerNo1PublishedHistoryPage', domain: 'player' })],
  titles: [titles, source => expectPublishedProductRun(source, { name: 'ViewerPublishedTitleLeadersPage', domain: 'tournament' })],
  tournaments: [tournaments, source => expectPublishedProductRun(source, { name: 'ViewerPublishedTournamentStatsPage', domain: 'tournament' })],
  countries: [countries, source => expectPublishedProductRun(source, { name: 'ViewerSavedCountryStatsPage', domain: 'player' })],
  prediction: [prediction, source => expectSharedProductRun(source, 'prediction')],
  dispatcher: [dispatcher, source => expectTourDispatcher(viewerSource('ViewerTourDeferredPage.tsx', source))],
  matches: [matches, source => expectTourProductRun(source, 'matches')],
  archive: [archive, source => expectTourProductRun(source, 'archive')],
} satisfies Record<string, Check>

type SourceEdit = [name: string, from: string, to: string]
type Mutation = [name: string, check: Check, from: string, to: string]

function mutationsFor(check: Check, edits: readonly SourceEdit[]): Mutation[] {
  return edits.map(([name, from, to]) => [name, check, from, to])
}

const clearAction = 'onClick={clear}'
const searchType = 'type="search"'
const historyPageSize = 'const PAGE_SIZE = 10'

// Each group shares the same source and inspection as its positive control.
// Mutate only in-memory copies. Require a unique anchor and an assertion failure.
const mutations: Mutation[] = [
  ...mutationsFor(guards.runControl, [
    ['added control', '{t.search}', '{t.search}<button type="button">Delete</button>'],
    ['changed click', clearAction, 'onClick={saveRun}'],
    ['changed visible label', '{t.clear}', 'Save changes'],
    ['spread override', clearAction, 'onClick={clear} {...other}'],
    ['input submit', searchType, "type={'submit'}"],
    ['extra form target', searchType, 'type="search" {...other}'],
    ['native POST', 'onSubmit={submit}', 'method="post" onSubmit={submit}'],
    ['unreachable preventDefault', 'event.preventDefault()', 'return; event.preventDefault()'],
    ['hidden handler call', "setDraft('')", "setDraft(''); persist()"],
  ]),
  ...mutationsFor(guards.runQuery, [
    ['client delete', 'next.delete(QUERY_KEY)', 'apiClient.delete(QUERY_KEY)'],
    ['query type swap', 'new URLSearchParams(previous)', 'apiClient'],
    ['constructor import', 'import { useEffect,',
      "import { Writer as URLSearchParams } from './writer'; import { useEffect,"],
    ['constructor alias', 'const next = new URLSearchParams(previous)',
      'const URLSearchParams = Writer; const next = new URLSearchParams(previous)'],
    ['receiver reassignment', 'if (nextQuery)', 'next.delete = writer.remove; if (nextQuery)'],
    ['extra client write', 'next.delete(PAGE_KEY)', 'next.delete(PAGE_KEY); writer.delete(PAGE_KEY)'],
  ]),
  ...mutationsFor(guards.playerControl, [
    ['roster jump posts', 'onSubmit={submitJump}', 'onSubmit={postJump}'],
    ['roster GET alias', 'getViewerCountries,', 'save as getViewerCountries,'],
  ]),
  ['roster URL alias', guards.playerQuery, "next.delete('country')", "writer.delete('country')"],
  ...mutationsFor(guards.homeImports, [
    ['validator alias', '{ currentRankingViewerBranch }', '{ unsafe as currentRankingViewerBranch }'],
    ['wrong Home Run', 'currentRankingViewerBranch(contextQuery.data, normalizedActiveProductRunId)',
      'currentRankingViewerBranch(contextQuery.data, activeRunId)'],
  ]),
  ['wrong published branch', guards.publishedNo1, 'playerViewerBranch(context.data, runId)', 'playerViewerBranch(context.data, old)'],
  ...mutationsFor(guards.no1Imports, [
    ['wrong validator', '../rankings/rankingHistoryBrowsing', '../rankings/other'],
    ['run page import', historyPageSize, "import '../../ViewerRunCalendarPage'; const PAGE_SIZE = 10"],
    ['dynamic page import', historyPageSize, "void import('../../ViewerRunCalendarPage'); const PAGE_SIZE = 10"],
  ]),
  ['transitive client', guards.ranking, "from '../../../api/types'", "from '../../../api/client'"],
  ['wrong shared Run', guards.prediction, 'productRunId,\n    kind,', 'productRunId: legacy,\n    kind,'],
  ['wrong Tour branch', guards.dispatcher, "kind === 'matches'", "kind !== 'matches'"],
  ['legacy Run', guards.matches, "runId = useActiveViewerProductRunId()", "runId = useActiveViewerRunId()"],
  ...mutationsFor(guards.archive, [
    ['dead binding', "const runId = useActiveViewerProductRunId()?.trim() ?? ''",
      "const runId = old; function unused() { const runId = useActiveViewerProductRunId()?.trim() ?? '' }"],
    ['extra stale reader', 'const validSource =', 'getViewerRunCalendar(previous); const validSource ='],
    ['missing branch identity', 'enabled: validSource', 'enabled: true'],
    ['stale cache', "'viewer-tour-public-archive', runId, branchId", "'viewer-tour-public-archive', oldRun, branchId"],
  ]),
  ...mutationsFor(guards.matches, [
    ['stale history', 'getViewerTournamentHistory(runId)', 'getViewerTournamentHistory(previous)'],
    ['query override', 'enabled: ready', 'enabled: ready, ...other'],
    ['cross-Run result', 'getViewerTournamentResult(runId,', 'getViewerTournamentResult(other,'],
    ['wrong result scope', 'enabled: !invalidMatchScope', 'enabled: true'],
    ['cross-branch prop', 'entry={selected} runId={runId} branchId={branchId}',
      'entry={selected} runId={runId} branchId={other}'],
  ]),
]

describe('Viewer guard regressions on real source', () => {
  it.each(Object.entries(guards))('accepts the unmodified %s source', (_, [source, inspect]) => {
    inspect(source)
  })

  it.each(mutations)('rejects %s', (_, [source, inspect], from, to) => {
    expect(source.split(from)).toHaveLength(2)
    const changed = source.replace(from, to)
    expect(changed).not.toBe(source)
    expect(() => inspect(changed)).toThrow(expect.objectContaining({ name: 'AssertionError' }))
  })

  it('keeps comment-like Admin text in visible navigation copy', () => {
    const comment = '// navbar search, without adding another search page or affecting Admin.'
    expect(topbar).toContain(comment)
    expect(navigationCopy('ViewerTopbar.tsx', topbar)).not.toContain(comment)
    const label = '<span>Viewer ' + comment + '</span>'
    const changed = topbar.replace(comment, 'const label = ' + label)
    expect(navigationCopy('ViewerTopbar.tsx', changed)).toContain(label)
  })

  it('keeps the raw control ban for unreviewed pages', () => {
    expect(() => actions('NewPage.tsx')(browser)).toThrow()
  })

  it('rejects an unnormalized deferred alias instead of silently losing the page', () => {
    expect(() => viewerSource('./deferred/ViewerNo1PublishedHistoryPage.tsx', no1)).toThrow('Non-canonical')
  })

  it('rejects malformed source before reading partial controls', () => {
    expect(() => viewerSource('broken.tsx', browser + '<button')).toThrow('must parse completely')
  })
})

// The eight allowlisted reader names are useful only while their implementations
// remain reads. Exercise the installed client, intercepting just its HTTP boundary.
const run = 'run/a #1'
const prefix = '/viewer/runs/run%2Fa%20%231'
const readers: [string, string, () => Promise<unknown>][] = [
  ['listRunContainers', '/run-containers', listRunContainers],
  ['getViewerRunCalendar', prefix + '/calendar', () => getViewerRunCalendar(run)],
  ['getViewerPlayers', prefix + '/players', () => getViewerPlayers(run)],
  ['getViewerCountries', prefix + '/countries', () => getViewerCountries(run)],
  ['getViewerTournamentHistory', prefix + '/tournaments', () => getViewerTournamentHistory(run)],
  ['getViewerTournamentResult', prefix + '/tournaments/E%2F1/result', () => getViewerTournamentResult(run, 'E/1')],
  ['listViewerOfficialRankingHistory', prefix + '/rankings/history', () => listViewerOfficialRankingHistory(run)],
  ['getViewerOfficialRankingHistoryDetail', prefix + '/rankings/history/6', () => getViewerOfficialRankingHistoryDetail(run, 6)],
]

async function expectBodylessRead(path: string, read: () => Promise<unknown>, reply: () => Response) {
  const request = vi.spyOn(globalThis, 'fetch')
  try {
    request.mockResolvedValue(reply())
    await read()
    expect(request).toHaveBeenCalledTimes(1)
    const [url, options] = request.mock.calls[0]
    const sent = new Request(url, options)
    expect(sent.url).toBe('http://127.0.0.1:8000' + path)
    expect(sent.method).toBe('GET')
    expect(sent.body).toBeNull()
  } finally {
    request.mockRestore()
  }
}

describe('Viewer local action transport', () => {
  it('exercises every approved client binding', () => {
    const bindings = Object.values(localActions).flatMap(page => {
      const names = page.readers.match(/^import \{ (.+) \} from /)?.[1] ?? ''
      return names.split(',').map(name => name.trim()).filter(Boolean)
    })
    expect([...new Set(bindings)].sort()).toEqual(readers.map(([name]) => name).sort())
  })

  it.each(readers)('%s sends one bodyless GET', async (_, path, read) => {
    await expectBodylessRead(path, read, () => new Response('{}', { status: 200 }))
  })

  it('restores fetch even when preparing the response fails', async () => {
    const before = globalThis.fetch
    const failure = new Error('Interrupted response setup')
    const read = vi.fn(async () => null)
    await expect(expectBodylessRead('/run-containers', read, () => { throw failure })).rejects.toBe(failure)
    expect(read).not.toHaveBeenCalled()
    expect(globalThis.fetch).toBe(before)
  })

  it('restores fetch when the client rejects a response', async () => {
    const before = globalThis.fetch
    await expect(expectBodylessRead('/run-containers', listRunContainers,
      () => new Response('Rejected read', { status: 503 }))).rejects.toThrow('Rejected read')
    expect(globalThis.fetch).toBe(before)
  })
})
