// @vitest-environment node
import {describe,expect,it} from 'vitest'
import {changedOverlaps,checkedATPDates,checkedMainDates} from './atpEarthSourceDates'

const full={id:'open',year:2030,weeks:[2,3],category:'grand_slam',
  start:'2030-01-07',end:'2030-01-20',flags:[]}
const short={id:'neighbour',year:2030,weeks:[4],category:'ordinary',
  start:'2030-01-20',end:'2030-01-26',flags:['compressed_boundary_iso_week']}

describe('Original day intervals in a projected W52 season',()=>{
  it('counts a shared last day once when the majority week hides it',()=>{
    const [review]=changedOverlaps([short,full])
    expect(review.original).toEqual({start:'2030-01-20',end:'2030-01-20'})
    expect(review.commonWeeks).toEqual([])
    expect(review.first.flags).toEqual(['compressed_boundary_iso_week'])
    expect(changedOverlaps([full,short])).toHaveLength(1)
  })
  it('distinguishes adjacent days, actual overlap and an overlap in weeks only',()=>{
    const adjacent={...short,start:'2030-01-21'}
    expect(changedOverlaps([full,adjacent])).toEqual([])
    expect(changedOverlaps([full,{...short,weeks:[3,4]}])).toEqual([])
    const [extra]=changedOverlaps([full,{...adjacent,weeks:[3]}])
    expect(extra.original).toBeUndefined()
    expect(extra.commonWeeks).toEqual([3])
    expect(changedOverlaps([full,{...short,year:2031}])).toEqual([])
  })
  it('does not assume that another two-week window is a fourteen-day Main',async()=>{
    await expect(checkedMainDates([full])).rejects.toThrow('Original')
    await expect(checkedMainDates([{...full,weeks:[2,4]}])).rejects.toThrow('Original')
  })
  it('checks original ATP days, order and review flags independently',async()=>{
    const event={source_identity:short.id,source_start_date:short.start,source_end_date:short.end,review_flags:short.flags}
    for(const e of [event,{...event,source_identity:full.id},{...event,source_start_date:undefined},
      {...event,review_flags:[1]},{...event,review_flags:[]}]){
      await expect(checkedATPDates({events:[e]},[short])).rejects.toThrow('Original')
    }
  })
})
