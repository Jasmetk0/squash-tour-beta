import source from './ViewerH2HSubroutePage.tsx?raw'

import { describe, expect, it } from 'vitest'

describe('Viewer H2H canonical metadata source guard', () => {
  it('uses only the verified Saved context for unavailable global leaderboards', () => {
    expect(source).toContain('useViewerOfficialRunContext(productRunId)')
    expect(source).toContain('playerViewerBranch(context.data, productRunId)')
    expect(source).toContain('context.isError || !branch')
    expect(source).toContain('useActiveViewerProductRunId')
  })

  it('does not request unqualified player, ranking or event evidence', () => {
    for (const forbiddenLegacyReader of [
      'getViewerPlayers',
      'useViewerDeferredSourceQueries',
      'ViewerSamplePlayersList',
      'listRunPlayers',
      'getRunStatusSummary(',
      'listEvents(',
      'listRankingSnapshots(',
      'listRaceSnapshots(',
      'getFinalsSummary(',
      'getRun(',
    ]) {
      expect(source).not.toContain(forbiddenLegacyReader)
    }
  })
})
