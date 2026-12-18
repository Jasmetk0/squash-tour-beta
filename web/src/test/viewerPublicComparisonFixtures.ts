import type { ViewerPlayer, ViewerPlayers } from '../api/types'

export const comparisonRun = 'run a/saved'
export const comparisonBranch = 'viewer-branch-a'
export const comparisonRevision = 'saved-head-a'

export function comparisonContext(overrides: Record<string, unknown> = {}) {
  return {
    product_run_id: comparisonRun,
    official_branch_id: comparisonBranch,
    saved_head_revision_id: comparisonRevision,
    current_season: 2029,
    current_week: 9,
    resolution_version: 'viewer_saved_revision_v2',
    ...overrides,
  }
}

export function comparisonPlayer(id: string, age = 25): ViewerPlayer {
  return {
    player_id: id, name: 'Player ' + id, country_code: 'EGY',
    age, status: 'active', identity_source: 'initial_world',
    tour_entry_season_index: null, tour_entry_week: null,
    current_ovr: null, potential_ovr: null, current_form: null,
    match_sharpness: null, long_term_fatigue: null,
  }
}

export function comparisonRoster(
  players = [comparisonPlayer('player-1', 30), comparisonPlayer('player-900')],
  overrides: Partial<ViewerPlayers> = {},
): ViewerPlayers {
  const active = players.filter(player => player.status === 'active').length
  return {
    schema_version: 'viewer_players.v1', product_run_id: comparisonRun,
    viewer_branch_id: comparisonBranch, season_index: 29, week: 9,
    player_count: players.length, active_player_count: active,
    retired_player_count: players.length - active, players, ...overrides,
  }
}
