import {act, fireEvent, render, renderHook, screen, within, waitFor} from '@testing-library/react'
import {MemoryRouter} from 'react-router-dom'
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest'
import {SavedRunArchiveRestoreImport} from './SavedRunArchiveRestoreImport'
import {useSavedRunArchiveRestore, type SavedRunArchiveRestoreProps} from './SavedRunArchiveRestoreState'
import {stubRestoreStorageLocks} from '../test/runRestoreStorageLocks'
import {
  RESTORE_PENDING_KEY, readRestorePending, readRetainedRestores, saveRestorePending
} from './SavedRunArchiveRestorePending'
import {RunRestoreOperationError, restoreBinding, type RunRestoreConfirmRequest, type RunRestoreReturnRequest} from '../api/runRestoreOperations'
import {
  restoreBindingFixture, restoreConfirmRequest, restoreFile, restoreNonce,
  restoreOperationId, restorePreparation, restorePrepareRequest, restoreProfilePreparation, restoreReceipt,
  restoreReturnPreview, restoreReturnRequest, restoreSourcePreview
} from '../test/runRestoreFixtures'

const mocks = vi.hoisted(() => ({
  language: 'en' as 'en' | 'cs', prepare: vi.fn(), review: vi.fn(), confirm: vi.fn(),
  returnPreview: vi.fn(), returnBackup: vi.fn(), newCommand: vi.fn()
}))
vi.mock('../api/runRestoreOperations', async importOriginal => ({
  ...await importOriginal<typeof import('../api/runRestoreOperations')>(),
  prepareRunRestore: mocks.prepare, reviewRunRestore: mocks.review, confirmRunRestore: mocks.confirm,
  previewRunRestoreReturn: mocks.returnPreview, returnRunRestoreBackup: mocks.returnBackup,
  newRunRestoreCommandId: mocks.newCommand
}))
vi.mock('../i18n/LanguageContext', () => ({useLanguage: () => ({language: mocks.language})}))

const labels = {
  en: {
    title: 'Restore existing Run', prepare: 'Prepare backup and restore review', refresh: 'Refresh restore review',
    operator: 'Restore operator name', reason: 'Restore reason',
    consent: 'I confirm replacing this Run from the reviewed archive.', confirm: 'Restore existing Run',
    open: 'Open restored Run', returnPreview: 'Preview return from backup',
    returnConsent: 'I confirm returning this Run to its reviewed backup.', returnConfirm: 'Return Run from backup',
    returned: 'Open returned Run', retry: 'Retry the original command',
    retryFile: 'Original archive for preparation retry', retryPrepare: 'Retry original preparation',
    retained: 'Retained recovery operations'
  },
  cs: {
    title: 'Obnova existujícího Runu', prepare: 'Připravit zálohu a náhled obnovy', refresh: 'Znovu ověřit náhled obnovy',
    operator: 'Jméno operátora obnovy', reason: 'Důvod obnovy',
    consent: 'Potvrzuji nahrazení tohoto Runu z ověřeného archivu.', confirm: 'Obnovit existující Run',
    open: 'Otevřít obnovený Run', returnPreview: 'Zkontrolovat návrat ze zálohy',
    returnConsent: 'Potvrzuji návrat tohoto Runu do ověřené zálohy.', returnConfirm: 'Vrátit Run ze zálohy',
    returned: 'Otevřít vrácený Run', retry: 'Opakovat původní příkaz',
    retryFile: 'Původní archiv pro opakování přípravy', retryPrepare: 'Opakovat původní přípravu',
    retained: 'Uchované operace obnovy'
  }
}
const l = () => labels[mocks.language]
const panel = () => screen.getByRole('region', {name: l().title})
const controls = () => within(panel())
function mount(options: Partial<SavedRunArchiveRestoreProps> = {}) {
  const props: SavedRunArchiveRestoreProps = {
    source: {file: restoreFile(), preview: restoreSourcePreview(), generation: 0},
    sourceEpoch: 0, initial: readRestorePending(), disabled: false, onActivity: vi.fn(() => true), ...options
  }
  return {...render(<MemoryRouter><SavedRunArchiveRestoreImport {...props}/></MemoryRouter>), props}
}
function fillConsent(returning = false) {
  const request = returning ? restoreReturnRequest() : restoreConfirmRequest()
  fireEvent.change(controls().getByLabelText(l().operator), {target: {value: request.operator_label}})
  fireEvent.change(controls().getByLabelText(l().reason), {target: {value: request.audit_reason}})
  fireEvent.click(controls().getByRole('checkbox', {name: returning ? l().returnConsent : l().consent}))
}
async function prepare() {
  fireEvent.click(controls().getByRole('button', {name: l().prepare}))
  await controls().findByRole('button', {name: l().confirm})
  await waitFor(() => expect(panel()).toHaveAttribute('data-restore-state', 'reviewed'))
}
async function refresh() {
  fireEvent.click(controls().getByRole('button', {name: l().refresh}))
  await controls().findByRole('button', {name: l().confirm})
}
function seedRestored() {
  const request = restoreConfirmRequest()
  return saveRestorePending(readRestorePending(), {
    stage: 'restored', binding: restoreBindingFixture(), replacement: {request, receipt: restoreReceipt(request)}
  })
}
function error(status: number, code: string, operationId: string | null = restoreOperationId) {
  return new RunRestoreOperationError(status, {
    code, message: 'A verified server rejection', operation_id: operationId, published: true, blockers: []
  })
}

