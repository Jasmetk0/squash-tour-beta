/** Read-only calendar hints for the pinned synthetic W52 package. Dates use Run ordinals. */
const fields = [
  'main_open', 'main_close', 'qualification_close', 'ranking', 'draw', 'qualification',
  'main_start', 'main_end', 'qualification_size', 'qualifier_spots', 'main_size',
] as const
export type W52Review = Record<typeof fields[number], number>

export function runWeek(ordinal: number) {
  return `S${Math.floor(ordinal / 52) + 1} W${String(ordinal % 52 + 1).padStart(2, '0')}`
}

function numericRow(value: unknown): value is W52Review {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false
  const row = value as Record<string, unknown>
  return fields.every(key => Number.isSafeInteger(row[key]))
}

function validWindow(row: W52Review) {
  return row.main_open >= 0 && row.main_open <= row.main_close && row.ranking === row.main_close
    && row.main_close < row.qualification_close && row.qualification_close < row.draw
    && row.draw < row.qualification && row.qualification < row.main_start
    && row.main_start <= row.main_end && row.main_end < 104
    && Math.floor(row.qualification / 52) === Math.floor(row.main_end / 52)
}

function validField(row: W52Review, index: number) {
  const small = index % 5 === 1
  const entrants = small ? 6 : index === 9 ? 192 : 128
  const spots = small ? 2 : index === 9 ? 24 : 16
  return row.qualification_size === entrants && row.qualifier_spots === spots
    && row.main_size === (small ? 6 : 128) && Math.floor(row.qualification / 52) === Math.floor(index / 5)
}

export function readW52Review(members: unknown[], labels: string[]): W52Review[] | undefined {
  const values = members.map(member => (member as {w52_review?: unknown}).w52_review)
  // Older servers only sent the reviewed edition labels.
  if (values.every(row => row === undefined)) return undefined
  let previous = -1
  return values.map((row, i) => {
    if (!numericRow(row) || !validWindow(row) || !validField(row, i) || row.qualification <= previous
      || labels[i] !== `${runWeek(row.qualification)} · Main ${row.main_size}`) {
      throw new Error('Inconsistent W52 review dates or draw sizes')
    }
    previous = row.qualification
    return row
  })
}
