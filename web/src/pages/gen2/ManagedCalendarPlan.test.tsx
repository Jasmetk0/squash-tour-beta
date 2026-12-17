import { afterEach, describe, expect, it } from 'vitest'

import { calendarPlanKey, clearCalendarPlan, hasCalendarPlan, readCalendarPlan, storeCalendarPlan } from './ManagedCalendarPlan'

afterEach(() => sessionStorage.clear())

describe('managed reviewed calendar', () => {
  it('can keep a private incomplete plan without making it creatable', () => {
    const draft = [{week: '5', template: 's'}, {week: '', template: 'x'}] as const
    storeCalendarPlan([{...draft[0]}, {...draft[1]}])
    expect(hasCalendarPlan()).toBe(true)
    expect(readCalendarPlan()).toEqual(draft)
    expect(calendarPlanKey(readCalendarPlan())).toBeUndefined()
    clearCalendarPlan()
    expect(hasCalendarPlan()).toBe(false)
  })

  it('restores a saved template-only draft with neither date chosen', () => {
    storeCalendarPlan([{week: '', template: 'x'}, {week: '', template: 's'}])
    expect(hasCalendarPlan()).toBe(true)
    expect(readCalendarPlan()[0].template).toBe('x')
    expect(calendarPlanKey(readCalendarPlan())).toBeUndefined()
  })

  it('creates a compact versioned key but leaves chronology to the server', () => {
    expect(calendarPlanKey([{week: '05', template: 's'}, {week: '10', template: 'x'}]))
      .toBe('synthetic-w52-plan-v1-s05-x10')
    expect(calendarPlanKey([{week: '05', template: 's'}, {week: '52', template: 'x'}])).toBeUndefined()
  })
})
