import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { TourCommand } from '../api/calendarTour'
import { ManualPlayerAttributeEditor } from './ManualPlayerAttributeEditor'

const api = vi.hoisted(() => ({
  inspectCalendarTourPlayer: vi.fn(),
  previewCalendarTour: vi.fn(),
  executeCalendarTour: vi.fn(),
  saveCalendarTour: vi.fn(),
}))
vi.mock('../api/client', () => ({ ...api, ApiError: class ApiError extends Error {} }))

const head = 'saved-head'
const checkpoint = '1'.repeat(64)
const tour = '2'.repeat(64)
const confirmation = '3'.repeat(64)
const scope = { runId: 'run', branchId: 'fork', savedHead: head, playerId: 'p1', cs: false }
const source = {
  run_id: 'run',
  branch_id: 'fork',
  saved_head_revision_id: head,
  checkpoint_fingerprint: checkpoint,
  record: { player_id: 'p1', attributes: [['Footwork', 101]] },
  manual_attribute_edit: { draft_version: 3, tour_fingerprint: tour, sporting_started: false },
}
const impact = {
  schema_version: 'native_player_attribute_set.v1',
  origin: 'Manual',
  effective_week: {
    season_index: 0, week: 2,
    calendar: {
      schema_version: 'run_calendar.v1', weeks_per_year: 61, season_start_year_week: 37,
      start_year: 2030, season_count: 3,
    },
  },
  player_id: 'p1',
  attribute: 'Footwork',
  value_before: 101,
  value_after: 0,
  ovr_before: 99,
  ovr_after: 97,
}

function mount() {
  render(<QueryClientProvider client={new QueryClient()}>
    <MemoryRouter><ManualPlayerAttributeEditor {...scope} /></MemoryRouter>
  </QueryClientProvider>)
  expect(api.inspectCalendarTourPlayer).not.toHaveBeenCalled()
  fireEvent.click(screen.getByRole('button', { name: 'Set an attribute from this week' }))
}

async function submitReview() {
  fireEvent.change(await screen.findByRole('combobox', { name: 'Attribute' }), { target: { value: 'Footwork' } })
  fireEvent.change(screen.getByRole('spinbutton', { name: 'New value' }), { target: { value: '0' } })
  fireEvent.change(screen.getByLabelText('Operator label'), { target: { value: 'Admin' } })
  fireEvent.change(screen.getByLabelText('Reason for the change'), { target: { value: 'Verified correction' } })
  fireEvent.click(screen.getByRole('button', { name: 'Review attribute change' }))
}

describe('Manual attribute editing', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    api.inspectCalendarTourPlayer.mockResolvedValue(source)
    api.previewCalendarTour.mockImplementation(async (_run, _branch, command: TourCommand) => ({
      schema_version: 'calendar_tour_command_preview.v1',
      run_id: scope.runId,
      branch_id: scope.branchId,
      command,
      impact,
      preview_fingerprint: confirmation,
    }))
  })

  it('stages the exact reviewed edit and publishes only after separate branch Save', async () => {
    api.executeCalendarTour.mockImplementation(async (_run, _branch, command: TourCommand) => ({
      command_id: command.command_id, action: command.action, manual_save_required: true, impact,
    }))
    mount()
    await submitReview()
    const confirm = await screen.findByRole('button', { name: 'Confirm manual change' })
    expect(within(screen.getByRole('region')).getByText('101 → 0')).toBeInTheDocument()
    expect(api.executeCalendarTour).not.toHaveBeenCalled()
    const command = api.previewCalendarTour.mock.calls[0][2]
    expect(command).toMatchObject({
      action: 'set-player-attribute', expected_saved_head: head,
      expected_checkpoint_fingerprint: checkpoint, expected_tour_fingerprint: tour,
      data: { player_id: 'p1', attribute: 'Footwork', value: 0 },
      operator_label: 'Admin', audit_reason: 'Verified correction',
    })
    fireEvent.click(confirm)
    const save = await screen.findByRole('button', { name: 'Manual Tour Save' })
    expect(api.executeCalendarTour).toHaveBeenCalledExactlyOnceWith('run', 'fork', command, confirmation)
    expect(api.saveCalendarTour).not.toHaveBeenCalled()
    const workingTour = '4'.repeat(64)
    api.inspectCalendarTourPlayer.mockResolvedValue({
      ...source,
      record: { ...source.record, attributes: [['Footwork', 0]] },
      manual_attribute_edit: { ...source.manual_attribute_edit, draft_version: 4, tour_fingerprint: workingTour },
    })
    api.saveCalendarTour.mockResolvedValue({
      schema_version: 'calendar_tour_save_receipt.v1', run_id: 'run', branch_id: 'fork',
      saved_revision: {
        revision_id: 'new-head', run_id: 'run', branch_id: 'fork',
        parent_revision_id: head, content_hash: '5'.repeat(64),
      },
    })
    fireEvent.click(save)
    expect(await screen.findByText('The change is Saved in a new revision.')).toBeInTheDocument()
    expect(api.saveCalendarTour).toHaveBeenCalledExactlyOnceWith('run', 'fork', 4, workingTour)
  })

  it('accepts a reordered receipt from an exact retry after a transport failure', async () => {
    api.executeCalendarTour.mockRejectedValueOnce(Error('Connection reset'))
      .mockImplementationOnce(async (_run, _branch, command: TourCommand) => ({
        command_id: command.command_id, action: command.action, manual_save_required: true,
        impact: {
          ...impact,
          effective_week: {
            week: 2, calendar: { ...impact.effective_week.calendar }, season_index: 0,
          },
        },
      }))
    mount()
    await submitReview()
    fireEvent.click(await screen.findByRole('button', { name: 'Confirm manual change' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Connection reset')
    fireEvent.click(screen.getByRole('button', { name: 'Confirm manual change' }))
    expect(await screen.findByRole('button', { name: 'Manual Tour Save' })).toBeVisible()
    expect(api.executeCalendarTour.mock.calls[0]).toEqual(api.executeCalendarTour.mock.calls[1])
  })

  it('blocks an edit after play has started', async () => {
    api.inspectCalendarTourPlayer.mockResolvedValue({
      ...source, manual_attribute_edit: { ...source.manual_attribute_edit, sporting_started: true },
    })
    mount()
    expect(await screen.findByText(/Play has started this week/)).toBeInTheDocument()
    expect(screen.queryByRole('combobox', { name: 'Attribute' })).not.toBeInTheDocument()
    expect(api.previewCalendarTour).not.toHaveBeenCalled()
  })

  it('discards a preview with a foreign player in its impact', async () => {
    api.previewCalendarTour.mockImplementationOnce(async (_run, _branch, command: TourCommand) => ({
      schema_version: 'calendar_tour_command_preview.v1',
      run_id: scope.runId,
      branch_id: scope.branchId,
      command,
      impact: { ...impact, player_id: 'foreign' },
      preview_fingerprint: confirmation,
    }))
    mount()
    await submitReview()
    expect(await screen.findByRole('alert')).toHaveTextContent('does not match')
    expect(screen.queryByRole('button', { name: 'Confirm manual change' })).not.toBeInTheDocument()
    expect(api.executeCalendarTour).not.toHaveBeenCalled()
  })
})
