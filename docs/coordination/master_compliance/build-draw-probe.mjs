// Run from the evidence checkout with the pinned frontend, no network or application startup.
import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'

function source(path, expected) {
  const text = readFileSync(new URL('../../../'+path, import.meta.url), 'utf8').replace(/\r\n/g, '\n')
  const actual = createHash('sha1').update('blob '+Buffer.byteLength(text)+'\0').update(text).digest('hex')
  if (actual !== expected) throw Error('Review line ranges for '+path)
  const lines = text.split('\n')
  return (a,b) => lines.slice(a-1,b).join('\n')
}

function build(viewer,admin) {
  const expression = admin(323,323).match(/<small>\{(presentEntry\(.*\))\}<\/small>/)
  if (!expression) throw Error('Review Admin label')
  return [
    'function drawSlotLabel(slot) {',viewer(40,45),
    'function adminLabel(slot,cs) {',admin(73,83).replace('(value:string)','(value)'),
    'return '+expression[1]+'}',
    exercise.toString(),'console.log(exercise())'
  ].join('\n')
}

function exercise() {
  const direct={slot_index:1,entrant_kind:'player',player_id:'A',entry_status:null,seed_number:null}
  const seeded={...direct,entry_status:'wild_card',seed_number:11}
  const labels=[drawSlotLabel(direct),adminLabel(direct,true),adminLabel(direct,false),drawSlotLabel(seeded)]
  if(labels[0]!=='#1 · A' || !labels[1].includes('přímý') || labels[2]!=='direct entry' ||
      !labels[3].includes('seed 11') || !labels[3].includes('wild card')) throw Error('Review changed findings')
  return labels
}

const inputs = [
  source('web/src/pages/ViewerRunTournamentsPage.tsx','1da77e1283caf6b49921f17c9bd90576d7e4dc79'),
  source('web/src/pages/SavedTourEditionPage.tsx','602cd648ccd8bfd6aef1713c087fb0a6e8542f5a'),
]
process.stdout.write(build(...inputs))
