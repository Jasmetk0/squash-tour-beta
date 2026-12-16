import { afterEach, describe, expect, it, vi } from 'vitest'
import { checkPosition, executeFork, saveFork, type NativePosition } from './nativeForkApi'
import type { TourPreview } from '../../api/calendarTour'

const scope = {runId:'run', branchId:'branch'}
const capability = 'a'.repeat(64)
const f = (s: string) => s.repeat(64)
const position = (saved = true): NativePosition => ({
  schema_version:'gen2_native_fork_browser_inspection.v1',
  run_id:'run', branch_id:'branch', snapshot:f(saved ? '1' : '2'), saved_root:f('3'),
  draft_link:f(saved ? '0' : '4'), supported_actions:['next-match'],
  inspection:{schema_version:'calendar_tour_inspection.v1', run_id:'run', branch_id:'branch',
    saved_head_revision_id:'head', draft_version:saved ? 2 : 3, saved,
    checkpoint_fingerprint:f('5'), tour_fingerprint:f('6'), can_initialize:false,
    players:[], transition_blockers:[], season_transition_blockers:[], saved_completed_seasons:[],
    state:{week:{season_index:0,week:1,calendar:{schema_version:'test',weeks_per_year:52,
      season_start_year_week:1,start_year:2030,season_count:2}},editions:[],rankings:[],transitions:[]},
    edition_evidence:{}}
})
const reply = (data: unknown) => ({ok:true, json:async () => data}) as Response
afterEach(() => vi.unstubAllGlobals())

describe('scoped native fork browser wire contract (mocked transport)', () => {
  it('refuses foreign, invalid or inconsistent position', () => {
    const value = position()
    expect(checkPosition(value, scope)).toEqual(value)
    expect(() => checkPosition({...value, branch_id:'foreign'}, scope)).toThrow()
    expect(() => checkPosition({...value, snapshot:'not-a-digest'}, scope)).toThrow()
    expect(() => checkPosition({...value, draft_link:f('4')}, scope)).toThrow()
    expect(() => checkPosition({...value, inspection:{...value.inspection, run_id:'foreign'}}, scope)).toThrow()
  })

  it('sends capability and reviewed snapshot; refuses a stale Execute result', async () => {
    const current = position()
    const preview: TourPreview = {schema_version:'calendar_tour_command_preview.v1',
      run_id:'run',branch_id:'branch', preview_fingerprint:f('7'),impact:{},command:{
        action:'next-match',command_id:'cmd',expected_saved_head:'head',
        expected_checkpoint_fingerprint:f('5'),expected_tour_fingerprint:f('6'),
        edition_id:null,seed:231,operator_label:'Admin',audit_reason:'Test',data:{}
      }}
    const fetch = vi.fn().mockResolvedValueOnce(reply({command_id:'cmd',action:'next-match'}))
      .mockResolvedValueOnce(reply(current))
    vi.stubGlobal('fetch', fetch)
    await expect(executeFork(scope, capability, current, preview, new AbortController().signal)).rejects.toThrow('Unexpected native Working Draft')
    const [url, options] = fetch.mock.calls[0]
    expect(url).toBe('/admin/runs/run/branches/branch/calendar-tour/native-fork/execute')
    expect(options.headers).toEqual({Authorization:'Bearer '+capability,'Content-Type':'application/json','X-Gen2-Snapshot':current.snapshot})
    expect(options.credentials).toBe('omit')
    expect(fetch.mock.calls[1][1].headers).toEqual({Authorization:'Bearer '+capability})
  })

  it('accepts only a new native Saved HEAD whose receipt and independent read agree', async () => {
    const dirty = position(false)
    const clean = position()
    clean.snapshot = f('7'); clean.saved_root = f('8')
    clean.inspection = {...clean.inspection, saved_head_revision_id:'new', draft_version:4}
    const receipt = {schema_version:'gen2_native_fork_save_receipt.v1',run_id:'run',branch_id:'branch',
      snapshot:clean.snapshot,report:{saved:true,saved_head:'new',saved_root:clean.saved_root,draft_link:clean.draft_link,
        draft_version:4,tour_fingerprint:clean.inspection.tour_fingerprint,
        checkpoint_fingerprint:clean.inspection.checkpoint_fingerprint}}
    const fetch = vi.fn().mockResolvedValueOnce(reply(receipt)).mockResolvedValueOnce(reply(clean))
    vi.stubGlobal('fetch', fetch)
    await expect(saveFork(scope, capability, dirty, new AbortController().signal)).resolves.toEqual(clean)
    fetch.mockResolvedValueOnce(reply(receipt)).mockResolvedValueOnce(reply({...clean, snapshot:f('9')}))
    await expect(saveFork(scope, capability, dirty, new AbortController().signal)).rejects.toThrow('Unexpected native Saved position')
  })
})
