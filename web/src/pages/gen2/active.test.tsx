import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { LanguageProvider } from '../../i18n/LanguageContext'
import { ActiveTour } from './ActiveTour'
import { reviewBestN } from './BestNReview'
import { active, checkRead, execute, requireCurrent, save, selection, type Active, type Preview } from './api'

const scope = { runId: 'run', branchId: 'branch' }
const first = {
  run_id: 'run', branch_id: 'branch', saved_head_revision_id: 'saved-1',
  draft_version: 0, snapshot: 'a'.repeat(64), checkpoint_fingerprint: 'b'.repeat(64),
  tour_fingerprint: 'c'.repeat(64), schema_version: 'gen2_admin_read.v2',
  verification: 'active_window_only', complete_edition_history: false, full_replay_performed: false,
  data: {
    history_mode: 'parallel', saved: true, closed_edition_count: 2,
    week: {season_index: 0, week: 61}, transition_blockers: ['entry'], season_transition_blockers: ['entry'],
    leaders: [], players: [], live_editions: [],
    pending_opening_entry: {supported: true, command_id: 'from-service', command_data: {scope: 'checked'}, operations: {}}
  }
} as unknown as Active

function response(data: unknown) {
  return new Response(JSON.stringify(data))
}
function mount() {
  render(<LanguageProvider><ActiveTour {...scope}/></LanguageProvider>)
}
async function propose() {
  const reason = await screen.findByTestId('reason')
  fireEvent.change(reason, {target: {value: 'Review'}})
  return screen.getByRole('button', {name: /Preview/})
}
afterEach(() => { vi.unstubAllGlobals() })

