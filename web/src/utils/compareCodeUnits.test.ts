import { describe, expect, it } from 'vitest'

import { compareCodeUnits } from './compareCodeUnits'

describe('ordering saved keys without locale or numeric interpretation', () => {
  it('preserves duplicates, prefixes, case, and lexical number order', () => {
    const ids = ['a2', 'a', 'A', 'a10', 'a2', 'a1', '', 'A1']
    expect(ids.sort(compareCodeUnits)).toEqual(['', 'A', 'A1', 'a', 'a1', 'a10', 'a2', 'a2'])
    expect(compareCodeUnits('task', 'task')).toBe(0)
  })

  it('compares UTF-16 code units without normalizing stored text', () => {
    const ids = ['\uE000', '\u{10000}', 'č', 'c\u030c', 'z', 'c']
    expect(ids.sort(compareCodeUnits)).toEqual(['c', 'c\u030c', 'z', 'č', '\u{10000}', '\uE000'])
  })
})
