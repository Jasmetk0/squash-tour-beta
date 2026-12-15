// Positive review of local Viewer actions. Keep the label with its event handler,
// owning component and GET imports. New controls require explicit source review.

// Run browser search and local pagination.
const runsSearch = `type="submit">{t.search}`
const runsClear = `type="button" onClick={clear} disabled={!draft && !query && !ambiguousQuery && !ambiguousPage}>{t.clear}`
const runsFirst = `type="button" onClick={() => updateUrl(query, null)}>{t.firstPage}`
const runsPrevious = `type="button" disabled={page === 1} onClick={() => updateUrl(query, page - 1)}>{t.previous}`
const runsNext = `type="button" disabled={page === count} onClick={() => updateUrl(query, page + 1)}>{t.next}`

// Roster and profile controls use local pagination or GET retries.
const retryContextLocal = `type="button" onClick={refetch}>{l('Retry read (GET)', 'Načíst znovu (GET)')}`
const retryQueryLocal = `type="button" onClick={() => void query.refetch()}>{l('Retry read (GET)', 'Načíst znovu (GET)')}`
const playersClear = `type="button" onClick={clear}>{l('Clear filters', 'Vymazat filtry')}`
const playersFirst = `type="button" disabled={page === 1} onClick={() => go(1)}>{l('First', 'První')}`
const playersPrevious = `type="button" disabled={page === 1} onClick={() => go(page - 1)}>{l('Previous', 'Předchozí')}`
const playersNext = `type="button" disabled={page === pages} onClick={() => go(page + 1)}>{l('Next', 'Další')}`
const playersLast = `type="button" disabled={page === pages} onClick={() => go(pages)}>{l('Last', 'Poslední')}`
const playersJump = `type="submit">{l('Go', 'Přejít')}`
const retryPlayers = `type="button" onClick={() => void playersQuery.refetch()}>{l('Retry read (GET)', 'Načíst znovu (GET)')}`
const retryRefetch = `type="button" onClick={() => void refetch()}>Retry read (GET)`
const retryBoth = `type="button" onClick={() => { void countriesQuery.refetch(); void playersQuery.refetch() }}>Retry read (GET)`
const retryCountry = `type="button" onClick={retry}>{l('Retry read (GET)', 'Načíst znovu (GET)')}`
const playersFirstPage = `type="button" onClick={() => go(1)}>{l('First page', 'První stránka')}`

// Deferred catalogs and read-only ranking history.
const countriesClear = `type="button" onClick={() => { setSearch(''); setSort('country'); setPage(1) }}>{t('clear')}`
const previous = `type="button" disabled={currentPage === 1} onClick={() => setPage(n => Math.max(1, n - 1))}>{t('previous')}`
const next = `type="button" disabled={currentPage === pages} onClick={() => setPage(n => Math.min(pages, n + 1))}>{t('next')}`
const retryContext = `type="button" onClick={() => void context.refetch()}>{t('retry')}`
const retryQuery = `type="button" onClick={() => void query.refetch()}>{t('retry')}`
const hostingReset = `type="button" onClick={reset}>{t('reset')}`
const currentPrevious = `type="button" disabled={currentPage === 1} onClick={() => setPage(currentPage - 1)}>{t('previous')}`
const currentNext = `type="button" disabled={currentPage === pages} onClick={() => setPage(currentPage + 1)}>{t('next')}`
const retryCalendar = `type="button" onClick={() => void calendarQuery.refetch()}>{t('retry')}`
const no1Inspect = `type="button" onClick={() => setInspect(value => !value)}>{inspect ? t('hide') : t('inspect')}`
const retryDetail = `type="button" onClick={() => void detail.refetch()}>{t('retry')}`
const retryHistory = `type="button" onClick={() => void historyQuery.refetch()}>{t('retry')}`
const onClear = `type="button" onClick={onClear}>{t('clear')}`
const onPrevious = `type="button" disabled={currentPage === 1} onClick={() => onPage(n => Math.max(1, n - 1))}>{t('previous')}`
const onNext = `type="button" disabled={currentPage === pages} onClick={() => onPage(n => Math.min(pages, n + 1))}>{t('next')}`
const reset = `type="button" onClick={reset}>{t('clear')}`
const clear = `type="button" onClick={clear}>{t('clear')}`
const clearReset = `type="button" onClick={clear}>{t('reset')}`

