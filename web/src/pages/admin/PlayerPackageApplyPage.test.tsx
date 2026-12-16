// Component contract only: API boundaries are mocked. Real API/SQLite/browser evidence is separate.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { Link, MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { LanguageProvider } from '../../i18n/LanguageContext'
import { PlayerPackageRequestError } from '../../api/playerPackageApply'
import { PlayerPackageApplyPage } from './PlayerPackageApplyPage'

const common = vi.hoisted(() => ({
  getBranchWorkingDraft: vi.fn(), getRunPackageState: vi.fn(), listRunBranches: vi.fn(),
  listRunContainers: vi.fn(), saveRunPackageWorkingDraft: vi.fn(), inspectCalendarStandaloneMatch: vi.fn()
}))
const player = vi.hoisted(() => ({
  getPlayerPackageApplySource: vi.fn(), previewPlayerPackageApplication: vi.fn(),
  confirmPlayerPackageApplication: vi.fn()
}))
vi.mock('../../api/client', () => common)
vi.mock('../../api/playerPackageApply', async importOriginal => ({
  ...await importOriginal<typeof import('../../api/playerPackageApply')>(), ...player
}))
vi.mock('../CalendarStandaloneMatchPanel', () => ({
  CalendarStandaloneMatchPanel: ({ savedHead }: { savedHead: string }) =>
    <div data-testid="standalone-panel">{savedHead}</div>
}))

const source = {
  package_id: 'synthetic', source_version: 1, source_fingerprint: 'a'.repeat(64),
  document: {
    schema_version: 1, package_id: 'synthetic', package_type: 'Player', source_version: 1,
    provenance: { synthetic: true }, explicit_scope: ['players'], children: [], parent_source_fingerprint: null,
    entities: ['one', 'two'].map(source_entity_id => ({
      source_entity_id, entity_kind: 'player.definition.v1', entity_schema_version: 1, scope: 'players',
      valid: true, references: [], payload: {
        given_name: 'Alex', family_name: source_entity_id, birth_year: 1980, birth_year_week: 60,
        time_basis: { weeks_per_year: 61, season_start_year_week: 37, schema_version: 'player_time_basis.v1' },
        baseline: { as_of: { year: 2000, year_week: 37 } },
        origin_country_ref: { source_package_id: 'synthetic-world', source_entity_id: 'origin' },
        sporting_representation: {
          kind: 'Country', country_ref: { source_package_id: 'synthetic-world', source_entity_id: 'sport' }
        }
      }
    }))
  }
}
let draft: {
  run_id: string; branch_id: string; draft_id: string; base_saved_revision_id: string;
  saved_viewer_branch_id: string; proposed_viewer_branch_id: string; current_viewer_branch_id: string;
  status: 'clean' | 'dirty'; change_count: number; draft_version: number; can_save: boolean;
}
let copied: unknown[] = []
function previewResult(branch = 'b') {
  return {
    run_id: 'r', branch_id: branch, saved_head_revision_id: draft.base_saved_revision_id,
    draft_version: draft.draft_version, current_state_fingerprint: 'b'.repeat(64),
    preview_fingerprint: 'c'.repeat(64), document: source.document,
    additions: ['synthetic/one', 'synthetic/two'], unchanged: [], updates: [],
    not_included: [], unresolved: [], automatically_resolvable: [], invalid: [], conflicts: [],
    player_review: { intent: {}, can_apply: true, errors: [], runtime: {} }
  }
}
function savedRuntime(branch = 'b') {
  return {
    schema_version: 'calendar_standalone_match_inspection.v2', run_id: 'r', branch_id: branch,
    run_calendar: { schema_version: 'run_calendar.v1', weeks_per_year: 52, season_start_year_week: 1, start_year: 1990, season_count: 2 },
    saved_head_revision_id: draft.base_saved_revision_id, draft_version: draft.draft_version,
    initial_world_fingerprint: 'e'.repeat(64), player_ids: copied.map((_item, index) => 'runtime-' + index),
    match: null, match_fingerprint: null, saved: false
  }
}
function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(<QueryClientProvider client={client}><LanguageProvider>
    <MemoryRouter initialEntries={['/admin/packages/players/synthetic/versions/1/apply?run=r&branch=b']}>
      <Routes><Route path="/admin/packages/players/:packageId/versions/:sourceVersion/apply" element={<>
        <Link to="?run=r&branch=b2">Change target via navigation</Link><PlayerPackageApplyPage />
      </>} /></Routes>
    </MemoryRouter>
  </LanguageProvider></QueryClientProvider>)
}
async function ready() {
  await waitFor(() => expect(screen.getByRole('button', { name: 'Prepare preview' })).toBeEnabled())
}
async function review() {
  await ready()
  fireEvent.click(screen.getByRole('button', { name: 'Prepare preview' }))
  await screen.findByRole('button', { name: 'Confirm into Working' })
}
async function approve() {
  fireEvent.click(screen.getByLabelText('I approve the reviewed selection and its application to Working in this Branch.'))
  fireEvent.click(screen.getByRole('button', { name: 'Confirm into Working' }))
}

