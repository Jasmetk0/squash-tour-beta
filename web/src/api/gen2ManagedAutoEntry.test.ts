import {describe, expect, it} from 'vitest'

import {readAutoEntryOutcome, readPendingAutoEntry} from './gen2ManagedTour'

describe('managed automatic Entry review authority', () => {
  const valid = {
    edition_id: 'synthetic-automatic-entry',
    stage: 'qualification',
    command_id: 'native-entry:synthetic-automatic-entry:qualification',
  }

  it('accepts only exact Edition and stage command identities', () => {
    expect(readPendingAutoEntry(valid)).toEqual(valid)
    expect(readPendingAutoEntry(undefined)).toBeUndefined()
    expect(readPendingAutoEntry(null)).toBeUndefined()
    expect(() => readPendingAutoEntry({...valid, stage: 'main'})).toThrow('exact Edition')
    expect(() => readPendingAutoEntry({...valid, edition_id: 'synthetic-other'})).toThrow('exact Edition')
    expect(() => readPendingAutoEntry({...valid, stage: 'manual'})).toThrow('exact Edition')
  })

  it('only recognizes signed final Draw outcomes', () => {
    const value = {edition_id:valid.edition_id, stage:'draw', outcome:'insufficient_applications'}
    expect(readAutoEntryOutcome(value)).toEqual(value)
    expect(() => readAutoEntryOutcome({...value, outcome:'manual_fill'})).toThrow('Invalid saved automatic Entry outcome')
    expect(() => readAutoEntryOutcome({...value, stage:'qualification'})).toThrow('Invalid saved automatic Entry outcome')
  })
})
