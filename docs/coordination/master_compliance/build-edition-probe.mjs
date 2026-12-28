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

function build(common, promotion, attention, editor) {
  return [
    common(50,52).replace(/^export function record.*/, 'function record(value) {'),
    promotion(4,7).replace('export ','').replace(' as const',''),
    promotion(32,35).replace(/^export function lockPromotedDraft.*/, 'function lockPromotedDraft(state) {'),
    'function draftScheduleCommand(source,position,commandId) {',
    promotion(42,53),
    promotion(54,59).replace(/^function exactWeek.*/, 'function exactWeek(actual,expected) {')
      .replace(" as keyof TourWeek['calendar']", ''),
    promotion(60,69).replace(/^export function verifyDraftSchedule.*/, 'function verifyDraftSchedule(review,source) {')
      .replace(': unknown',''),
    ...[3,5].map(i=>attention(i,i).replace('export ','').replace(' as const','')),
    editor(29,81).replaceAll(': Draft =>',' =>').replaceAll('Set<string>','Set')
      .replaceAll('(x: unknown): x is string','(x)').replaceAll('(x: unknown)','(x)')
      .replace('(draft: Draft)','(draft)').replace('): Draft {',') {').replace('): DraftRow {',') {')
      .replace(' as unknown as Draft','').replace(' as DraftFinding[]',''),
    'function at(week,value) {',
    editor(193,195).replace(': string',''),
    'return dateInput(value) }',
    exercise.toString(),
    'console.log(exercise())'
  ].join('\n')
}

function exercise() {
  const ok = (condition, name) => {if (!condition) throw Error(name)}
  const rejects = (fn, error) => {
    try { fn() } catch (e) { if(e.message === error) return; throw e }
    throw Error('Missing rejection: '+error)
  }
  const edition_id = 'synthetic-01'
  const draft = {...empty(), edition_id, name:'Test'}
  ok(draft.ranking_status==='ranked','default')
  let scopes = 0, rejectedScopes = 0
  for (let mask=0;mask<32;mask++) {
    const blocks = draftOperations.filter((_,i)=>mask & (1<<i))
    const row = {draft,lifecycle:'draft',public_stage:'hidden',blocked_operations:blocks,
      findings:[{code:'a',field:'seed',classification:mask?'required_parameter':'optional_unknown',
        severity:mask?'critical':'information',blocks,reason:'why',repair:'how'}]}
    ok(decodeRow(row).blocked_operations.length===blocks.length,'mask '+mask)
    scopes++
    for(const op of draftOperations) {
      const wrong = blocks.includes(op)?blocks.filter(x=>x!==op):[...blocks,op]
      rejects(()=>decodeRow({...row,blocked_operations:wrong}),'The Edition Draft operation scopes are inconsistent')
      rejectedScopes++
    }
  }
  let scheduled = 0, rejectedPreviews = 0, dateInputs = 0
  const position = {saved_head_revision_id:'R',checkpoint_fingerprint:'c'.repeat(64),tour_fingerprint:'t'.repeat(64)}
  const source = {draft,state:'ready_to_schedule',draft_digest:'a'.repeat(64),source_fingerprint:'b'.repeat(64)}
  for(const [i,state] of draftPromotionStates.entries()) {
    ok(lockPromotedDraft(state) === (i>=4),state)
    if(state!=='ready_to_schedule') rejects(()=>draftScheduleCommand({...source,state},position,'C'),'A complete Saved Draft is required')
  }
  const cmd = draftScheduleCommand(source,position,'C')
  ok(cmd.expected_saved_head==='R' && cmd.action==='create-edition' && cmd.data.expected_draft_digest===source.draft_digest,'command')
  for(const weeks_per_year of [30,52,61,80]) {
    const calendar = {schema_version:'run_calendar.v1',weeks_per_year,season_count:27,start_year:2000,
      season_start_year_week:weeks_per_year===61?37:1}
    for(let season_index=0;season_index<27;season_index++) {
      const week = {calendar,season_index,week:1}
      const announce = at(week,'2'), play = at(week,'4')
      ok(announce.season_index===season_index && play.season_index===season_index &&
        announce.week===2 && play.week===4 && at(week,'')===null,'date')
      dateInputs+=3
      const src = {...source,draft:{...draft,announcement_week:announce,week:play}}
      const impact = {scheduled_edition_id:edition_id,scheduled_source_fingerprint:source.source_fingerprint,
        scheduled_announcement_week:announce,scheduled_play_week:play,entries_open:false,draw_created:false,manual_save_required:true}
      verifyDraftSchedule({impact},src)
      scheduled++
      for(const change of [
        {scheduled_edition_id:'synthetic-02'}, {scheduled_source_fingerprint:'f'.repeat(64)},
        {scheduled_play_week:{...play,week:5}}, {scheduled_announcement_week:{...announce,week:3}},
        {scheduled_play_week:{...play,season_index:(season_index+1)%27}},
        {scheduled_announcement_week:{...announce,calendar:{...calendar,start_year:2001}}},
        {draw_created:true},{entries_open:true},{manual_save_required:false}
      ]) {
        rejects(()=>verifyDraftSchedule({impact:{...impact,...change}},src),
          'Schedule preview does not match the reviewed synthetic source and dates')
        rejectedPreviews++
      }
    }
  }
  return {scopes,rejectedScopes,states:draftPromotionStates.length,scheduled,rejectedPreviews,dateInputs}
}

const inputs = [
  source('web/src/api/gen2Managed.ts','91ff62e9f0c2017b301ae2d1c61a935356533525'),
  source('web/src/api/gen2ManagedDraftPromotion.ts','5329d7e02762121731194cdf0508edcb64b0d6fa'),
  source('web/src/pages/gen2/ManagedDraftAttention.tsx','3a6b987176de1d496bc098dd5537b0d3aa5304bf'),
  source('web/src/pages/gen2/ManagedEditionDrafts.tsx','bc31df05a4068b21222fd617bcd852fe96dae1ba'),
]
process.stdout.write(build(...inputs))
