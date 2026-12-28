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

function build(clock, api) {
  return [
    clock(19,65).replace(': TaskCalendar =',' =').replace(/export function serverTaskCalendar.*/,'function serverTaskCalendar(source) {')
      .replaceAll(' as keyof TaskCalendar','').replace(' as TaskWeek','')
      .replace(/export function validTaskWeek.*/,'function validTaskWeek(value,calendar) {')
      .replace(/export function taskWeekOrdinal.*/,'function taskWeekOrdinal(value,calendar) {'),
    api(22,29).replace('(run:string,branch:string)','(run,branch)').replace('(v:unknown)','(v)')
      .replace('(a:unknown,b:unknown):boolean','(a,b)').replaceAll(' as Record<string,unknown>',''),
    'let envelope; const send = async () => envelope',
    api(81,115).replace(/^export async function nativeTaskSummary.*/, 'async function nativeTaskSummary(task) {')
      .replace('(id:unknown)','(id)').replace(' as NativeTerminalSummary',''),
    exercise.toString(),
    'exercise().then(console.log, error => { throw error })'
  ].join('\n')
}

async function exercise() {
  let accepted = 0, rejected = 0
  for (const weeks of [30,52,61,80]) {
    const clock = {schema_version:'run_calendar.v1',weeks_per_year:weeks,start_year:2000,
      season_start_year_week:weeks===61?37:1,season_count:25}
    const start = {season_index:0,week:weeks}, last = {season_index:24,week:weeks}
    const id = {run_id:'r',branch_id:'b',command_id:'parent'}
    for (const [status,reason,target,end] of [
      ['stopped','operator_stop',null,start],
      ['stopped','operator_stop',last,{season_index:1,week:1}],
      ['stopped','operator_stop',null,{season_index:24,week:weeks-1}],
      ['target_reached','week_target_reached',{season_index:1,week:1},{season_index:1,week:1}],
      ['target_reached','week_target_reached',last,last],
      ['complete','run_completed',null,last]
    ]) {
      const command = {...id,schema_version:'authoritative_full_simulation_command.v2',expected_start_week:start,
        target_week:target,execution_calendar:clock,expected_revision_id:'initial'}
      const task = {schema_version:'full_simulation_task_view.v2',run_id:'r',branch_id:'b',parent_command_id:'parent',
        state:status,execution_calendar:clock,calendar_revision_id:'initial',original_command:command,
        current_week:end,progress_evidence:{kind:'terminal_frozen',week:end,
          weeks_advanced_since_start:end.season_index*weeks+end.week-weeks}}
      const summary = {...id,schema_version:'full_simulation_terminal_summary.v3',status,reason,
        start_week:start,end_week:end,original_final_week:last,effective_target_week:target??last,execution_calendar:clock,
        initial_saved_revision_id:'initial',terminal_saved_revision_id:'at-stop',persisted_child_command_count:2,
        completed_tournaments:['E1','E2'],target_reached:status==='target_reached',summary_fingerprint:'a'.repeat(64)}
      const original = {...id,schema_version:'full_simulation_terminal_summary_response.v2',status,available:true,summary}
      const clone = obj => JSON.parse(JSON.stringify(obj))
      envelope = clone(original)
      if (JSON.stringify(await nativeTaskSummary(clone(task))) !== JSON.stringify(summary)) throw Error(status)
      accepted++
      for (const edit of [
        (s,t) => t.calendar_revision_id='different',
        (s,t) => t.progress_evidence.weeks_advanced_since_start++,
        (s,t) => t.progress_evidence.kind='live',
        (s,t) => t.original_command.target_week={season_index:3,week:2},
        s => s.reason=reason==='operator_stop'?'run_completed':'operator_stop',
        s => s.branch_id='other', s => s.initial_saved_revision_id='other',
        s => s.terminal_saved_revision_id=' ', s => s.completed_tournaments.push('E1'),
        s => s.end_week.week=weeks+1, s => s.execution_calendar.weeks_per_year++,
        s => s.target_reached=!s.target_reached
      ]) {
        const input = clone(task)
        envelope = clone(original)
        edit(envelope.summary,input)
        let failure
        try { await nativeTaskSummary(input) } catch(e) { failure = e.message }
        if (!['Invalid native terminal summary','Invalid Saved server task calendar'].includes(failure))
          throw Error('Unexpected outcome '+status+' '+edit+' '+failure)
        rejected++
      }
    }
  }
  return {accepted,rejected}
}

const clock = source('api/fullSimulationTasksCalendar.ts','14dd9a0c480f178b5d7d660c5bc37c3d3b2c8bf1')
const api = source('api/fullSimulationTasksNative.ts','fa09589d23a903ff89831437ba453df17394bc4d')
process.stdout.write(build(clock,api))
