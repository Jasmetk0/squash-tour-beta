/** Read-only calendar hints for the pinned synthetic W52 package. Dates use Run ordinals. */
const fields = [
  'main_open', 'main_close', 'qualification_close', 'ranking', 'draw', 'qualification',
  'main_start', 'main_end', 'qualification_size', 'qualifier_spots', 'main_size',
] as const
type Rules = {
  main_seeds: number
  main_byes: number
  main_wc: number
  qualification_wc: number
  decision_slots: number
  champion_points: number
}
export type W52Review = Record<typeof fields[number], number> & {rules?: Rules}

export function runWeek(ordinal: number) {
  return `S${Math.floor(ordinal / 52) + 1} W${String(ordinal % 52 + 1).padStart(2, '0')}`
}

function numericRow(value: unknown): value is W52Review {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false
  const row = value as Record<string, unknown>
  return fields.every(key => Number.isSafeInteger(row[key]))
}

// This reader is exclusive to the frozen two-season v1 source. Even an
// internally ordered schedule may have been shifted relative to its edition.
const starts = [8, 14, 19, 32, 49, 55, 66, 71, 84, 101]

function validWindow(row: W52Review, index: number) {
  const q = starts[index]
  return row.qualification === q && row.main_open === q - 5 && row.main_close === q - 4
    && row.ranking === row.main_close && row.qualification_close === q - 3 && row.draw === q - 1
    && row.main_start === q + 1 && row.main_end === q + (index % 5 === 4 ? 2 : 1)
}

function verifiedRules(value: unknown, row: W52Review): Rules {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Missing W52 rules')
  const large = row.main_size === 128
  const expected: Rules = large ? {
    main_seeds: 32, main_byes: 0, main_wc: 8, qualification_wc: 8, decision_slots: 2,
    champion_points: row.qualification >= 52 ? 111 : 100,
  } : {
    main_seeds: 2, main_byes: 2, main_wc: 0, qualification_wc: 0, decision_slots: 2, champion_points: 100,
  }
  const supplied = value as Record<string, unknown>
  if (Object.entries(expected).some(([key, count]) => supplied[key] !== count)) {
    throw new Error('Inconsistent rules for the pinned W52 draw')
  }
  return expected
}

function validField(row: W52Review, index: number) {
  const small = index % 5 === 1
  const entrants = small ? 6 : index === 9 ? 192 : 128
  const spots = small ? 2 : index === 9 ? 24 : 16
  return row.qualification_size === entrants && row.qualifier_spots === spots
    && row.main_size === (small ? 6 : 128) && Math.floor(row.qualification / 52) === Math.floor(index / 5)
}

export function readW52Review(members: unknown[], labels: string[]): W52Review[] | undefined {
  const source = members as {w52_review?: unknown; w52_rules?: unknown}[]
  const hasRules = source.some(member => member.w52_rules !== undefined)
  // Older servers sent labels alone, or dates without sporting rules.
  if (!hasRules && source.every(member => member.w52_review === undefined)) return undefined
  return source.map(({w52_review: row, w52_rules: rules}, i) => {
    if (!numericRow(row) || !validWindow(row, i) || !validField(row, i)
      || labels[i] !== `${runWeek(row.qualification)} · Main ${row.main_size}`) {
      throw new Error('Inconsistent W52 review dates or draw sizes')
    }
    // Only the separately verified sibling may supply the rules.
    const dates = {...row}
    delete dates.rules
    return hasRules ? {...dates, rules: verifiedRules(rules, dates)} : dates
  })
}
