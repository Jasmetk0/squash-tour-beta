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

const viewer = source('pages/gen2/ManagedViewerEntries.tsx','1c0d7404213364c9d50063182ebc079ab023e758')
const api = source('api/gen2SavedSport.ts','0b288b538647af9a5f215f8f628f7a9203e61cfc')
const shared = source('api/gen2Managed.ts','91ff62e9f0c2017b301ae2d1c61a935356533525')

function build(viewer, api, shared, probe) {
  return [
    shared(50,52).replace(/^export function record.*/, 'function record(value) {'),
    viewer(28,57).replace('(value:unknown):value is number','(value)')
      .replace('(params:URLSearchParams, hash:string):Selection','(params, hash)'),
    'function roster(value,run,chosen){',
    viewer(79,79), viewer(85,89),
    viewer(115,144).replace('(row:unknown):PublicPlayer','(row)').replaceAll(' as number|null',''),
    '}',
    api(12,13).replace('(value: unknown, min = 0): value is number','(value,min = 0)'),
    api(20,29).replace(/^function validatePage.*/, 'function validatePage(value,view,row,offset,limit=30) {')
      .replace(' as number | null',''),
    api(81,91).replaceAll(": SportPage['rows']", "").replaceAll("playerId?: string", "playerId")
      .replace(": SportKind",""),
    probe.replace('export function probe','function probe'),
    'console.log(probe({selection,roster,validatePage,checkPlayerPage}))'
  ].join('\n')
}

const cases = readFileSync(new URL('./probe.mjs', import.meta.url),'utf8')
process.stdout.write(build(viewer, api, shared, cases))
