import ts from 'typescript'
import { expect } from 'vitest'

import { code, nodes, viewerSource, withoutRanges } from './viewerSource'

const rankingValidators: Record<string, readonly string[]> = {
  'ViewerHomePage.tsx': [
    "import { currentRankingViewerBranch } from './rankings/currentOfficialRanking'",
  ],
  'deferred/ViewerNo1PublishedHistoryPage.tsx': [
    "import { legacyRankingSeasonLabel, validRankingHistory, } from '../rankings/rankingHistoryBrowsing'",
    "import { validViewerRankingDetail } from '../rankings/rankingSnapshotDetailBrowsing'",
  ],
}

function checkStaticImports(file: ts.SourceFile) {
  expect(nodes(file, ts.isCallExpression).some(node => ['import', 'require'].includes(code(node.expression))),
    `${file.fileName} dynamic dependencies`).toBe(false)
  expect(nodes(file, ts.isImportEqualsDeclaration).length, file.fileName).toBe(0)
  expect(nodes(file, ts.isExportDeclaration).some(node => node.moduleSpecifier), file.fileName).toBe(false)
}

// Home and No. 1 history reuse validators. The module, imported bindings and
// consumer are all fixed. Aliases, extra names and code in comments do not count.
export function sourceWithoutRankingValidators(file: ts.SourceFile): string {
  const { fileName: name, text: source } = file
  checkStaticImports(file)
  const imports = nodes(file, ts.isImportDeclaration).filter(node =>
    /\/(?:rankings|players-countries|calendar|tournaments|history-finals)\/|ViewerRun(?:Snapshots|PlayersCountries|Calendar|Tournaments|HistoryFinals)Page/
      .test((node.moduleSpecifier as ts.StringLiteral).text))
  expect(imports.map(code), `${name} run-scoped imports`).toEqual(rankingValidators[name] ?? [])
  if (rankingValidators[name]) {
    const calls = nodes(file, ts.isCallExpression).filter(call =>
      /^(?:currentRankingViewerBranch|legacyRankingSeasonLabel|validRankingHistory|validViewerRankingDetail)$/
        .test(code(call.expression)))
    expect(calls.map(code), name).toEqual(name === 'ViewerHomePage.tsx'
      ? ['currentRankingViewerBranch(contextQuery.data, normalizedActiveProductRunId)']
      : [
          'validViewerRankingDetail(data, runId, branchId, metadata.week_ordinal)',
          'validRankingHistory(historyQuery.data, runId, branchId)',
          'legacyRankingSeasonLabel(value)',
          'legacyRankingSeasonLabel(item.season_index)',
        ])
  }
  return withoutRanges(source, imports.map(node => ({ pos: node.getStart(), end: node.end })))
}

