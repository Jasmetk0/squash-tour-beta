import type {GlobalSlotView} from './calendarTour'
import {digest, record} from './gen2Managed'

const schema = 'calendar_global_slot_inspection.v1' as const
const invalid = () => new Error('Managed Tour action slot is incomplete or inconsistent')
const id = (value: unknown): value is string => typeof value === 'string' && value.trim().length > 0
const int = (value: unknown, min: number): value is number =>
  typeof value === 'number' && Number.isSafeInteger(value) && value >= min

/**
 * Decode the display of the exact global slot. No inferred Draw, slot
 * creation, schedule or execution authorization.
 */
export function readManagedActionSlot(value: unknown, editionIds: ReadonlySet<string>): GlobalSlotView | null {
  if (value === null) return null
  if (!record(value) || value.schema_version !== schema || !int(value.number, 1)
    || !(value.snapshot_fingerprint === null || digest(value.snapshot_fingerprint))
    || !int(value.completed, 0) || !int(value.remaining, 0) || !Array.isArray(value.matches)
    || value.matches.length !== value.completed + value.remaining
    || !Array.isArray(value.blockers) || !value.blockers.every(id)
    || new Set(value.blockers).size !== value.blockers.length || !Array.isArray(value.conflicts)) throw invalid()

  const matchIds = new Set<string>()
  const byPlayer = new Map<string, Set<string>>()
  let completed = 0
  const matches = value.matches.map((row: unknown): GlobalSlotView['matches'][number] => {
    if (!record(row) || !id(row.edition_id) || !editionIds.has(row.edition_id)
      || !id(row.match_id) || matchIds.has(row.match_id) || typeof row.completed !== 'boolean'
      || !(row.completion === undefined || row.completion === 'walkover')) throw invalid()
    const a = row.player_a_id
    const b = row.player_b_id
    if (!((a === null && b === null) || (id(a) && id(b) && a !== b))) throw invalid()
    const winner = row.winner_player_id
    if (row.completed ? (!id(winner) || (winner !== a && winner !== b)) : winner !== undefined) throw invalid()
    if (row.completion === 'walkover' && a === null) throw invalid()
    matchIds.add(row.match_id)
    if (row.completed) completed += 1
    if (row.completion !== 'walkover') {
      for (const player of [a, b]) {
        if (player === null) continue
        const ids = byPlayer.get(player) ?? new Set<string>()
        ids.add(row.match_id)
        byPlayer.set(player, ids)
      }
    }
    return {
      edition_id: row.edition_id, match_id: row.match_id, player_a_id: a, player_b_id: b, completed: row.completed,
      ...(id(winner) ? {winner_player_id: winner} : {}),
      ...(row.completion === 'walkover' ? {completion: row.completion} : {}),
    }
  })
  if (completed !== value.completed) throw invalid()
  const expected = new Map([...byPlayer].filter(([, ids]) => ids.size > 1))
  const conflicts = value.conflicts.map((row: unknown) => {
    if (!record(row) || !id(row.player_id) || !Array.isArray(row.match_ids) || !row.match_ids.every(id)) throw invalid()
    const ids = expected.get(row.player_id)
    if (!ids || ids.size !== row.match_ids.length || new Set(row.match_ids).size !== ids.size
      || !row.match_ids.every(match => ids.has(match))) throw invalid()
    expected.delete(row.player_id)
    return {player_id: row.player_id, match_ids: row.match_ids}
  })
  if (expected.size) throw invalid()
  return {
    schema_version: schema, number: value.number, completed, remaining: value.remaining,
    snapshot_fingerprint: value.snapshot_fingerprint, matches, blockers: value.blockers, conflicts,
  }
}