beforeEach(() => {
  vi.clearAllMocks()
  sessionStorage.clear()
  localStorage.setItem('squash-engine-language-v1', 'en')
  vi.stubGlobal('crypto', { randomUUID: () => 'synthetic-command' })
  draft = {
    run_id: 'r', branch_id: 'b', draft_id: 'd', base_saved_revision_id: 'saved-1',
    saved_viewer_branch_id: 'b', proposed_viewer_branch_id: 'b', current_viewer_branch_id: 'b',
    status: 'clean', change_count: 0, draft_version: 1, can_save: false
  }
  copied = []
  player.getPlayerPackageApplySource.mockResolvedValue(source)
  common.listRunContainers.mockResolvedValue({ run_containers: [{
    run_id: 'r', display_name: 'Synthetic Run', read_only: false,
    metadata_json: { run_calendar: { weeks_per_year: 52, season_start_year_week: 1, start_year: 1990 } }
  }] })
  common.listRunBranches.mockImplementation(async () => ({
    run_branches: ['b', 'b2'].map(branch_id => ({
      run_id: 'r', branch_id, display_name: branch_id, read_only: false, saved_head_revision_id: draft.base_saved_revision_id
    }))
  }))
  common.getBranchWorkingDraft.mockImplementation(async (_run, branch) => ({ ...draft, branch_id: branch }))
  common.getRunPackageState.mockImplementation(async (_run, branch) => ({
    state: { run_id: 'r', branch_id: branch, entities: copied }, fingerprint: 'b'.repeat(64)
  }))
  player.previewPlayerPackageApplication.mockImplementation(async (_run, branch) => previewResult(branch))
  player.confirmPlayerPackageApplication.mockImplementation(async (_run, branch, body) => {
    draft = { ...draft, status: 'dirty', change_count: 1, draft_version: 2, can_save: true }
    copied = source.document.entities
    return { state: { run_id: 'r', branch_id: branch }, state_fingerprint: 'd'.repeat(64), draft_version: 2,
      already_applied: false, command_id: body.application.command_id }
  })
  common.inspectCalendarStandaloneMatch.mockImplementation(async (_run, branch) => savedRuntime(branch))
  common.saveRunPackageWorkingDraft.mockImplementation(async () => {
    draft = { ...draft, status: 'clean', change_count: 0, draft_version: 3, can_save: false, base_saved_revision_id: 'saved-2' }
    return { run_id: 'r', branch_id: 'b', saved_revision: { revision_id: 'saved-2' }, working_draft: draft }
  })
})
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