export function expectRankingHelper(name: string, source: string): void {
  const file = viewerSource(name, source)
  checkStaticImports(file)
  const imports = nodes(file, ts.isImportDeclaration)
  expect(imports.filter(node => node.importClause?.isTypeOnly).map(node => code(node.moduleSpecifier)), name)
    .toEqual(["'../../../api/types'"])
  const expected = name === 'currentOfficialRanking.ts'
    ? ["import { legacySeasonLabel, validViewerRankingDetail } from './rankingSnapshotDetailBrowsing'"]
    : []
  expect(imports.filter(node => !node.importClause?.isTypeOnly).map(code), name).toEqual(expected)
  expect(source, name).not.toMatch(/\b(?:fetch|request|use[A-Z]\w*|require)\s*\(|\/admin\b|<button\b/)
}

export function expectTourDispatcher(source: string): void {
  expect(source).not.toContain('useActiveViewerRunId')
  const file = viewerSource('ViewerTourDeferredPage.tsx', source)
  expect(file.statements.map(code), 'Tour routes must reach both verified Saved readers').toEqual([
    "import { ViewerTourArchivePage } from './ViewerTourArchivePage'",
    "import { ViewerSavedMatchCenterPage } from './ViewerSavedMatchCenterPage'",
    "import type { ViewerTourDeferredKind } from './viewerDeferredConfigs'",
    "export function ViewerTourDeferredPage({ kind }: { kind: ViewerTourDeferredKind }): JSX.Element { " +
      "if (kind === 'matches') return <ViewerSavedMatchCenterPage /> return <ViewerTourArchivePage kind={kind} /> }",
  ])
}

function component(file: ts.SourceFile, name: string, exported = true): ts.Block {
  const matches = file.statements.filter(ts.isFunctionDeclaration).filter(fn => fn.name?.text === name)
  expect(matches.length, name).toBe(1)
  const fn = matches[0]
  if (exported) expect(fn.modifiers?.some(mod => mod.kind === ts.SyntaxKind.ExportKeyword), name).toBe(true)
  if (!fn.body) throw new Error('Missing component body for ' + name)
  return fn.body
}

function directBindings(body: ts.Block): string[] {
  return body.statements.filter(ts.isVariableStatement).map(code)
}

function productReader(source: string, name: string, binding: string, exported = true) {
  expect(source).not.toContain('useActiveViewerRunId')
  const file = viewerSource(name + '.tsx', source)
  expect(nodes(file, ts.isImportDeclaration).map(code))
    .toContain("import { useActiveViewerProductRunId } from '../../../viewer/useActiveViewerProductRunId'")
  const body = component(file, name, exported)
  expect(directBindings(body), name).toContain(binding)
  return { file, body }
}

const sharedReaders = {
  prediction: 'ViewerPredictionDeferredPage',
  ranking: 'OtherRankingDeferredPage',
  stats: 'ViewerOtherStatsDeferredPage',
  'records-stats': 'ViewerRecordsStatsLandingPage',
}

export function expectSharedProductRun(source: string, scope: keyof typeof sharedReaders): void {
  const { file, body } = productReader(source, sharedReaders[scope], 'const productRunId = useActiveViewerProductRunId()',
    scope !== 'ranking' && scope !== 'stats')
  if (scope === 'ranking') {
    expect(component(file, 'ViewerRankingDeferredPage').statements.map(code)).toEqual([
      "if (kind === 'no1-history') return <ViewerNo1PublishedHistoryPage />",
      'return <OtherRankingDeferredPage kind={kind} />',
    ])
  }
  if (scope === 'stats') {
    expect(component(file, 'ViewerStatsDeferredPage').statements.map(code)).toEqual([
      "if (kind === 'title-leaders') return <ViewerPublishedTitleLeadersPage />",
      "if (kind === 'tournament-stats') return <ViewerPublishedTournamentStatsPage />",
      "if (kind === 'country-stats') return <ViewerSavedCountryStatsPage />",
      'return <ViewerOtherStatsDeferredPage kind={kind} />',
    ])
  }
  const allCalls = nodes(file, ts.isCallExpression).filter(node => code(node.expression) === 'useViewerDeferredSourceQueries')
  expect(allCalls.length, scope).toBe(1)
  const assignments = body.statements.filter(ts.isVariableStatement)
    .flatMap(stmt => stmt.declarationList.declarations.map(decl => decl.initializer))
  const queries = assignments.filter((call): call is ts.CallExpression =>
    !!call && ts.isCallExpression(call) && code(call.expression) === 'useViewerDeferredSourceQueries')
  expect(queries.map(code), scope).toEqual([`useViewerDeferredSourceQueries({ productRunId, kind, scope: '${scope}', })`])
}

export function expectPublishedProductRun(source: string, name: string, domain: 'player' | 'tournament') {
  const { body } = productReader(source, name, "const runId = useActiveViewerProductRunId()?.trim() ?? ''")
  const statements = directBindings(body)
  expect(statements, name).toContain('const context = useViewerOfficialRunContext(runId)')
  expect(statements, name).toContain(`const branchId = ${domain}ViewerBranch(context.data, runId)`)
}

function expectQuery(body: ts.Block, name: string, key: string, read: string, enabled: string) {
  const variables = body.statements.filter(ts.isVariableStatement).flatMap(stmt => [...stmt.declarationList.declarations])
  const queries = variables.filter(decl => code(decl.name) === name).map(decl => decl.initializer)
  expect(queries.length, key).toBe(1)
  const call = queries[0]
  if (!call || !ts.isCallExpression(call)) throw new Error('Expected a query for ' + key)
  expect(code(call.expression), key).toBe('useQuery')
  const [arg] = call.arguments
  if (call.arguments.length !== 1 || !ts.isObjectLiteralExpression(arg)) throw new Error('Expected query options')
  expect(arg.properties.map(code), key).toEqual([
    'queryKey: ' + key, 'queryFn: ' + read, 'enabled: ' + enabled, 'retry: false', 'refetchOnWindowFocus: false',
  ])
}

function expectMatchResult(file: ts.SourceFile) {
  const result = component(file, 'ResultMatches', false)
  expect(directBindings(result)).toContain("const invalidMatchScope = hasMatchScope && (!hasMatch || " +
    "uniqueParam(params, 'matchRun') !== runId || uniqueParam(params, 'matchBranch') !== branchId)")
  expectQuery(result, 'query', "['viewer-saved-match-result', runId, branchId, entry.event.event_id]",
    '() => getViewerTournamentResult(runId, entry.event.event_id)', '!invalidMatchScope')
}

export function expectTourProductRun(source: string, kind: 'matches' | 'archive'): void {
  const matches = kind === 'matches'
  const { file, body } = productReader(source, matches ? 'ViewerSavedMatchCenterPage' : 'ViewerTourArchivePage',
    "const runId = useActiveViewerProductRunId()?.trim() ?? ''")
  const statements = directBindings(body)
  const ready = matches ? 'ready' : 'validSource'
  const result = matches ? 'query' : 'archive'
  expect(statements, kind).toContain('const context = useViewerOfficialRunContext(runId)')
  expect(statements, kind).toContain('const branchId = tournamentViewerBranch(context.data, runId)')
  expect(statements, kind).toContain(
    `const ${ready} = Boolean(runId && branchId && !context.isPending && !context.isFetching && !context.isError)`)
  const key = matches ? 'viewer-saved-match-center-catalog' : 'viewer-tour-public-archive'
  expectQuery(body, result, `['${key}', runId, branchId]`,
    'async () => { const [calendar, history] = await Promise.all([ getViewerRunCalendar(runId), ' +
      'getViewerTournamentHistory(runId), ]) return { calendar, history } }', ready)
  if (matches) expectMatchResult(file)
  const calls = nodes(file, ts.isCallExpression).filter(call =>
    /^getViewer|^listViewer|^verifiedTournamentCatalog$/.test(code(call.expression)))
  expect(calls.map(code), kind).toEqual([
    ...(matches ? ['getViewerTournamentResult(runId, entry.event.event_id)'] : []),
    'getViewerRunCalendar(runId)',
    'getViewerTournamentHistory(runId)',
    `verifiedTournamentCatalog( ${result}.data.calendar, ${result}.data.history, runId, branchId ?? '', )`,
  ])
  const children = nodes(file, ts.isJsxSelfClosingElement).filter(el =>
    ['MatchCenterCatalog', 'ArchiveView', 'ResultMatches'].includes(code(el.tagName)))
  expect(children.map(el => code(el.tagName)), kind).toEqual(
    matches ? ['ResultMatches', 'MatchCenterCatalog'] : ['ArchiveView'])
  for (const child of children) {
    const binding = code(child.tagName) === 'ResultMatches' ? 'branchId={branchId}' : "branchId={branchId ?? ''}"
    const attrs = child.attributes.properties.map(code)
    expect(attrs.filter(attr => /^(?:runId|branchId|\{\.\.\.)/.test(attr))).toEqual(['runId={runId}', binding])
  }
}