// Match Center query filters and selection.
const clearResultFilters = `type="button" onClick={clearResultFilters}>{t('clearMatch')}`
const onClearMatch = `type="button" onClick={onClear}>{t('clearMatch')}`
const currentBack = `type="button" disabled={current === 1} onClick={() => onPage(Math.max(1, current - 1))}>{t('previous')}`
const currentForward = `type="button" disabled={current === pages} onClick={() => onPage(Math.min(pages, current + 1))}>{t('next')}`
const clearCatalog = `type="button" onClick={clearCatalog}>{t('clear')}`
const chooseEvent = `type="button" onClick={() => selectEvent(event.event_id)}>{t('view')}`
const catalogPrevious = `type="button" disabled={current === 1} onClick={() => changeCatalog('eventPage', String(current - 1), '1')}>{t('previous')}`
const catalogNext = `type="button" disabled={current === pages} onClick={() => changeCatalog('eventPage', String(current + 1), '1')}>{t('next')}`
const clearEvent = `type="button" onClick={() => selectEvent(null)}>{t('clearSelection')}`
const previousVisible = `type="button" disabled={visiblePage === 1} onClick={() => setPage(n => Math.max(1, n - 1))}>{t('previous')}`
const nextVisible = `type="button" disabled={visiblePage === pages} onClick={() => setPage(n => Math.min(pages, n + 1))}>{t('next')}`

// H2H selection, local analysis and Tour archive filters.
const retry = `type="button" onClick={retry}>{t('retry')}`
const removeFromH2H = `type="button" aria-label={t('remove') + ': ' + (event.event_name || event.event_id) + ' (' + event.event_id + ')'} onClick={() => toggle(event.event_id, false)}>{t('remove')}`
const previousCurrent = `type="button" disabled={current === 1} onClick={() => setPage(n => Math.max(1, n - 1))}>{t('previous')}`
const nextCurrent = `type="button" disabled={current === pages} onClick={() => setPage(n => Math.min(pages, n + 1))}>{t('next')}`
const analyzeH2H = `type="button" disabled={!canSubmit} onClick={() => setSubmitted({ a: a.trim(), b: b.trim(), ids: [...selectedIds], })}>{t('analyze')}`
const clearH2H = `type="button" onClick={() => { setSelectedIds([]); setSubmitted(null) }}>{t('clear')}`
const retrySource = `type="button" onClick={() => void source.refetch()}>{t('retry')}`
const clearArchive = `type="button" onClick={() => setFilter(() => { setSeason('all'); setCategory('all'); setQuery('') })}>{t('clear')}`
const retryArchive = `type="button" onClick={() => void archive.refetch()}>{t('retry')}`

type LocalActionPlan = {
  buttons: Record<string, readonly string[]>
  readers: string
  handlers: readonly string[]
}

const pageButtons = [playersFirst, playersPrevious, playersNext, playersLast]
const retries = [retryContext, retryQuery, retryQuery]
const archiveReaders = "import { getViewerRunCalendar, getViewerTournamentHistory } from '../../../api/client'"