beforeEach(() => {
  vi.restoreAllMocks()
  vi.resetAllMocks()
  localStorage.clear()
  stubRestoreStorageLocks()
  mocks.language = 'en'
  mocks.prepare.mockResolvedValue(restorePreparation())
  mocks.review.mockResolvedValue(restorePreparation())
  mocks.confirm.mockImplementation(async (binding, request) => restoreReceipt(request, binding))
  mocks.returnPreview.mockResolvedValue(restoreReturnPreview())
  mocks.returnBackup.mockImplementation(async (binding, request) => restoreReceipt(request, binding))
  mocks.newCommand.mockReturnValueOnce(restoreConfirmRequest().command_id).mockReturnValue(restoreReturnRequest().command_id)
  vi.stubGlobal('crypto', {randomUUID: vi.fn(() => restoreNonce)})
})
afterEach(() => vi.unstubAllGlobals())

describe('existing Run recovery decisions', () => {
  it.each(['en', 'cs'] as const)('prepares, restores and explicitly returns in %s with durable requests', async language => {
    mocks.language = language
    mocks.prepare.mockImplementation(async (_file, request) => {
      expect(readRestorePending().record).toMatchObject({stage: 'prepare', request})
      return restorePreparation()
    })
    mocks.confirm.mockImplementation(async (binding, request) => {
      expect(readRestorePending().record).toMatchObject({stage: 'confirm', binding, request})
      return restoreReceipt(request, binding)
    })
    mocks.returnBackup.mockImplementation(async (binding, request) => {
      expect(readRestorePending().record).toMatchObject({stage: 'return', binding, request})
      return restoreReceipt(request, binding)
    })
    mount()
    expect(mocks.prepare).not.toHaveBeenCalled()
    await prepare()
    expect(panel()).toHaveAttribute('data-restore-state', 'reviewed')
    expect(panel().querySelector('[data-restore-profile]')).toHaveAttribute(
      'data-restore-profile', 'metadata_existing_run_restore.v1')
    expect(controls().getByRole('button', {name: l().confirm})).toBeDisabled()
    fillConsent()
    fireEvent.click(controls().getByRole('button', {name: l().confirm}))
    expect(await controls().findByRole('link', {name: l().open})).toHaveAttribute('href', '/admin/runs/run')
    expect(mocks.confirm.mock.calls[0][1]).toEqual(restoreConfirmRequest())
    await waitFor(() => expect(controls().getByRole('button', {name: l().returnPreview})).toBeEnabled())
    fireEvent.click(controls().getByRole('button', {name: l().returnPreview}))
    await controls().findByRole('button', {name: l().returnConfirm})
    await waitFor(() => expect(panel()).toHaveAttribute('data-restore-state', 'return-reviewed'))
    expect(controls().getByRole('checkbox', {name: l().returnConsent})).not.toBeChecked()
    fillConsent(true)
    fireEvent.click(controls().getByRole('button', {name: l().returnConfirm}))
    expect(await controls().findByRole('link', {name: l().returned})).toHaveAttribute('href', '/admin/runs/run')
    expect(mocks.returnBackup.mock.calls[0][1]).toEqual(restoreReturnRequest())
    expect(readRestorePending().record?.stage).toBe('returned')
  })

  it.each(['en', 'cs'] as const)('retains the verified same-match scope and its original consent pins in %s', async language => {
    mocks.language = language
    const preparation = restoreProfilePreparation('standalone_same_match_existing_run_restore.v1')
    mocks.prepare.mockResolvedValue(preparation)
    const first = mount()
    expect(panel().querySelector('[data-restore-profile]')).toBeNull()
    await prepare()
    const scope = panel().querySelector('[data-restore-profile]')
    expect(scope).toHaveAttribute('data-restore-profile', preparation.preview.profile)
    expect(scope).toHaveTextContent(language === 'en' ?
      'same original manual standalone match' : 'téhož původního ručního standalone zápasu')
    expect(controls().getByRole('checkbox', {name: l().consent})).not.toBeChecked()
    fillConsent()
    fireEvent.click(controls().getByRole('button', {name: l().confirm}))
    await controls().findByRole('link', {name: l().open})
    await waitFor(() => expect(panel()).toHaveAttribute('data-restore-state', 'restored'))
    expect(mocks.confirm.mock.calls[0][1]).toEqual({...restoreConfirmRequest(),
      expected_preview_fingerprint: preparation.preview.preview_fingerprint})
    expect(readRestorePending().record).toMatchObject({stage: 'restored', binding: restoreBinding(preparation)})
    first.unmount()
    mount({source: null})
    expect(panel().querySelector('[data-restore-profile]')).toHaveAttribute(
      'data-restore-profile', preparation.preview.profile)
    expect(controls().getByRole('link', {name: l().open})).toBeInTheDocument()
    expect(mocks.confirm).toHaveBeenCalledTimes(1)
  })

  it('reloads a prepared operation without retaining consent or audit text and refreshes the same pins', async () => {
    const first = mount()
    await prepare()
    fillConsent()
    expect(controls().getByRole('checkbox')).toBeChecked()
    first.unmount()
    mount({source: null})
    expect(mocks.review).not.toHaveBeenCalled()
    expect(controls().queryByRole('checkbox')).not.toBeInTheDocument()
    await refresh()
    expect(mocks.review.mock.calls[0][0]).toEqual(restoreBindingFixture())
    expect(controls().getByRole('checkbox')).not.toBeChecked()
    expect(controls().getByLabelText(l().operator)).toHaveValue('')
    expect(controls().getByLabelText(l().reason)).toHaveValue('')
    expect(mocks.confirm).not.toHaveBeenCalled()
  })

  it('revokes consent synchronously when audit text changes before a captured form submit', async () => {
    mount()
    await prepare()
    fillConsent()
    const form = controls().getByRole('button', {name: l().confirm}).closest('form')!
    act(() => {
      fireEvent.change(controls().getByLabelText(l().reason), {target: {value: 'Changed audit'}})
      fireEvent.submit(form)
    })
    expect(mocks.confirm).not.toHaveBeenCalled()
    expect(controls().getByRole('checkbox')).not.toBeChecked()
    expect(readRestorePending().record?.stage).toBe('review')
  })

  it('uses the original replacement pin when current target makes return unavailable', async () => {
    await seedRestored()
    const answer = restoreReturnPreview()
    mocks.returnPreview.mockResolvedValue({...answer, preview: {...answer.preview, can_return: false,
      current_target_fingerprint: '99'.repeat(32),
      blockers: [{code: 'stale_restore_target', table: 'runs', detail: 'The target changed.'}]}})
    mount({source: null})
    fireEvent.click(controls().getByRole('button', {name: l().returnPreview}))
    await controls().findByText('stale_restore_target')
    expect(controls().queryByRole('checkbox')).not.toBeInTheDocument()
    expect(mocks.returnPreview.mock.calls[0][1].expected_current_fingerprint).toBe(restoreReceipt().result.after_fingerprint)
    expect(readRestorePending().record?.stage).toBe('restored')
    expect(mocks.returnBackup).not.toHaveBeenCalled()
  })
})

