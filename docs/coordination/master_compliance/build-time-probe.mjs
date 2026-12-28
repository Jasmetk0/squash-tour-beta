// Emit a standalone JavaScript check of the actual Managed button conditions.
import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'

function build(text, legacy) {
  const block = text.split('\n').slice(215,230).join('\n')
  return [
    'function controls({state, view, current, portfolioIds, portfolioMember, member, campaignMembers, target, edition}) {',
    block,
    'return {mayPlay,mayConfirm,mayAdvance,mayChangeSeason}',
    '}',
    legacy.split('\n').slice(70,79).join('\n').replaceAll(': string','').replaceAll(': number',''),
    checkCalendar.toString(),
    'console.log(checkCalendar(deriveCalendarYear,deriveYearWeek))',
    exercise.toString(),
    'console.log(exercise(controls))'
  ].join('\n')
}

function exercise(controls) {
  const widths = [30,52,61,80]
  let positions = 0, checks = 0
  for (const width of widths) {
    for (let season = 0; season < 25; season++) {
      for (let week = 1; week <= width; week++) {
        const state = {week:{week,season_index:season,calendar:{weeks_per_year:width,season_count:25}}}
        const view = {saved:true,transition_blockers:[],season_transition_blockers:[]}
        const cases = [
          [view,week < width,week === width && season < 24],
          [{...view,saved:false},false,false],
          [{...view,transition_blockers:['blocked'],season_transition_blockers:['blocked']},false,false],
          [{...view,next_slot:{remaining:1,blockers:['unfinished']}},false,false],
        ]
        for (const [fixture,advance,cross] of cases) {
          const result = controls({state,view:fixture})
          if (result.mayAdvance !== advance || result.mayChangeSeason !== cross)
            throw Error(JSON.stringify({width,season,week,fixture,result}))
          checks++
        }
        positions++
      }
    }
  }
  const portfolioIds = new Set(['A','B','C'])
  const matches = [...portfolioIds].map(edition_id=>({edition_id}))
  const trySlot = conflicts => controls({
    view:{next_slot:{matches,remaining:3,blockers:[],conflicts}}, portfolioMember:true, portfolioIds
  }).mayPlay
  const clear = trySlot([])
  const mixed = trySlot([{player_id:'p1',edition_ids:['A','B']}])
  return {positions,checks,allClearCanPlaySlot:clear,conflictABWithIndependentCCanPlaySlot:mixed}
}

// Compare the legacy helpers only with M1033-1040, without using today's date.
function checkCalendar(yearFor, weekFor) {
  const mismatches = []
  for (let week=1; week<=61; week++) {
    const k=37-1+week-1
    const expected=[2000+Math.floor(k/61),1+k%61]
    const actual=[yearFor('2000/01',week),weekFor(week)]
    if (expected[0] !== actual[0] || expected[1] !== actual[1])
      mismatches.push({week,expected,actual})
  }
  return {legacyDifferences:mismatches.length, sample:mismatches.filter(x=>[18,25,26,61].includes(x.week))}
}

const src = readFileSync(new URL('../../../web/src/pages/gen2/ManagedTourCareer.tsx',import.meta.url),'utf8').replace(/\r\n/g,'\n')
const git = createHash('sha1').update('blob '+Buffer.byteLength(src)+'\0').update(src).digest('hex')
if (git !== '65e331edcdfe550d70f256ade8475ac79fc49565') throw Error('Review control line ranges')
const legacy = readFileSync(new URL('../../../web/src/viewer/ViewerContext.tsx',import.meta.url),'utf8').replace(/\r\n/g,'\n')
const old = createHash('sha1').update('blob '+Buffer.byteLength(legacy)+'\0').update(legacy).digest('hex')
if (old !== '7f575e4967fb424e6ea820645e6b4aff2cb1edfa') throw Error('Review Viewer calendar lines')
process.stdout.write(build(src,legacy))