export const localActions: Readonly<Record<string, LocalActionPlan>> = {
  'ViewerRunBrowserPage.tsx': {
    buttons: {
      ViewerRunBrowserPage: [runsSearch, runsClear, runsFirst, runsPrevious, runsNext],
    },
    readers: "import { listRunContainers } from '../../api/client'",
    handlers: [
      'updateUrl → setParams, next.set, next.delete, next.set, String, next.delete',
      'submit → event.preventDefault, updateUrl, draft.trim',
      'clear → setDraft, updateUrl',
    ],
  },
  'ViewerRunPlayersCountriesPage.tsx': {
    buttons: {
      ViewerRunPlayersPage: [retryContextLocal, retryQueryLocal, retryQueryLocal, playersClear, ...pageButtons, playersJump],
      ViewerRunPlayerCareerPage: [retryContextLocal, retryPlayers, retryPlayers],
      ViewerRunCountriesPage: [retryRefetch, retryBoth, retryBoth],
      ViewerRunCountryDetailPage: [retryContextLocal, retryCountry, retryCountry, playersFirstPage, ...pageButtons],
    },
    readers: "import { getViewerCountries, getViewerPlayers } from '../api/client'",
    handlers: [
      'change → setParams, runPlayerKeys.forEach, next.delete, next.delete, next.delete, next.delete, next.set',
      'clear → setParams, runPlayerKeys.forEach, next.delete',
      'go → setParams, next.delete, next.set, String',
      'submitJump → event.preventDefault, parsePlayerDirectoryPage, setBadJump, setJump, setBadJump, go',
      'go → setParams, next.delete, next.set, String',
      'retry → countriesQuery.refetch, playersQuery.refetch',
    ],
  },
  'deferred/ViewerAllCountriesPage.tsx': {
    buttons: {
      CountryDirectory: [countriesClear, previous, next],
      ViewerAllCountriesPage: retries,
    },
    readers: "import { getViewerCountries } from '../../../api/client'",
    handlers: [],
  },
  'deferred/ViewerHostingNationsPage.tsx': {
    buttons: {
      HostingDirectory: [hostingReset, currentPrevious, currentNext],
      ViewerHostingNationsPage: [retryContext, retryCalendar, retryCalendar],
    },
    readers: "import { getViewerRunCalendar } from '../../../api/client'",
    handlers: [
      'reset → setSeason, setStatus, setSearch, setPage',
    ],
  },
  'deferred/ViewerNo1PublishedHistoryPage.tsx': {
    buttons: {
      PublishedLeader: [no1Inspect, retryDetail, retryDetail],
      PublishedNo1Browser: [retryHistory, retryHistory],
      No1VerifiedHistory: [onClear, onPrevious, onNext],
      ViewerNo1PublishedHistoryPage: [retryContext],
    },
    readers: "import { getViewerOfficialRankingHistoryDetail, listViewerOfficialRankingHistory, } from '../../../api/client'",
    handlers: [],
  },
  'deferred/ViewerPublishedTitleLeadersPage.tsx': {
    buttons: {
      Leaderboard: [reset, currentPrevious, currentNext],
      ViewerPublishedTitleLeadersPage: retries,
    },
    readers: archiveReaders,
    handlers: [
      'reset → setSeason, setCategory, setSearch, setPage',
    ],
  },
  'deferred/ViewerPublishedTournamentStatsPage.tsx': {
    buttons: {
      TournamentStats: [clear, previous, next],
      ViewerPublishedTournamentStatsPage: retries,
    },
    readers: archiveReaders,
    handlers: [
      'clear → setSeason, setCategory, setHost, setPage',
    ],
  },
  'deferred/ViewerSavedCountryStatsPage.tsx': {
    buttons: {
      CountryStatsDirectory: [clearReset, previous, next],
      ViewerSavedCountryStatsPage: retries,
    },
    readers: "import { getViewerCountries } from '../../../api/client'",
    handlers: [
      'clear → setSearch, setCohort, setSort, setPage',
    ],
  },
  'deferred/ViewerSavedMatchCenterPage.tsx': {
    buttons: {
      ResultMatches: [clearResultFilters, retryQuery, retryQuery, clearResultFilters],
      SavedMatchRows: [onClearMatch, onClear, currentBack, currentForward],
      MatchCenterCatalog: [clearCatalog, chooseEvent, catalogPrevious, catalogNext, clearEvent, clearEvent],
      ViewerSavedMatchCenterPage: retries,
    },
    readers: "import { getViewerRunCalendar, getViewerTournamentHistory, getViewerTournamentResult } from '../../../api/client'",
    handlers: [
      'changeResult → setParams, update',
      'clearResultFilters → changeResult, resultFilterKeys.forEach, next.delete',
      'changeCatalog → setUrlParams, next.delete, next.delete, next.set',
      'clearCatalog → setUrlParams, next.delete',
      'selectEvent → setUrlParams, resultFilterKeys.forEach, next.delete, next.set, next.set, next.set, next.delete',
    ],
  },
  'deferred/ViewerSavedPlayerDirectoriesPage.tsx': {
    buttons: {
      VerifiedPlayerDirectory: [reset, previousVisible, nextVisible],
      ViewerSavedPlayerDirectoriesPage: retries,
    },
    readers: "import { getViewerPlayers } from '../../../api/client'",
    handlers: [
      'reset → setSearch, setCountry, setOrigin, setSort, setPage',
    ],
  },
  'deferred/ViewerSelectedPublishedH2HPage.tsx': {
    buttons: {
      H2HReport: [retry, retry],
      PublishedH2HCatalog: [removeFromH2H, previousCurrent, nextCurrent, analyzeH2H, clearH2H],
      ViewerSelectedPublishedH2HPage: [retryContext, retrySource, retrySource],
    },
    readers: "import { getViewerRunCalendar, getViewerTournamentHistory, getViewerTournamentResult, } from '../../../api/client'",
    handlers: [
      'retry → Promise.all, queries.map, query.refetch',
      'toggle → setSelectedIds, old.includes, old.filter, setSubmitted',
    ],
  },
  'deferred/ViewerTourArchivePage.tsx': {
    buttons: {
      ArchiveView: [clearArchive, previousVisible, nextVisible],
      ViewerTourArchivePage: [retryContext, retryArchive, retryArchive],
    },
    readers: archiveReaders,
    handlers: [
      'setFilter → apply, setPage',
    ],
  },
}
