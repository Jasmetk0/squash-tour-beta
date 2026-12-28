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

type ReviewMember = {w52_review?: unknown; w52_rules?: unknown}

function reviewMember(value: unknown): ReviewMember {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Invalid W52 member')
  return value as ReviewMember
}

// This reader is exclusive to the frozen two-season v1 source.
const starts = [8, 14, 19, 32, 49, 55, 66, 71, 84, 101]

function expectedDates(index: number): W52Review {
  const q = starts[index]
  const small = index % 5 === 1
  const last = index === starts.length - 1
  return {
    main_open: q - 5, main_close: q - 4, qualification_close: q - 3, ranking: q - 4,
    draw: q - 1, qualification: q, main_start: q + 1, main_end: q + (index % 5 === 4 ? 2 : 1),
    qualification_size: small ? 6 : last ? 192 : 128,
    qualifier_spots: small ? 2 : last ? 24 : 16, main_size: small ? 6 : 128,
  }
}

function verifiedDates(value: unknown, dates: W52Review): W52Review {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Missing W52 dates')
  const supplied = value as Record<string, unknown>
  if (fields.some(key => !Number.isSafeInteger(supplied[key]) || supplied[key] !== dates[key])) {
    throw new Error('Inconsistent W52 review dates or draw sizes')
  }
  // Never carry unreviewed rules, player evidence or other metadata into the UI.
  return dates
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

export function readW52Review(members: unknown[], labels: string[]): W52Review[] | undefined {
  if (members.length !== starts.length || labels.length !== starts.length) {
    throw new Error('Incomplete W52 calendar')
  }
  const source = Array.from(members, reviewMember)
  const dates = starts.map((_, index) => {
    const row = expectedDates(index)
    if (Math.floor(row.qualification / 52) !== Math.floor(index / 5)
      || labels[index] !== `${runWeek(row.qualification)} · Main ${row.main_size}`) {
      throw new Error('Inconsistent W52 review label')
    }
    return row
  })
  const hasRules = source.some(member => member.w52_rules !== undefined)
  // Older servers sent labels alone, or dates without sporting rules.
  if (!hasRules && source.every(member => member.w52_review === undefined)) return undefined
  return source.map((member, index) => {
    const row = verifiedDates(member.w52_review, dates[index])
    return hasRules ? {...row, rules: verifiedRules(member.w52_rules, row)} : row
  })
}