describe('Gen II active Admin', () => {
  it('rejects foreign, stale and overstated history', () => {
    expect(() => checkRead(first, {...scope, runId: 'other'}, first.verification)).toThrow()
    expect(() => checkRead(first, {...scope, branchId: 'other'}, first.verification)).toThrow()
    expect(() => checkRead({...first, complete_edition_history: true}, scope, first.verification)).toThrow()
    for (const patch of [{draft_version: 2}, {saved_head_revision_id: 'new'}, {snapshot: 'd'.repeat(64)}]) {
      expect(() => requireCurrent({...first, ...patch}, first)).toThrow()
    }
  })
  it('rejects mismatched Race, Branch or selection before consent', () => {
    const field = {
      schema_version: 'world_tour_finals_participant_selection_snapshot.v1',
      run_id: 'run', branch_id: 'branch', finals_event_id: 'finals',
      race_snapshot_fingerprint: 'race', participant_capacity: 1,
      participants: [{ player_id: 'player', direct_entry_event_ids: [] }]
    }
    const proposed = (patch: Partial<typeof field>) => ({
      run_id: 'run', branch_id: 'branch', impact: {entry: {
        schema_version: 'fax_finals_week.v1', draws: ['finals'], race: 'race',
        component: {finals_participant_snapshots: [{payload_json: JSON.stringify({...field, ...patch})}]}
      }}
    }) as unknown as Preview
    expect(selection(proposed({}))).toEqual(field)
    expect(() => selection(proposed({race_snapshot_fingerprint: 'old'}))).toThrow()
    expect(() => selection(proposed({branch_id: 'other'}))).toThrow()
    expect(() => selection(proposed({participant_capacity: 2}))).toThrow()
  })
  it('rejects missing operating mode before presenting a command', async () => {
    vi.stubGlobal('fetch', async () => response({...first, data: {...first.data, history_mode: undefined}}))
    await expect(active(scope, new AbortController().signal)).rejects.toThrow()
  })
  it('prevents commands during serial reading and ignores a cancelled response', async () => {
    let finish!: (data: Response) => void
    vi.stubGlobal('fetch', async (url: string) => {
      if (url.endsWith('/active')) return response({...first, data: {...first.data, history_mode: 'serial'}})
      return new Promise<Response>(resolve => { finish = resolve })
    })
    mount()
    const preview = await propose()
    fireEvent.click(screen.getByTestId('verify'))
    expect(preview).toBeDisabled()
    fireEvent.click(screen.getByTestId('cancel'))
    finish(response({}))
    await waitFor(() => expect(preview).toBeEnabled())
    expect(screen.queryByTestId('gen2-error')).toBeNull()
  })
  it('binds FAX inputs, clears approval and replaces the old history on Execute', async () => {
    let finish!: (data: Response) => void
    let current = first
    vi.stubGlobal('fetch', async (url: string, init: RequestInit) => {
      if (url.endsWith('/active')) return response(current)
      if (url.includes('/verified')) return new Promise<Response>(resolve => { finish = resolve })
      const body = JSON.parse(String(init.body))
      expect(init.headers).toMatchObject({'X-Gen2-Snapshot': first.snapshot})
      if (url.endsWith('/preview')) {
        expect(body).toMatchObject({command_id: 'from-service', action: 'resolve-live-entry', data: {scope: 'checked'}})
        return response({schema_version: 'calendar_tour_command_preview.v1', command: body, impact: {},
          run_id: 'run', branch_id: 'branch', preview_fingerprint: 'f'.repeat(64)})
      }
      expect(url.endsWith('/execute')).toBe(true)
      expect(body.explicit_confirmation).toBe(true)
      current = {...first, snapshot: 'e'.repeat(64), draft_version: 1, data: {...first.data, saved: false}}
      return response({command_id: 'from-service', action: 'resolve-live-entry'})
    })
    mount()
    const preview = await propose()
    fireEvent.click(screen.getByTestId('verify'))
    fireEvent.click(preview)
    expect(await screen.findByTestId('execute')).toBeDisabled()
    fireEvent.click(screen.getByTestId('consent'))
    fireEvent.click(screen.getByTestId('execute'))
    expect(await screen.findByTestId('save')).toBeDisabled()
    finish(response({}))
    await waitFor(() => expect(screen.getByTestId('active')).toHaveAttribute('data-saved', 'false'))
    expect(screen.queryByTestId('execute')).toBeNull()
    expect(screen.getByTestId('history-state')).toHaveAttribute('data-verified', 'false')
  })
  it.each(['timeout', 'network', 'interrupted', 'unavailable', 'corruption'])('keeps the write deadline independent of history %s', async fault => {
    let rejectRead!: (error: Error) => void
    let answerRead!: (result: Response) => void
    let finishWrite!: (value: Response) => void
    let writeSignal!: AbortSignal
    let current = first
    vi.stubGlobal('fetch', async (url: string, init: RequestInit) => {
      if (url.endsWith('/active')) return response(current)
      if (url.includes('/verified')) return new Promise<Response>((resolve, reject) => {
        rejectRead = reject
        answerRead = resolve
      })
      if (url.endsWith('/preview')) return response({
        schema_version: 'calendar_tour_command_preview.v1', command: JSON.parse(String(init.body)),
        impact: {}, run_id: 'run', branch_id: 'branch', preview_fingerprint: 'f'.repeat(64)
      })
      expect(url.endsWith('/execute')).toBe(true)
      writeSignal = init.signal!
      return new Promise<Response>(resolve => { finishWrite = resolve })
    })
    mount()
    const preview = await propose()
    fireEvent.click(screen.getByTestId('verify'))
    fireEvent.click(preview)
    fireEvent.click(await screen.findByTestId('consent'))
    fireEvent.click(screen.getByTestId('execute'))
    await waitFor(() => expect(writeSignal.aborted).toBe(false))
    if (fault === 'corruption') {
      rejectRead(new Error('Invalid segment'))
      expect(await screen.findByTestId('gen2-error')).toHaveTextContent('Invalid segment')
      expect(screen.queryByTestId('active')).toBeNull()
      expect(writeSignal.aborted).toBe(true)
      return
    }
    if (fault === 'unavailable') answerRead(new Response('', {status: 503}))
    else if (fault === 'interrupted') {
      const truncated = response({})
      vi.spyOn(truncated, 'json').mockRejectedValue(new TypeError('Stream interrupted'))
      answerRead(truncated)
    } else if (fault === 'network') rejectRead(new TypeError('Network unavailable'))
    else rejectRead(new DOMException('Deadline reached', 'TimeoutError'))
    const notice = fault === 'timeout' ? /120 s/ : /unavailable|není dostupná/i
    await waitFor(() => expect(screen.getByTestId('history-state')).toHaveTextContent(notice))
    expect(writeSignal.aborted, 'history failure cancelled the foreground write').toBe(false)
    expect(screen.getByTestId('history-state')).toHaveAttribute('data-verified', 'false')
    expect(screen.getByTestId('execute')).toBeDisabled()
    current = {...first, snapshot: 'e'.repeat(64), draft_version: 1, data: {...first.data, saved: false}}
    finishWrite(response({command_id: 'from-service', action: 'resolve-live-entry'}))
    expect(await screen.findByTestId('save')).toBeDisabled()
    expect(screen.getByTestId('active')).toHaveAttribute('data-saved', 'false')
    expect(screen.getByTestId('history-state')).toHaveAttribute('data-verified', 'false')
    expect(screen.queryByTestId('gen2-error')).toBeNull()
  })
  it('allows one confirmed Save during a cooperative serial read even when the network fails', async () => {
    let current: Active = {...first, draft_version: 1, data: {...first.data, saved: false,
      history_mode: 'serial', cooperative_history: true}}
    let failRead!: (error: Error) => void
    let finish!: (value: Response) => void
    let sent!: AbortSignal
    let writes = 0
    vi.stubGlobal('fetch', async (url: string, init: RequestInit) => {
      if (url.endsWith('/active')) return response(current)
      if (url.includes('/verified')) return new Promise<Response>((_, reject) => { failRead = reject })
      expect(url.endsWith('/save')).toBe(true)
      writes++
      sent = init.signal!
      return new Promise<Response>(resolve => { finish = resolve })
    })
    mount()
    fireEvent.click(await screen.findByTestId('save-consent'))
    fireEvent.click(screen.getByTestId('verify'))
    expect(screen.getByTestId('save')).toBeEnabled()
    fireEvent.click(screen.getByTestId('save'))
    failRead(new TypeError('Lost connection'))
    await waitFor(() => expect(screen.getByTestId('history-state')).toHaveTextContent(/unavailable|není dostupná/i))
    expect(sent.aborted).toBe(false)
    current = {...first, snapshot: 'e'.repeat(64), saved_head_revision_id: 'saved-2'}
    const owner = {run_id: 'run', branch_id: 'branch'}
    finish(response({...owner, schema_version: 'calendar_tour_save_receipt.v1',
      saved_revision: {...owner, revision_id: 'saved-2'},
      working_draft: {status: 'clean', change_count: 0, draft_version: 0, base_saved_revision_id: 'saved-2'}}))
    await waitFor(() => expect(screen.getByTestId('active')).toHaveAttribute('data-head', 'saved-2'))
    expect(screen.getByTestId('history-state')).toHaveAttribute('data-verified', 'false')
    expect(writes).toBe(1)
  })
  it('fails closed if Save acknowledges a different Branch', async () => {
    vi.stubGlobal('fetch', async () => response({ run_id: 'run', branch_id: 'other' }))
    await expect(save(scope, first, new AbortController().signal)).rejects.toThrow('Foreign')
  })
})

