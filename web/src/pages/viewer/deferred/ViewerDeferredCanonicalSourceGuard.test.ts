import h2hSource from './ViewerH2HSubroutePage.tsx?raw'
import countrySource from './ViewerCountriesDeferredPage.tsx?raw'
import hookSource from './useViewerDeferredSourceQueries.ts?raw'
import predictionSource from './ViewerPredictionDeferredPage.tsx?raw'
import rankingSource from './ViewerRankingDeferredPage.tsx?raw'
import statsSource from './ViewerStatsDeferredPage.tsx?raw'
import recordsStatsSource from '../stats/ViewerRecordsStatsLandingPage.tsx?raw'
import tourArchiveSource from './ViewerTourArchivePage.tsx?raw'
import matchCenterSource from './ViewerSavedMatchCenterPage.tsx?raw'
import tourSource from './ViewerTourDeferredPage.tsx?raw'

import { describe, expect, it } from 'vitest'

describe('Viewer deferred canonical source guard', () => {
  it('uses only Saved-Revision/publication readers in the shared deferred hook', () => {
    for (const canonicalReader of [
      'getViewerRunCalendar',
      'getViewerTournamentHistory',
      'listViewerOfficialRankingHistory',
      'getViewerFinalsRace',
    ]) {
      expect(hookSource).toContain(canonicalReader)
    }

    for (const legacyReader of [
      'getRun(',
      'getRunStatusSummary(',
      'listEvents(',
      'listRankingSnapshots(',
      'listRaceSnapshots(',
      'getFinalsSummary(',
    ]) {
      expect(hookSource).not.toContain(legacyReader)
    }
  })

  it('does not use legacy nation or event totals as a Saved country feature', () => {
    for (const name of ['listRunNations', 'getRunStatusSummary', 'listEvents', 'listRankingSnapshots', 'listRaceSnapshots']) {
      expect(countrySource).not.toContain(name)
    }
  })

  it('does not use a raw player sample or an event count as an all-time H2H source', () => {
    for (const name of ['getViewerPlayers', 'ViewerSamplePlayersList', 'useViewerDeferredSourceQueries']) {
      expect(h2hSource).not.toContain(name)
    }
    expect(h2hSource).toContain("if (kind === 'rivalries') return <ViewerSelectedPublishedH2HPage />")
  })

  it('uses Product Run identity on all shared deferred pages', () => {
    expect(tourSource).toContain("if (kind === 'matches') return <ViewerSavedMatchCenterPage />")
    expect(tourSource).toContain('return <ViewerTourArchivePage kind={kind} />')
    expect(tourSource).not.toContain('useActiveViewerRunId')
    for (const source of [predictionSource, rankingSource, statsSource, tourArchiveSource, matchCenterSource, recordsStatsSource, countrySource, h2hSource]) {
      expect(source).toContain('useActiveViewerProductRunId')
      expect(source).not.toContain('useActiveViewerRunId')
    }
  })
})