async function beginUncertainCommand(mode: 'confirm' | 'return') {
  if (mode === 'return') await seedRestored()
  if (mode === 'return') mocks.newCommand.mockReset().mockReturnValue(restoreReturnRequest().command_id)
  const rendered = mount(mode === 'return' ? {source: null} : {})
  if (mode === 'confirm') await prepare()
  else {
    fireEvent.click(controls().getByRole('button', {name: l().returnPreview}))
    await controls().findByRole('button', {name: l().returnConfirm})
    await waitFor(() => expect(panel()).toHaveAttribute('data-restore-state', 'return-reviewed'))
  }
  fillConsent(mode === 'return')
  const transport = mode === 'confirm' ? mocks.confirm : mocks.returnBackup
  transport.mockRejectedValueOnce(new TypeError('Response lost after request'))
  fireEvent.click(controls().getByRole('button', {name: mode === 'confirm' ? l().confirm : l().returnConfirm}))
  await controls().findByRole('button', {name: l().retry})
  await waitFor(() => expect(panel()).toHaveAttribute('data-restore-state', mode + '-uncertain'))
  return {rendered, transport}
}

describe('uncertain recovery and storage failures', () => {
  it.each(['confirm', 'return'] as const)('retries the exact %s after reload without a File or renewed consent', async mode => {
    const {rendered, transport} = await beginUncertainCommand(mode)
    const request = transport.mock.calls[0][1] as RunRestoreConfirmRequest | RunRestoreReturnRequest
    const saved = localStorage.getItem(RESTORE_PENDING_KEY)
    rendered.unmount()
    const reopened = mount({source: null})
    expect(localStorage.getItem(RESTORE_PENDING_KEY)).toBe(saved)
    expect(controls().queryByRole('checkbox')).not.toBeInTheDocument()
    expect(panel().querySelector('input[type="file"]')).not.toBeInTheDocument()
    fireEvent.click(controls().getByRole('button', {name: l().retry}))
    await controls().findByRole('link', {name: mode === 'confirm' ? l().open : l().returned})
    expect(transport).toHaveBeenCalledTimes(2)
    expect(transport.mock.calls[1][1]).toEqual(request)
    expect(mocks.review).not.toHaveBeenCalled()
    expect(controls().queryByRole('button', {name: l().retry})).not.toBeInTheDocument()
    expect(reopened.props.onActivity).toHaveBeenCalledWith('complete')
  })

  it('sends no preparation when its initial durable intent cannot be stored', async () => {
    mount()
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {throw new Error('Storage quota')})
    fireEvent.click(controls().getByRole('button', {name: l().prepare}))
    await waitFor(() => expect(panel()).toHaveAttribute('data-restore-state', 'storage-error'))
    expect(mocks.prepare).not.toHaveBeenCalled()
    expect(readRestorePending().record).toBeNull()
  })

  it('sends no replacement if storing the exact confirmed request fails', async () => {
    mount()
    await prepare()
    fillConsent()
    const original = localStorage.getItem(RESTORE_PENDING_KEY)
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {throw new Error('Storage quota')})
    fireEvent.click(controls().getByRole('button', {name: l().confirm}))
    await waitFor(() => expect(panel()).toHaveAttribute('data-restore-state', 'storage-error'))
    expect(mocks.confirm).not.toHaveBeenCalled()
    expect(localStorage.getItem(RESTORE_PENDING_KEY)).toBe(original)
  })

  it('keeps the original pending command if persisting a verified receipt fails', async () => {
    const first = mount()
    await prepare()
    fillConsent()
    const originalSet = Storage.prototype.setItem
    const write = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(function(this: Storage, key: string, value: string) {
      if (key === RESTORE_PENDING_KEY && JSON.parse(value).stage === 'restored') throw new Error('Receipt quota')
      originalSet.call(this, key, value)
    })
    fireEvent.click(controls().getByRole('button', {name: l().confirm}))
    await waitFor(() => expect(panel()).toHaveAttribute('data-restore-state', 'storage-error'))
    expect(readRestorePending().record?.stage).toBe('confirm')
    expect(controls().queryByRole('link', {name: l().open})).not.toBeInTheDocument()
    const request = mocks.confirm.mock.calls[0][1]
    write.mockRestore()
    first.unmount()
    mount({source: null})
    fireEvent.click(controls().getByRole('button', {name: l().retry}))
    await controls().findByRole('link', {name: l().open})
    expect(mocks.confirm.mock.calls[1][1]).toEqual(request)
  })

  it.each([
    ['stale_restore_preview', 409, restoreOperationId, 'review'],
    ['stale_restore_preview', 503, restoreOperationId, 'confirm'],
    ['stale_restore_preview', 409, '99'.repeat(32), 'confirm'],
    ['unsupported_restore_profile', 409, restoreOperationId, 'review'],
    ['unsupported_restore_profile', 503, restoreOperationId, 'confirm'],
    ['unsupported_restore_profile', 409, '99'.repeat(32), 'confirm']
  ] as const)('handles %s with status %s and exact operation %s conservatively', async (code, status, operationId, stage) => {
    mount()
    await prepare()
    fillConsent()
    mocks.confirm.mockRejectedValueOnce(error(status, code, operationId))
    fireEvent.click(controls().getByRole('button', {name: l().confirm}))
    await waitFor(() => expect(readRestorePending().record?.stage).toBe(stage))
    await controls().findByText('A verified server rejection')
    expect(controls().queryByRole('checkbox')).not.toBeInTheDocument()
    expect(mocks.confirm).toHaveBeenCalledTimes(1)
  })
})