function bestNPosition(seasonBoundary: boolean, weeks = 61) {
  const calendar = {schema_version: 'run_calendar.v1', weeks_per_year: weeks, season_start_year_week: 1,
    start_year: 2000, season_count: 2}
  const week = {calendar, season_index: 0, week: seasonBoundary ? weeks : 10}
  const target = {calendar, season_index: seasonBoundary ? 1 : 0, week: seasonBoundary ? 1 : 11}
  const current = {...first, data: {...first.data, current_best_n: 15, week}}
  const transition: Preview = {
    schema_version: 'calendar_tour_command_preview.v1', run_id: 'run', branch_id: 'branch',
    command: {
      action: seasonBoundary ? 'season-transition' : 'transition', command_id: 'next',
      expected_saved_head: first.saved_head_revision_id, expected_checkpoint_fingerprint: first.checkpoint_fingerprint,
      expected_tour_fingerprint: first.tour_fingerprint, edition_id: null, seed: 1,
      operator_label: 'Admin', audit_reason: 'Ranking review', data: {},
    },
    preview_fingerprint: 'd'.repeat(64), impact: {target_week: target, ranking_fingerprint: 'e'.repeat(64)},
  }
  return {current, transition, target}
}

function bestNPanel(fault = '', boundary = false, rankingOnly = false, weeks = 61) {
  const panelScope = {...scope, rankingOnly}
  const {current, transition, target} = bestNPosition(boundary, weeks)
  const report = {
    schema: 'ordinary-ranking-impact.v2', run_id: 'run', branch_id: 'branch', review_only: true,
    player_positions_projected: true, review_fingerprint: 'f'.repeat(64), previous: {best_n: 15},
    request: {
      expected_revision: first.saved_head_revision_id, season_index: target.season_index, week: target.week, best_n: 12,
      transition: {command: transition.command, expected_preview_fingerprint: transition.preview_fingerprint},
    },
    publications_in_scope: 1, warnings: boundary ? [] : ['MID_SEASON_CHANGE'],
    entry_references: [{edition_id: 'A', role: 'main_seed', also_used_for_lucky_losers: true}],
    projection: {baseline_fingerprint: transition.impact.ranking_fingerprint, proposed_fingerprint: '1'.repeat(64),
      roster_size: 2, changes: [{player_id: 'p', prior_rank: 1, proposed_rank: 2, prior_points: 9, proposed_points: 7}]},
  }
  const amendment = {
    review_fingerprint: report.review_fingerprint, proposed_fingerprint: report.projection.proposed_fingerprint,
    decided_week: current.data.week, effective_week: target, ranking: {best_n: 12},
  }
  const calls: string[] = []
  vi.stubGlobal('fetch', async (url: string, init: RequestInit) => {
    const endpoint = url.slice(url.lastIndexOf('/') + 1)
    calls.push(endpoint)
    if (endpoint === (rankingOnly ? 'window' : 'active')) return response({...current, snapshot: '2'.repeat(64),
      draft_version: 1, data: {...current.data, saved: false}})
    const body = JSON.parse(String(init.body))
    if (endpoint === 'impact') {
      expect(body).toEqual(report.request)
      if (fault === 'witness') report.request.transition.expected_preview_fingerprint = '0'.repeat(64)
      if (fault === 'baseline') report.projection.baseline_fingerprint = '0'.repeat(64)
      const row = report.projection.changes[0]
      if (fault === 'duplicate') report.projection.changes.push({...row, prior_rank: 2, proposed_rank: 1})
      if (fault === 'sameRank') report.projection.changes.push({...row, player_id: 'p2', prior_rank: 2})
      if (fault === 'rank') row.proposed_rank = 3
      if (fault === 'fraction') row.prior_rank = 1.5
      if (fault === 'negative') row.prior_points = -1
      return response(report)
    }
    if (endpoint === 'preview') {
      if (fault === 'extra') body.extra = 'unreviewed'
      if (fault === 'points') report.projection.changes[0].proposed_points++
      if (fault === 'warning') report.warnings = []
      if (fault === 'reference') report.entry_references[0].also_used_for_lucky_losers = false
      if (fault === 'effective') amendment.effective_week = current.data.week
      if (fault === 'review') amendment.review_fingerprint = '0'.repeat(64)
      const review = Object.fromEntries(Object.entries(report).reverse())
      return response({...transition, command: body, preview_fingerprint: '3'.repeat(64),
        impact: {review, amendment: {...amendment, command_id: body.command_id}}})
    }
    if (endpoint !== 'execute') throw Error('Unexpected request')
    if (fault === 'receipt') amendment.ranking.best_n++
    return response({command_id: body.command.command_id, action: 'policy',
      amendment: {...amendment, command_id: body.command.command_id}})
  })
  const {signal} = new AbortController()
  return {current, transition, calls, signal, panelScope,
    review: () => reviewBestN(panelScope, current, transition, 12, signal)}
}