describe('Player source application authority boundary', () => {
  it('requires preview, explicit confirmation and a separate whole-Working Save', async () => {
    mount()
    await review()
    expect(player.confirmPlayerPackageApplication).not.toHaveBeenCalled()
    expect(screen.getByRole('button', { name: 'Confirm into Working' })).toBeDisabled()
    await approve()
    await waitFor(() => expect(screen.getByLabelText('Save the entire current Working Draft, including all other pending changes.')).toBeEnabled())
    expect(common.saveRunPackageWorkingDraft).not.toHaveBeenCalled()

    const body = player.confirmPlayerPackageApplication.mock.calls[0][2]
    expect(body.source).toEqual({ package_id: 'synthetic', source_version: 1, source_fingerprint: 'a'.repeat(64) })
    expect(body).not.toHaveProperty('document')
    expect(body.explicit_confirmation).toBe(true)
    expect(body.expected_draft_version).toBe(1)
    expect(body.expected_preview_fingerprint).toBe('c'.repeat(64))
    expect(body.application.selected_entities).toEqual(['synthetic/one', 'synthetic/two'])
    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled()

    fireEvent.click(screen.getByLabelText('Save the entire current Working Draft, including all other pending changes.'))
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(common.saveRunPackageWorkingDraft).toHaveBeenCalledWith('r', 'b', 2))
    await waitFor(() => expect(screen.getByRole('button', { name: 'Open a standalone match' })).toBeEnabled())
    fireEvent.click(screen.getByRole('button', { name: 'Open a standalone match' }))
    expect(screen.getByTestId('standalone-panel')).toHaveTextContent('saved-2')

    draft = { ...draft, base_saved_revision_id: 'saved-after-match', draft_version: 4 }
    fireEvent.click(screen.getByRole('button', { name: 'Reload Saved and Working' }))
    await waitFor(() => expect(screen.getByTestId('standalone-panel')).toHaveTextContent('saved-after-match'))
  })

  it('invalidates reviewed consent whenever the selected players change', async () => {
    mount()
    await review()
    fireEvent.click(screen.getByLabelText('I approve the reviewed selection and its application to Working in this Branch.'))
    fireEvent.click(screen.getByLabelText('Select Alex one · synthetic/one'))
    expect(screen.queryByRole('button', { name: 'Confirm into Working' })).not.toBeInTheDocument()
    expect(player.confirmPlayerPackageApplication).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: 'Prepare preview' }))
    await waitFor(() => expect(player.previewPlayerPackageApplication).toHaveBeenCalledTimes(2))
    expect(player.previewPlayerPackageApplication.mock.calls[1][2].application.selected_entities).toEqual(['synthetic/two'])
  })

  it('ignores a late preview response after navigation changes the target', async () => {
    let finish!: (value: ReturnType<typeof previewResult>) => void
    player.previewPlayerPackageApplication.mockImplementationOnce(() => new Promise(resolve => { finish = resolve }))
    mount()
    await ready()
    fireEvent.click(screen.getByRole('button', { name: 'Prepare preview' }))
    await waitFor(() => expect(player.previewPlayerPackageApplication).toHaveBeenCalledTimes(1))
    fireEvent.click(screen.getByText('Change target via navigation'))
    finish(previewResult('b'))
    await waitFor(() => expect(screen.getByRole('button', { name: 'Prepare preview' })).toBeEnabled())
    expect(screen.queryByRole('button', { name: 'Confirm into Working' })).not.toBeInTheDocument()
    expect(player.confirmPlayerPackageApplication).not.toHaveBeenCalled()
  })

  it('retains the exact uncertain command through reload and retries without a fresh preview', async () => {
    player.confirmPlayerPackageApplication.mockRejectedValueOnce(new PlayerPackageRequestError('response lost', 0, true))
    const mounted = mount()
    await review()
    await approve()
    await waitFor(() => expect(screen.getByRole('button', { name: 'Verify by exact retry' })).toBeEnabled())
    const original = JSON.parse(JSON.stringify(player.confirmPlayerPackageApplication.mock.calls[0][2]))
    expect(screen.getByLabelText('Run')).toBeDisabled()
    expect(sessionStorage.getItem('player-package-application:synthetic:1')).not.toBeNull()
    mounted.unmount()

    mount()
    const retry = await screen.findByRole('button', { name: 'Verify by exact retry' })
    fireEvent.click(retry)
    await waitFor(() => expect(player.confirmPlayerPackageApplication).toHaveBeenCalledTimes(2))
    expect(player.confirmPlayerPackageApplication.mock.calls[1][2]).toEqual(original)
    await waitFor(() => expect(sessionStorage.getItem('player-package-application:synthetic:1')).toBeNull())
    expect(player.previewPlayerPackageApplication).toHaveBeenCalledTimes(1)
  })

  it('uses explicit date mapping and leaves the immutable source document untouched', async () => {
    mount()
    await review()
    const first = player.previewPlayerPackageApplication.mock.calls[0][2]
    expect(first.application.date_mappings).toEqual({})
    fireEvent.click(screen.getByLabelText('Select Alex two · synthetic/two'))
    fireEvent.click(screen.getAllByText('Review date mapping')[0])
    fireEvent.click(screen.getAllByLabelText('Use explicitly entered target dates')[0])
    expect(screen.getByLabelText('Baseline year · synthetic/one')).toHaveValue(1990)
    expect(screen.getByLabelText('Baseline week · synthetic/one')).toHaveValue(1)
    fireEvent.change(screen.getByLabelText('Birth year · synthetic/one'), { target: { value: '1970' } })
    fireEvent.change(screen.getByLabelText('Birth week · synthetic/one'), { target: { value: '52' } })
    fireEvent.click(screen.getByRole('button', { name: 'Prepare preview' }))
    await waitFor(() => expect(player.previewPlayerPackageApplication).toHaveBeenCalledTimes(2))
    const second = player.previewPlayerPackageApplication.mock.calls[1][2]
    expect(second.application.date_mappings).toEqual({
      'synthetic/one': { birth_year: 1970, birth_year_week: 52, as_of: { year: 1990, year_week: 1 } }
    })
    expect(source.document.entities[0].payload.birth_year_week).toBe(60)
    expect(source.document.entities[0].payload.baseline.as_of).toEqual({ year: 2000, year_week: 37 })
    expect(second).not.toHaveProperty('document')
  })
  it('shows server-reviewed source and target ages, object mapping and separate country roles', async () => {
    player.previewPlayerPackageApplication.mockImplementationOnce(async () => ({
      ...previewResult(), player_review: {
        intent: {}, can_apply: true, errors: [], runtime: {
          schema_version: 'player_runtime_review.v1',
          target_calendar: { weeks_per_year: 52 },
          players: [{
            source_label: 'synthetic/one', display_name: 'Alex one', run_local_id: 3, player_id: 'runtime-one',
            source_time_basis: { weeks_per_year: 61 }, source_birth: { year: 1980, year_week: 60 },
            source_as_of: { year: 2000, year_week: 37 }, target_birth: { year: 1970, year_week: 52 },
            target_as_of: { year: 1990, year_week: 1 }, age_years: 19, age_weeks: 989,
            source_age_years: 19, source_age_weeks: 1197,
            origin_country_run_local_id: 1, representation_country_run_local_id: 2,
            origin_country_ref: { source_package_id: 'synthetic-world', source_entity_id: 'origin' },
            sporting_representation: {
              kind: 'Country', country_ref: { source_package_id: 'synthetic-world', source_entity_id: 'sport' }
            },
            explicit_date_mapping: {
              birth_year: 1970, birth_year_week: 52, as_of: { year: 1990, year_week: 1 }
            }, locked_from_initial_pool: true, attributes_changed: false, state: 'new'
          }]
        }
      }
    }))
    mount()
    await review()
    const table = within(screen.getByRole('table', { name: 'Server player preview' }))
    expect(table.getByText('synthetic-world/origin')).toBeInTheDocument()
    expect(table.getByText('synthetic-world/sport')).toBeInTheDocument()
    expect(table.getByText(/1970 \/ W52/)).toBeInTheDocument()
    expect(table.getByText('Source: 19 years · 1197 weeks')).toBeInTheDocument()
    expect(table.getByText('Target: 19 years · 989 weeks')).toBeInTheDocument()
    expect(table.getByText(/Explicitly mapped/)).toBeInTheDocument()
    expect(table.getByText(/runtime-one/)).toBeInTheDocument()
  })

  it('does not infer playable runtime players from copied Package definitions', async () => {
    copied = source.document.entities
    common.inspectCalendarStandaloneMatch.mockImplementation(async () => ({ ...savedRuntime(), player_ids: [] }))
    mount()
    await screen.findByText(/The Saved initial world does not contain two eligible player identities/)
    expect(screen.queryByRole('button', { name: 'Open a standalone match' })).not.toBeInTheDocument()
    expect(common.inspectCalendarStandaloneMatch).toHaveBeenCalledWith('r', 'b')
  })

  it('requires a new preview and keep_run for a materialized-definition collision', async () => {
    player.previewPlayerPackageApplication.mockImplementation(async (_run, _branch, body) => {
      const resolved = body.application.conflict_resolutions['synthetic/one'] === 'keep_run'
      return {
        ...previewResult(),
        conflicts: resolved ? [] : ['synthetic/one:local_divergence', 'synthetic/one:materialized_definition'],
        player_review: { intent: {}, can_apply: resolved, errors: [], runtime: resolved ? {
          schema_version: 'player_runtime_review.v1', target_calendar: { weeks_per_year: 52 },
          players: [{
            source_label: 'synthetic/one', display_name: 'Alex one retained', run_local_id: 3, player_id: 'runtime-one',
            source_time_basis: { weeks_per_year: 61 }, source_birth: { year: 1980, year_week: 60 },
            source_as_of: { year: 2000, year_week: 37 }, target_birth: { year: 1970, year_week: 52 },
            target_as_of: { year: 1990, year_week: 1 }, age_years: 19, age_weeks: 989,
            source_age_years: 19, source_age_weeks: 1197,
            origin_country_run_local_id: 1, representation_country_run_local_id: 2,
            origin_country_ref: { source_package_id: 'retained-world', source_entity_id: 'old-origin' },
            sporting_representation: {
              kind: 'Country', country_ref: { source_package_id: 'retained-world', source_entity_id: 'old-sport' }
            },
            explicit_date_mapping: {
              birth_year: 1970, birth_year_week: 52, as_of: { year: 1990, year_week: 1 }
            },
            locked_from_initial_pool: true, attributes_changed: false, state: 'unchanged'
          }]
        } : {} }
      }
    })
    mount()
    await review()
    expect(screen.getByRole('button', { name: 'Confirm into Working' })).toBeDisabled()
    expect(screen.getByRole('option', { name: 'Use the source definition' })).toBeDisabled()
    fireEvent.change(screen.getByLabelText('Conflict decision · synthetic/one'), { target: { value: 'keep_run' } })
    expect(screen.queryByRole('button', { name: 'Confirm into Working' })).not.toBeInTheDocument()
    expect(player.confirmPlayerPackageApplication).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: 'Prepare preview' }))
    await screen.findByRole('button', { name: 'Confirm into Working' })
    expect(player.previewPlayerPackageApplication.mock.calls[1][2].application.conflict_resolutions)
      .toEqual({ 'synthetic/one': 'keep_run' })
    const retainedReview = within(screen.getByRole('table', { name: 'Server player preview' }))
    expect(retainedReview.getByText('retained-world/old-origin')).toBeInTheDocument()
    expect(retainedReview.getByText('retained-world/old-sport')).toBeInTheDocument()
    expect(retainedReview.queryByText('synthetic-world/origin')).not.toBeInTheDocument()
    expect(retainedReview.queryByText('synthetic-world/sport')).not.toBeInTheDocument()
    await approve()
    await waitFor(() => expect(player.confirmPlayerPackageApplication).toHaveBeenCalledTimes(1))
    expect(player.confirmPlayerPackageApplication.mock.calls[0][2].application.conflict_resolutions)
      .toEqual({ 'synthetic/one': 'keep_run' })
  })

})