describe('preparation and retained operation recovery', () => {
  it('keeps the original nonce for selected-byte retry after reload', async () => {
    mocks.prepare.mockRejectedValueOnce(new TypeError('Preparation response lost'))
    const first = mount()
    fireEvent.click(controls().getByRole('button', {name: l().prepare}))
    await controls().findByText('Preparation response lost')
    const original = mocks.prepare.mock.calls[0][1]
    first.unmount()
    mount({source: null})
    expect(controls().getByRole('button', {name: l().retryPrepare})).toBeDisabled()
    const selected = restoreFile('renamed-original.sqbranch')
    fireEvent.change(controls().getByLabelText(l().retryFile), {target: {files: [selected]}})
    fireEvent.click(controls().getByRole('button', {name: l().retryPrepare}))
    await controls().findByRole('button', {name: l().confirm})
    expect(mocks.prepare.mock.calls[1][0]).toBe(selected)
    expect(mocks.prepare.mock.calls[1][1]).toEqual(original)
    expect(crypto.randomUUID).toHaveBeenCalledTimes(1)
  })

  it('retains a known incomplete preparation and requires an explicit new request', async () => {
    mocks.prepare.mockRejectedValueOnce(error(409, 'operation_incomplete'))
    mount()
    fireEvent.click(controls().getByRole('button', {name: l().prepare}))
    await controls().findByText('operation_incomplete')
    await waitFor(() => expect(panel()).toHaveAttribute('data-restore-state', 'blocked'))
    expect(readRestorePending().record?.stage).toBe('rejected')
    expect(mocks.prepare).toHaveBeenCalledTimes(1)
    vi.mocked(crypto.randomUUID).mockReturnValueOnce('00000000-0000-4000-8000-000000000002')
    mocks.prepare.mockImplementationOnce(() => new Promise(() => {}))
    fireEvent.click(controls().getByRole('button', {name: l().prepare}))
    await waitFor(() => expect(mocks.prepare).toHaveBeenCalledTimes(2))
    expect(mocks.prepare.mock.calls[1][1].prepare_request_id).toBe('00000000-0000-4000-8000-000000000002')
    expect(readRetainedRestores().choices[0].record).toMatchObject({
      stage: 'rejected', request: restorePrepareRequest(), published: true, code: 'operation_incomplete'
    })
  })

  it('selects retained controls without a POST and respects the synchronous parent lock', async () => {
    await seedRestored()
    await saveRestorePending(readRestorePending(), {stage: 'rejected',
      request: {...restorePrepareRequest(), prepare_request_id: 'other-request'},
      operation_id: null, published: false, code: 'source_scope_unsupported'})
    const activity = vi.fn(() => false)
    mount({source: null, onActivity: activity})
    const previous = localStorage.getItem(RESTORE_PENDING_KEY)
    const choice = readRetainedRestores().choices[0]
    fireEvent.change(controls().getByRole('combobox', {name: l().retained}), {target: {value: choice.key}})
    expect(localStorage.getItem(RESTORE_PENDING_KEY)).toBe(previous)
    activity.mockReturnValue(true)
    fireEvent.change(controls().getByRole('combobox', {name: l().retained}), {target: {value: choice.key}})
    await waitFor(() => expect(readRestorePending().record?.stage).toBe('restored'))
    expect(controls().getByRole('button', {name: l().returnPreview})).toBeEnabled()
    expect(controls().queryByRole('checkbox')).not.toBeInTheDocument()
    expect(mocks.returnPreview).not.toHaveBeenCalled()
    expect(mocks.returnBackup).not.toHaveBeenCalled()
  })
})

