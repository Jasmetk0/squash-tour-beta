// Build an auditable JS fixture from the pinned frontend, without invoking the app.
import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'

function source(path, expected) {
  const text = readFileSync(new URL('../../../web/src/'+path, import.meta.url), 'utf8').replace(/\r\n/g, '\n')
  const actual = createHash('sha1').update('blob '+Buffer.byteLength(text)+'\0').update(text).digest('hex')
  if (actual !== expected) throw Error('Review line ranges for '+path)
  const lines = text.split('\n')
  return (a,b) => lines.slice(a-1,b).join('\n')
}

function build(api, shared, screen) {
  const marker = screen(188,188).match(/\{(game\.ended_by_retirement && [^}]+)\}/)
  if (!marker) throw Error('Review marker expression')
  return [
    shared(50,52).replace(/^export function record.*/, 'function record(value) {'),
    shared(61,61).replace(/^export const digest.*?=>/,'const digest = value =>'),
    api(12,13).replace('(value: unknown, min = 0): value is number','(value,min = 0)'),
    api(14,14).replace(/^const string.*?=>/, 'const string = value =>'),
    api(158,158).replace('export ',''),
    api(170,185).replace(/^function matchDetail.*/, 'function matchDetail(value,matchId,offset) {'),
    'const label = (game,cs) => ' + marker[1],
    exercise.toString(),
    'console.log(exercise(matchDetail, label))'
  ].join('\n')
}

// Transport fixtures only. Scores are not generated instructions for a simulated match.
function exercise(validate, label) {
  let pages = 0, rejected = 0, events = 0
  function page(count, offset) {
    const length = Math.min(50,count-offset)
    return {
      match_id:'M', season_index:24, week:61, player_a_id:'A', player_b_id:'B',
      winner_player_id:'B', sets_a:1, sets_b:0, termination_reason:'RETIREMENT',
      games:[{number:1,points_a:11,points_b:0,ended_by_retirement:false}],
      rally_count:count, rally_offset:offset, next_rally_offset:offset+length<count ? offset+length : null,
      rallies:Array.from({length}, (_,i) => ({
        index:offset+i+1, set:1, winner_player_id:'A', points_a:offset+i+1, points_b:0,
        call:'POINT', event_hash:(offset+i+1).toString(16).padStart(64,'0')
      }))
    }
  }
  for (const n of [1,49,50,51,100,101,1001]) {
    let next = 0
    do {
      const row = page(n,next)
      const before = JSON.stringify(row)
      if (!validate(row,'M',next) || JSON.stringify(row)!==before) throw Error('page '+n+' '+next)
      pages++
      events += row.rallies.length
      next = row.next_rally_offset
    } while (next !== null)
  }
  for (const change of [
    x => x.match_id = 'M2', x => x.player_b_id = 'A', x => x.winner_player_id = 'C',
    x => x.week = 0, x => x.games[0].number = 2, x => x.games[0].ended_by_retirement = 1,
    x => x.rally_offset = 0, x => x.rally_count = 0, x => x.rallies.pop(),
    x => x.next_rally_offset = 51, x => x.rallies[0].index = 50, x => x.rallies[0].event_hash = 'bad',
    x => x.rallies[0].winner_player_id = 'C', x => x.rallies[0].points_a = -1
  ]) {
    const row = page(51,50)
    change(row)
    if (validate(row,'M',50)) throw Error('accepted '+change.toString())
    rejected++
  }
  const between = page(11,0)
  if (!validate(between,'M',0)) throw Error('RET detail')
  const game = {...between.games[0],ended_by_retirement:true}
  if (!label(game,true) || !label(game,false)) throw Error('missing positive control')
  return {pages,events,rejected,betweenGames:between.termination_reason,
    markerInGameList:between.games.some(g => Boolean(label(g,true)))}
}

const api = source('api/gen2SavedSport.ts','0b288b538647af9a5f215f8f628f7a9203e61cfc')
const shared = source('api/gen2Managed.ts','91ff62e9f0c2017b301ae2d1c61a935356533525')
const screen = source('pages/gen2/ManagedSavedSport.tsx','e051dd7893377149fb242c80151a52a754736899')
process.stdout.write(build(api,shared,screen))
