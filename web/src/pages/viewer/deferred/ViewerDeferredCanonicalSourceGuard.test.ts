import hookSource from './useViewerDeferredSourceQueries.ts?raw'
import predictionSource from './ViewerPredictionDeferredPage.tsx?raw'
import rankingSource from './ViewerRankingDeferredPage.tsx?raw'
import statsSource from './ViewerStatsDeferredPage.tsx?raw'
import recordsStatsSource from '../stats/ViewerRecordsStatsLandingPage.tsx?raw'
import { viewerSource } from '../../../test/viewerSource'
import { expectSharedProductRun, expectTourDispatcher, expectTourProductRun } from '../../../test/viewerSourceReaders'
import archiveSource from './ViewerTourArchivePage.tsx?raw'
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

  it('uses Product Run identity on all shared deferred pages', () => {
    expectSharedProductRun(predictionSource, 'prediction')
    expectSharedProductRun(rankingSource, 'ranking')
    expectSharedProductRun(statsSource, 'stats')
    expectSharedProductRun(recordsStatsSource, 'records-stats')
    expectTourDispatcher(viewerSource('ViewerTourDeferredPage.tsx', tourSource))
    expectTourProductRun(matchCenterSource, 'matches')
    expectTourProductRun(archiveSource, 'archive')
  })
})