describe('two independent recovery views sharing one browser store', () => {
  it('sends only the winning command and never holds the storage lock across its HTTP request', async () => {
    const initial = await saveRestorePending(readRestorePending(), {stage: 'review', binding: restoreBindingFixture()})
    const props: SavedRunArchiveRestoreProps = {
      source: null, sourceEpoch: 0, initial, disabled: false, onActivity: () => true
    }
    const first = renderHook(() => useSavedRunArchiveRestore(props))
    const second = renderHook(() => useSavedRunArchiveRestore(props))
    await act(async () => {await Promise.all([first.result.current.refresh(), second.result.current.refresh()])})
    for (const view of [first, second]) {
      act(() => {
        view.result.current.changeAudit('operator', restoreConfirmRequest().operator_label)
        view.result.current.changeAudit('reason', restoreConfirmRequest().audit_reason)
        view.result.current.changeConsent(true)
      })
    }
    let complete!: () => void
    mocks.confirm.mockImplementation((binding, request) => new Promise(resolve => {
      complete = () => resolve(restoreReceipt(request, binding))
    }))
    act(() => {
      void first.result.current.confirm()
      void second.result.current.confirm()
    })
    await waitFor(() => expect(mocks.confirm).toHaveBeenCalledTimes(1))
    // The losing storage callback has already run even though the winner's HTTP response is held.
    await waitFor(() => expect(second.result.current.pending.error).toContain('another page'))
    const winnerRequest = mocks.confirm.mock.calls[0][1]
    expect(readRestorePending().record).toMatchObject({stage: 'confirm', request: winnerRequest})
    await act(async () => {complete()})
    await waitFor(() => expect(readRestorePending().record?.stage).toBe('restored'))
    expect(readRestorePending().record).toMatchObject({replacement: {request: winnerRequest}})
    expect(mocks.confirm).toHaveBeenCalledTimes(1)
    first.unmount()
    second.unmount()
    mount({source: null})
    expect(controls().getByRole('link', {name: l().open})).toBeInTheDocument()
    expect(controls().queryByRole('button', {name: l().retry})).not.toBeInTheDocument()
  })
})
