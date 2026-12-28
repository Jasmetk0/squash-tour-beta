// Static cross-check of the shipped FAX reference and fixture. No simulation.
import { readFileSync } from 'node:fs'

function check(design) {
  const {calendar:c,editions,finals:f,expected:exp} = design
  const assert = (ok,msg) => { if (!ok) throw Error(msg) }
  const week = day => Math.ceil(day / c.days_per_week)
  const ids = new Set(), categories = {}, points = new Map(), active = new Map()
  const mainOpen = []
  let sharedWeeks = 0, longMain = 0, qCount = 0, mainCount = 0, byes = 0
  for (const row of [...editions,f]) {
    const {id,category_code:code} = row
    assert(id && !ids.has(id),'identity '+id)
    ids.add(id)
    categories[code]=(categories[code]??0)+1
    const finals = row===f
    const q = finals?[]:row.qualification_round_days
    const md = finals?[...f.group_round_days,f.semifinal_day,f.final_day]:row.main_round_days
    const days = [...q,...md]
    assert(md.length && (finals||q.length) && days.every((day,i)=>Number.isInteger(day) && day>0 &&
      week(day)<=c.weeks_per_season && !c.sporting_pause_weeks.includes(week(day)) && (!i||day>days[i-1])),'days '+id)
    for (let w=week(days[0]);w<=week(days.at(-1));w++) {
      if(!active.has(w)) active.set(w,[])
      active.get(w).push(id)
    }
    if(finals) {
      const group = f.group_count*f.players_per_group*(f.players_per_group-1)/2
      const knockout = f.group_count*f.advance_per_group-1
      assert(group===f.group_match_count && knockout===f.knockout_match_count,'Finals')
      mainCount += group+knockout
      continue
    }
    const e=row.entry_weeks, first=week(q[0])
    assert(e.main_open===first-7 && e.main_close===first-6 && e.qualification_open===first-5 &&
      e.qualification_close===first-5 && e.stabilization_start===first-4 && e.stabilization_end===first-2 &&
      e.draw===first-1 && e.main_open-c.announcement_relative_week>=1,'entry '+id)
    mainOpen.push(e.main_open)
    assert(row.main_direct_slots+row.main_wild_cards+row.qualifier_spots===row.main_draw_size &&
      row.qualification_direct_slots+row.qualification_wild_cards===row.qualification_draw_size,'slots '+id)
    const qMatches=row.qualification_draw_size-row.qualifier_spots, mainMatches=row.main_draw_size-1
    assert(qMatches===row.qualification_match_count && mainMatches===row.main_match_count,'count '+id)
    qCount+=qMatches
    mainCount+=mainMatches
    byes+=row.main_byes
    if(week(q.at(-1))===week(md[0])) sharedWeeks++
    if(week(md.at(-1))-week(md[0])+1>2) longMain++
    // Specific to the reviewed FAX v0.3 example, not a rule for all packages.
    const main=design.main_ranking_points[row.main_points_profile]
    const qual=design.qualification_ranking_points[row.qualification_points_profile]
    const opening=main?.['round_of_'+(row.main_draw_size+row.main_byes)]
    assert(row.main_points_profile===code+'-'+row.main_draw_size && row.qualification_points_profile===code+'-'+q.length,'shape '+id)
    assert(opening*100===main?.champion && qual?.qualification_winner*1000===main?.champion*8 &&
      qual.qualification_winner<opening,'opening '+id)
    const losses=['qualification_round','qualification_semifinal','qualification_final'].slice(-q.length)
    const factors=[0,...[2,4].slice(3-q.length)]
    assert(losses.every((stage,i)=>qual[stage]*1000===main.champion*factors[i]),'qualifying '+id)
    for(const [kind,profile] of [['main',row.main_points_profile],['qualification',row.qualification_points_profile]]) {
      const table=design[kind+'_ranking_points'][profile]
      assert(table && Object.keys(table).length,'missing points '+id)
      for(const [stage,value] of Object.entries(table)) {
        const key=[code,kind,stage].join('/')
        assert(Number.isSafeInteger(value) && value>=0,'stage '+key)
        if (!points.has(key)) points.set(key,new Set())
        points.get(key).add(value)
      }
    }
  }
  for(const w of c.exclusive_main_weeks) assert(active.get(w)?.length===1,'exclusive '+w)
  assert(ids.size===exp.editions && editions.length===exp.regular_editions && byes===exp.main_byes,'inventory')
  assert(qCount===exp.qualification_matches && mainCount===exp.main_and_finals_matches &&
    mainCount+qCount===exp.total_matches,'matches')
  assert(Object.keys(categories).length===Object.keys(design.category_counts).length &&
    Object.keys(categories).every(k=>categories[k]===design.category_counts[k]),'category')
  const pre=mainOpen.filter(w=>w<=0).length
  assert(pre===exp.preseason_main_open_count && Math.min(...mainOpen)===exp.earliest_main_open_relative_week,'preseason')
  return {editions:ids.size,categories,pre,sharedWeeks,longMain,byes,qCount,mainCount,
    peak:Math.max(...Array.from(active.values(),list=>list.length)),distinctStageKeys:points.size,
    shapeSensitive:[...points].filter(([,v])=>v.size>1).map(([k])=>k).sort()}
}

function exercise(source,fixture) {
  if(source!==fixture) throw Error('Shipped and tested FAX differ')
  const result=check(JSON.parse(source))
  let rejected = 0
  for(const [message,change] of [
    ['identity ',d=>d.finals.id=d.editions[0].id],
    ['entry ',d=>d.editions[0].entry_weeks.main_open=d.calendar.announcement_relative_week],
    ['days ',d=>d.editions[0].main_round_days[0]=d.editions[0].qualification_round_days.at(-1)],
    ['slots ',d=>d.editions[0].main_wild_cards++],
    ['opening ',d=>d.main_ranking_points['B-24'].champion++],
    ['qualifying ',d=>d.qualification_ranking_points['G-2'].qualification_final++],
    ['Finals',d=>d.finals.group_match_count++]
  ]) {
    const copy=JSON.parse(source)
    change(copy)
    try { check(copy) } catch(e) { if(!e.message.startsWith(message)) throw e; rejected++; continue }
    throw Error('Expected failure '+message)
  }
  return {...result,rejected}
}

const read = path => readFileSync(new URL('../../../'+path,import.meta.url),'utf8')
console.log(exercise(read('src/beta_engine/experiment_gen2/fax_reference_season_v03.json'),
  read('tests/support/fax_reference_season_v03.json')))
