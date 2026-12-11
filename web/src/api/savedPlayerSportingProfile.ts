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

export type HistoricalSavedPlayerSportingProfile = SavedPlayerSportingProfile & {
  revision_branch_id: string
}

type ProfileScope = { runId: string; branchId: string; savedHead: string; playerId: string }

function validValue(value: unknown, maximum: number): boolean {
  return typeof value === 'number' && Number.isInteger(value) && value >= 0 && value <= maximum
}

type SportingValues = NonNullable<SavedPlayerSportingProfile['sporting']>
type AttributeGroup = SportingValues['groups'][number]

function validAttribute(pair: unknown): boolean {
  return Array.isArray(pair) && pair.length === 2 && typeof pair[0] === 'string'
    && pair[0].trim().length > 0 && validValue(pair[1], 200)
}

function validGroup(group: AttributeGroup, expectedName: string): boolean {
  return group?.name === expectedName && Array.isArray(group.attributes)
    && group.attributes.length === GROUP_SIZES[group.name] && group.attributes.every(validAttribute)
}

function validSportingValues(sporting: SportingValues): boolean {
  if (!sporting) return false
  const values = [sporting.ovr, sporting.potential_ovr, sporting.current_form]
  const loads = [sporting.match_sharpness, sporting.long_term_fatigue]
  if (!values.every(value => validValue(value, 200)) || !loads.every(value => validValue(value, 100))) return false

  const expected = Object.keys(GROUP_SIZES)
  const { groups } = sporting
  if (!Array.isArray(groups) || groups.length !== expected.length
    || !groups.every((group, index) => validGroup(group, expected[index]))) return false
  const names = groups.flatMap(group => group.attributes.map(([name]) => name))
  return new Set(names).size === names.length
}

export function validSavedPlayerSportingProfile(
  data: SavedPlayerSportingProfile, scope: ProfileScope,
): boolean {
  if (data?.schema_version !== 'saved_player_sporting_profile.v1') return false
  const fields = [
    [data.run_id, scope.runId], [data.branch_id, scope.branchId],
    [data.saved_revision_id, scope.savedHead], [data.player_id, scope.playerId],
  ]
  if (fields.some(([actual, expected]) => actual !== expected)) return false
  return data.sporting === null || validSportingValues(data.sporting)
}
