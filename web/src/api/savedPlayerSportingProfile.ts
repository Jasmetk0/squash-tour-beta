const GROUP_SIZES = {
  Technical: 10, Move: 9, Tactics: 9, Mental: 10, Physical: 9, Creativity: 10,
} as const

export type SportingGroup = keyof typeof GROUP_SIZES

export type SavedPlayerSportingProfile = {
  schema_version: 'saved_player_sporting_profile.v1'
  run_id: string
  branch_id: string
  saved_revision_id: string
  player_id: string
  sporting: {
    ovr: number
    potential_ovr: number
    current_form: number
    match_sharpness: number
    long_term_fatigue: number
    groups: { name: SportingGroup; attributes: [string, number][] }[]
  } | null
}

type ProfileScope = { runId: string; branchId: string; savedHead: string; playerId: string }

function validValue(value: unknown, maximum: number): boolean {
  return typeof value === 'number' && Number.isInteger(value) && value >= 0 && value <= maximum
}

export function validSavedPlayerSportingProfile(
  data: SavedPlayerSportingProfile, scope: ProfileScope,
): boolean {
  if (data?.schema_version !== 'saved_player_sporting_profile.v1'
      || data.run_id !== scope.runId || data.branch_id !== scope.branchId
      || data.saved_revision_id !== scope.savedHead || data.player_id !== scope.playerId) return false
  if (data.sporting === null) return true
  const sporting = data.sporting
  if (!sporting || ![sporting.ovr, sporting.potential_ovr, sporting.current_form]
    .every(value => validValue(value, 200))
    || ![sporting.match_sharpness, sporting.long_term_fatigue]
      .every(value => validValue(value, 100))) return false

  const groups = sporting.groups
  const expected = Object.keys(GROUP_SIZES)
  if (!Array.isArray(groups) || groups.length !== expected.length
    || !groups.every((group, index) => group?.name === expected[index]
      && Array.isArray(group.attributes) && group.attributes.length === GROUP_SIZES[group.name]
      && group.attributes.every(pair => Array.isArray(pair) && pair.length === 2
        && typeof pair[0] === 'string' && pair[0].trim().length > 0 && validValue(pair[1], 200)))) return false
  const names = groups.flatMap(group => group.attributes.map(([name]) => name))
  return new Set(names).size === names.length
}