describe('Best N publication review', () => {
  it.each([false, true])('binds the impact, proposal and receipt at season boundary=%s', async boundary => {
    const panel = bestNPanel('', boundary)
    const result = await panel.review()
    expect(result.report.projection.changes[0].proposed_points).toBe(7)
    expect(panel.calls).toEqual(['impact', 'preview'])
    const draft = await execute(scope, panel.current, result.preview, panel.signal)
    expect(draft.data.saved).toBe(false)
    expect(panel.calls).toEqual(['impact', 'preview', 'execute', 'active'])
  })

  it.each([false, true])('reads the dedicated ranking window after Execute with season boundary=%s', async boundary => {
    const panel = bestNPanel('', boundary, true)
    const result = await panel.review()
    const draft = await execute(panel.panelScope, panel.current, result.preview, panel.signal)
    expect(draft.data.saved).toBe(false)
    expect(panel.calls).toEqual(['impact', 'preview', 'execute', 'window'])
  })

  it('refuses a stale transition before requesting a projection', async () => {
    const panel = bestNPanel()
    panel.transition.command.expected_saved_head = 'stale'
    await expect(panel.review()).rejects.toThrow('Stale Best N transition')
    expect(panel.calls).toEqual([])
  })

  it('uses the Run clock for a 52-week season rollover', async () => {
    const panel = bestNPanel('', true, true, 52)
    const result = await panel.review()
    expect(result.report.request.season_index).toBe(1)
    expect(result.report.request.week).toBe(1)
  })

  it.each(['calendar', 'skipped', 'data', 'edition', 'digest'])(
    'blocks an invalid %s before asking for the projection', async fault => {
      const panel = bestNPanel('', false, true, 52)
      const transition = panel.transition
      const target = transition.impact.target_week!
      if (fault === 'calendar') target.calendar = {...target.calendar, weeks_per_year: 61}
      if (fault === 'skipped') target.week++
      if (fault === 'data') transition.command.data = {other: true}
      if (fault === 'edition') transition.command.edition_id = 'stale'
      if (fault === 'digest') transition.preview_fingerprint = 'invalid'
      await expect(panel.review()).rejects.toThrow('Invalid Best N publication boundary')
      expect(panel.calls).toEqual([])
    },
  )

  it('rejects extra command fields in the returned preview', async () => {
    const panel = bestNPanel('extra')
    await expect(panel.review()).rejects.toThrow('Unexpected Preview')
    expect(panel.calls).toEqual(['impact', 'preview'])
  })

  it.each(['witness', 'baseline', 'duplicate', 'sameRank', 'rank', 'fraction', 'negative'])(
    'rejects a mismatched initial %s', async fault => {
      const panel = bestNPanel(fault)
      await expect(panel.review()).rejects.toThrow('Unexpected Best N')
      expect(panel.calls).toEqual(['impact'])
    },
  )

  it.each(['points', 'warning', 'reference', 'effective', 'review'])(
    'blocks a changed %s despite a repeated report fingerprint', async fault => {
      const panel = bestNPanel(fault)
      await expect(panel.review()).rejects.toThrow('does not match the reviewed change')
      expect(panel.calls).toEqual(['impact', 'preview'])
    },
  )

  it('rejects a divergent amendment before offering to save the draft', async () => {
    const panel = bestNPanel('receipt')
    const result = await panel.review()
    await expect(execute(scope, panel.current, result.preview, panel.signal)).rejects.toThrow('Best N receipt')
    expect(panel.calls).toEqual(['impact', 'preview', 'execute'])
  })
})
