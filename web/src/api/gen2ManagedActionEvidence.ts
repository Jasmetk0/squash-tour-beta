import {record} from './gen2Managed'

type DisplayMatch = {
  match_id: string; slot: number | null; player_a_id: string; player_b_id: string; winner_player_id: string; rally_count: number
}
type DisplayResult = {player_id: string; main_points: number; qualification_points: number; stage: string}
type DisplayEdition = {matches: readonly DisplayMatch[]; results: readonly DisplayResult[]}

const invalid = () => new Error('Managed Tour action edition evidence is incomplete or inconsistent')
const id = (value: unknown): value is string => typeof value === 'string' && value.trim().length > 0
const int = (value: unknown, min: number): value is number =>
  typeof value === 'number' && Number.isSafeInteger(value) && value >= min

/**
 * Read only the display subset of the authenticated response. A closed Edition
 * need not appear in the live Draw set. Do not infer a slot from its match ID or
 * assert that signed historical players are present in the current roster.
 */
export function readManagedActionEvidence(value: unknown): ReadonlyMap<string, DisplayEdition> {
  if (!record(value)) throw invalid()
  const editions = new Map<string, DisplayEdition>()
  for (const [editionId, edition] of Object.entries(value)) {
    if (!id(editionId) || !record(edition) || !Array.isArray(edition.matches) || !Array.isArray(edition.results)) throw invalid()
    const matchIds = new Set<string>()
    const matches = edition.matches.map((row: unknown): DisplayMatch => {
      if (!record(row) || !id(row.match_id) || matchIds.has(row.match_id)
        || !(row.slot === null || int(row.slot, 1)) || !int(row.rally_count, 0)
        || !id(row.player_a_id) || !id(row.player_b_id) || row.player_a_id === row.player_b_id
        || (row.winner_player_id !== row.player_a_id && row.winner_player_id !== row.player_b_id)) throw invalid()
      matchIds.add(row.match_id)
      return {
        match_id: row.match_id, slot: row.slot, player_a_id: row.player_a_id, player_b_id: row.player_b_id,
        winner_player_id: row.winner_player_id, rally_count: row.rally_count,
      }
    })
    const players = new Set<string>()
    const results = edition.results.map((row: unknown): DisplayResult => {
      if (!record(row) || row.edition_id !== editionId || !id(row.player_id) || players.has(row.player_id)
        || !int(row.main_points, 0) || !int(row.qualification_points, 0)
        || !Number.isSafeInteger(row.main_points + row.qualification_points) || !id(row.stage)) throw invalid()
      players.add(row.player_id)
      return {player_id: row.player_id, stage: row.stage, main_points: row.main_points,
        qualification_points: row.qualification_points}
    })
    editions.set(editionId, {matches, results})
  }
  return editions
}
