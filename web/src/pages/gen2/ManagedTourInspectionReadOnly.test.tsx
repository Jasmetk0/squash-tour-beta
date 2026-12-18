import {cleanup, render, screen} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {MemoryRouter} from 'react-router-dom'
import {afterEach, expect, it, vi} from 'vitest'

import type {TourProfile} from '../../api/gen2Managed'
import {inspectManagedAction} from '../../api/gen2ManagedActionRead'
import {LanguageProvider} from '../../i18n/LanguageContext'
import {ManagedTourInspectionReadOnly} from './ManagedTourInspectionReadOnly'

vi.mock('../../api/gen2ManagedActionRead', () => ({inspectManagedAction: vi.fn()}))
const inspect = vi.mocked(inspectManagedAction)
const profile: TourProfile = {id:'test-profile', kind:'tour', label:'Scoped tournament', edition_id:'selected',
  entry_count:2, adoption_schema:'native_qmain_adoption.v2'}
const week = {season_index:0, week:4, calendar:{schema_version:'run_calendar.v1', weeks_per_year:52,
  season_start_year_week:1, start_year:2000, season_count:2}}
const players = [{player_id:'a', name:'A player', status:'active'}, {player_id:'b', name:'B player', status:'active'}] as const
function match(edition_id: string, match_id: string) {
  return {edition_id, match_id, player_a_id:'a', player_b_id:'b', completed:false}
}
afterEach(() => {cleanup(); inspect.mockReset(); localStorage.clear()})

it('renders only the selected compact evidence and clears it on an unsuccessful reload', async () => {
  localStorage.setItem('squash-engine-language-v1', 'en')
  inspect.mockResolvedValueOnce({
    inspection:{schema:'gen2_calendar_tour_action_inspection.v1', ready:true, run:'run', branch:'branch',
      sportingBranch:'branch', savedHead:'saved', draftVersion:0, snapshot:'internal-test-token', checkpointFingerprint:'cp',
      transitionBlockers:[], seasonTransitionBlockers:[], tourFingerprint:'tour', saved:true, canInitialize:false,
      payload:{hidden:'internal-test-value'}, week, currentRanking:{week, policy:{best_n:15, policy_id:'policy'},
        rows:[{player_id:'a', rank:1, points:9}]}, authority:{run_id:'run', branch_id:'branch',
        saved_head_revision_id:'saved', saved:true, players, state:{week, editions:[]}}},
    nextSlot:{schema_version:'calendar_global_slot_inspection.v1', number:5, snapshot_fingerprint:null, completed:0,
      remaining:2, matches:[match('selected','next'), match('foreign','other')]},
    editionEvidence:new Map([
      ['selected',{matches:[{match_id:'played', slot:4, player_a_id:'a', player_b_id:'b',
        winner_player_id:'a', rally_count:35}], results:[]}],
      ['foreign',{matches:[{match_id:'excluded', slot:3, player_a_id:'a', player_b_id:'b',
        winner_player_id:'b', rally_count:84}], results:[]}],
    ]),
    auxiliary:{},
  })
  let failReload: (reason: Error) => void = () => {}
  inspect.mockImplementationOnce(() => new Promise((_, reject) => {failReload = reject}))
  const user = userEvent.setup()
  render(<MemoryRouter><LanguageProvider><ManagedTourInspectionReadOnly run="run" branch="branch" profile={profile} />
    </LanguageProvider></MemoryRouter>)
  expect(await screen.findByRole('heading',{name:'Current ranking'})).toBeInTheDocument()
  expect(screen.getByText(/Scoped tournament: A player : B player/)).toBeInTheDocument()
  expect(screen.getByText(/Rallies: 35/)).toBeInTheDocument()
  expect(screen.queryByText(/Rallies: 84|internal-test-/)).not.toBeInTheDocument()
  expect(screen.getAllByRole('button').map(node => node.textContent)).toEqual(['Reload read-only view'])
  expect(screen.getByRole('link',{name:'Open full controls'})).toHaveAttribute('href','/admin/gen2/run/branch')
  await user.click(screen.getByRole('button',{name:'Reload read-only view'}))
  expect(screen.getByRole('status')).toHaveTextContent('Loading current position')
  expect(screen.queryByRole('heading',{name:'Current ranking'})).not.toBeInTheDocument()
  failReload(new Error('internal-test-error'))
  expect(await screen.findByRole('alert')).toHaveTextContent('Could not verify the current position')
  expect(screen.queryByText(/internal-test-/)).not.toBeInTheDocument()
  expect(inspect.mock.calls.map(([scope]) => scope)).toEqual([{run:'run',branch:'branch'},{run:'run',branch:'branch'}])
})
