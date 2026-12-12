/** Recovery lifecycle: durable intent precedes every POST that can publish or mutate. */
import {useEffect, useRef, useSyncExternalStore} from 'react'
import type {SavedBranchImportPreview} from '../api/runBranchArchiveImportPreview'
import {
  prepareRunRestore, reviewRunRestore, confirmRunRestore, previewRunRestoreReturn,
  returnRunRestoreBackup, restoreBinding, newRunRestoreCommandId, RunRestoreOperationError,
  type RunRestorePreparation, type RunRestoreReturnPreview, type RunRestoreReceipt,
  type RunRestoreBinding, type RunRestoreConfirmRequest, type RunRestoreReturnPreviewRequest,
  type RunRestoreReturnRequest
} from '../api/runRestoreOperations'
import {formatApiError} from '../utils/apiErrors'
import {
  readRestorePending, saveRestorePending, restoreSnapshotLocksSource,
  readRetainedRestores, selectRetainedRestore, type RetainedRestores,
  type RestorePendingSnapshot, type RestoreStoredData, type RestoreStoredRecord,
  type RestoreReplacement
} from './SavedRunArchiveRestorePending'

export type RestoreActivity = 'idle' | 'read' | 'write' | 'uncertain' | 'complete'
export type RestoreSource = Readonly<{file: File; preview: SavedBranchImportPreview; generation: number}>
export type SavedRunArchiveRestoreProps = Readonly<{
  source: RestoreSource | null
  sourceEpoch: number
  initial: RestorePendingSnapshot
  disabled: boolean
  onActivity: (activity: RestoreActivity, sourceEpoch?: number) => boolean
}>
type Busy = 'preparing' | 'reading' | 'confirming' | 'returning'
type Operation = {controller: AbortController; completed: boolean}
type RecoveryView = Readonly<{
  pending: RestorePendingSnapshot
  preparation: RunRestorePreparation | null
  returnPreview: RunRestoreReturnPreview | null
  operator: string
  reason: string
  consent: boolean
  busy: Busy | null
  error: string | null
  retryFile: File | null
  retained: RetainedRestores
}>
type ConfirmRecord = Extract<RestoreStoredRecord, {stage: 'confirm'}>
type ReturnRecord = Extract<RestoreStoredRecord, {stage: 'return'}>
/** Exact backend classifications; a similarly named 5xx never releases a pending request. */
const definitivePreparationRejections = new Map([
  ['invalid_request', 400], ['archive_request_too_large', 413], ['invalid_archive', 400],
  ['invalid_target_run_id', 400], ['source_scope_unsupported', 400], ['source_run_mismatch', 400],
  ['unsupported_restore_profile', 409], ['unsupported_metadata_restore', 409], ['operation_incomplete', 409]
])
const definitiveCommandRejections = new Map([
  ['stale_restore_preview', 409], ['stale_restore_target', 409], ['operation_review_mismatch', 409],
  ['confirmation_required', 400], ['invalid_restore_audit', 400], ['unsupported_restore_profile', 409],
  ['unsupported_metadata_restore', 409], ['restore_identity_conflict', 409],
  ['retired_restore_identity', 409], ['restore_already_returned', 409]
])

/** A name-only collision cannot authorize access to an unrelated Run's restore history. */
function sameRunConflict(conflict: SavedBranchImportPreview['conflicts'][number], runId: string): boolean {
  if (conflict.code !== 'run_identity_exists') return false
  if (conflict.area !== 'runs') return false
  return conflict.identity === runId
}
export function canPrepareRunRestore(source: RestoreSource | null): boolean {
  if (!source) return false
  if (source.preview.scope !== 'full_saved_run') return false
  if (source.preview.format !== 'run_full_archive.v1') return false
  return source.preview.conflicts.some(conflict => sameRunConflict(conflict, source.preview.run_id))
}
export function restoreActivityLocksSource(activity: RestoreActivity): boolean {
  return ['read', 'write', 'uncertain'].includes(activity)
}
function pins(binding: RunRestoreBinding) {
  return {
    preparation_fingerprint: binding.review.preparation_fingerprint,
    expected_preview_fingerprint: binding.preview_fingerprint
  }
}
function returnPins(binding: RunRestoreBinding, original: RestoreReplacement): RunRestoreReturnPreviewRequest {
  return {...pins(binding), replacement_command_id: original.receipt.result.command_id,
    expected_current_fingerprint: original.receipt.result.after_fingerprint}
}
function receiptData(record: ConfirmRecord | ReturnRecord, receipt: RunRestoreReceipt): RestoreStoredData {
  if (record.stage === 'confirm') {
    return {stage: 'restored', binding: record.binding, replacement: {request: record.request, receipt}}
  }
  return {...record, stage: 'returned', receipt}
}
function rejectedCommand(record: RestoreStoredRecord | null): Extract<RestoreStoredData, {stage: 'review' | 'restored'}> | null {
  if (record?.stage === 'confirm') return {stage: 'review', binding: record.binding}
  if (record?.stage === 'return') return {stage: 'restored', binding: record.binding, replacement: record.replacement}
  return null
}
function initialView(pending: RestorePendingSnapshot): RecoveryView {
  return {pending, preparation: null, returnPreview: null, operator: '', reason: '',
    consent: false, busy: null, error: null, retryFile: null, retained: readRetainedRestores()}
}

/** Synchronous refs are shared by all handlers, including handlers captured before a rerender. */
class RestoreController {
  private view: RecoveryView
  private listeners = new Set<() => void>()
  private operation: Operation | null = null
  private active = true
  private decisionEpoch: number

  constructor(private readonly props: () => SavedRunArchiveRestoreProps) {
    this.view = initialView(props().initial)
    this.decisionEpoch = props().sourceEpoch
  }
  read = () => this.view
  subscribe = (listener: () => void) => {
    this.listeners.add(listener)
    return () => {this.listeners.delete(listener)}
  }
  activate = () => {this.active = true}
  dispose = () => {
    this.active = false
    this.operation?.controller.abort()
    this.operation = null
  }
  private update(patch: Partial<RecoveryView>): void {
    this.view = {...this.view, ...patch}
    this.listeners.forEach(listener => listener())
  }
  private current(operation: Operation): boolean {
    return this.active && this.operation === operation
  }
  private requireCurrent(operation: Operation): void {
    if (!this.current(operation)) throw new DOMException('Recovery view closed.', 'AbortError')
  }
  private editable(): boolean {
    if (!this.active) return false
    if (this.props().disabled || this.operation) return false
    return !restoreSnapshotLocksSource(this.view.pending)
  }
  private begin(kind: Busy, epoch?: number): Operation | null {
    if (!this.active || this.operation) return null
    if (this.props().disabled) return null
    if (this.view.pending.error) return null
    const activity = kind === 'reading' ? 'read' : 'write'
    if (!this.props().onActivity(activity, epoch)) return null
    const operation = {controller: new AbortController(), completed: false}
    this.operation = operation
    this.update({busy: kind, error: null, consent: false})
    return operation
  }
  private async persist(data: RestoreStoredData): Promise<void> {
    try {
      this.update({pending: await saveRestorePending(this.view.pending, data), retained: readRetainedRestores()})
    } catch (cause) {
      const current = readRestorePending()
      this.update({pending: {...current, error: formatApiError(cause)}, consent: false})
      throw cause
    }
  }
  private release(operation: Operation): void {
    if (!this.current(operation)) return
    this.operation = null
    this.update({busy: null})
    if (operation.completed) return
    const activity = restoreSnapshotLocksSource(this.view.pending) ? 'uncertain' : 'idle'
    this.props().onActivity(activity)
  }
  private async rejectPreparation(cause: RunRestoreOperationError): Promise<void> {
    const record = this.view.pending.record
    if (record?.stage !== 'prepare') return
    if (definitivePreparationRejections.get(cause.code) !== cause.status) return
    await this.persist({...record, stage: 'rejected', code: cause.code,
      operation_id: cause.operation_id, published: cause.published})
  }
  private async rejectCommand(cause: RunRestoreOperationError): Promise<void> {
    const record = this.view.pending.record
    const safe = rejectedCommand(record)
    if (!safe) return
    if (cause.operation_id !== safe.binding.operation_id) return
    if (definitiveCommandRejections.get(cause.code) !== cause.status) return
    await this.persist(safe)
    this.update({preparation: null, returnPreview: null})
  }
  private async fail(cause: unknown): Promise<void> {
    if (cause instanceof RunRestoreOperationError) await this.rejectPreparation(cause)
    if (cause instanceof RunRestoreOperationError) await this.rejectCommand(cause)
    this.update({error: formatApiError(cause), consent: false})
  }
  private async execute<T>(
    operation: Operation, work: () => Promise<T>, accept: (result: T) => void | Promise<void>
  ): Promise<void> {
    try {
      const result = await work()
      if (this.current(operation)) await accept(result)
    } catch (cause) {
      if (this.current(operation)) {
        try {await this.fail(cause)} catch (storageCause) {this.update({error: formatApiError(storageCause)})}
      }
    } finally {
      this.release(operation)
    }
  }
  private async acceptPreparation(answer: RunRestorePreparation, operation: Operation): Promise<void> {
    await this.persist({stage: 'review', binding: restoreBinding(answer)})
    if (!this.current(operation)) return
    this.decisionEpoch = this.props().sourceEpoch
    this.update({preparation: answer, returnPreview: null, consent: false, retryFile: null})
  }
  private async acceptReceipt(record: ConfirmRecord | ReturnRecord, receipt: RunRestoreReceipt, operation: Operation): Promise<void> {
    await this.persist(receiptData(record, receipt))
    if (!this.current(operation)) return
    this.update({preparation: null, returnPreview: null, consent: false})
    operation.completed = true
    this.props().onActivity('complete')
  }

  selectOperation = async (key: string): Promise<void> => {
    if (!this.editable()) return
    const operation = this.begin('reading')
    if (!operation) return
    await this.execute(operation,
      () => selectRetainedRestore(this.view.pending, key),
      pending => {
        this.decisionEpoch = this.props().sourceEpoch
        this.update({...initialView(pending), retained: readRetainedRestores()})
      })
  }
  sourceChanged = (epoch: number): void => {
    if (epoch === this.decisionEpoch) return
    this.decisionEpoch = epoch
    this.update({consent: false, preparation: null, returnPreview: null})
  }
  changeAudit = (field: 'operator' | 'reason', value: string): void => {
    if (!this.editable()) return
    this.update({[field]: value, consent: false})
  }
  changeConsent = (consent: boolean): void => {
    if (!this.editable()) return
    if (this.decisionEpoch !== this.props().sourceEpoch) return
    if (!this.reviewAllowsCommand()) return
    this.update({consent})
  }
  chooseRetryFile = (retryFile: File | null): void => {
    if (this.operation || this.props().disabled) return
    if (this.view.pending.record?.stage !== 'prepare') return
    this.update({retryFile, error: null})
  }
  private reviewAllowsCommand(): boolean {
    if (this.view.pending.record?.stage === 'review') return this.view.preparation?.preview.can_replace === true
    if (this.view.pending.record?.stage === 'restored') return this.view.returnPreview?.preview.can_return === true
    return false
  }
  private decisionAllowsCommand(): boolean {
    if (!this.editable() || !this.view.consent) return false
    if (this.decisionEpoch !== this.props().sourceEpoch) return false
    if (!this.view.operator.trim() || !this.view.reason.trim()) return false
    return this.reviewAllowsCommand()
  }

  prepare = async (): Promise<void> => {
    const source = this.props().source
    if (!canPrepareRunRestore(source) || !this.editable()) return
    const operation = this.begin('preparing', source!.generation)
    if (!operation) return
    this.update({preparation: null, returnPreview: null})
    await this.execute(operation, async () => {
      const request = {
        prepare_request_id: crypto.randomUUID(), target_run_id: source!.preview.run_id,
        source_archive_digest: source!.preview.archive_digest,
        source_archive_size_bytes: source!.preview.archive_size_bytes
      }
      await this.persist({stage: 'prepare', request})
      this.update({retryFile: source!.file})
      this.requireCurrent(operation)
      return prepareRunRestore(source!.file, request, operation.controller.signal)
    }, answer => this.acceptPreparation(answer, operation))
  }
  retryPreparation = async (): Promise<void> => {
    const record = this.view.pending.record
    const file = this.view.retryFile
    if (record?.stage !== 'prepare' || !file) return
    const operation = this.begin('preparing')
    if (!operation) return
    await this.execute(operation,
      async () => {
        await this.persist(record)
        this.requireCurrent(operation)
        return prepareRunRestore(file, record.request, operation.controller.signal)
      },
      answer => this.acceptPreparation(answer, operation))
  }
  refresh = async (): Promise<void> => {
    const record = this.view.pending.record
    if (record?.stage !== 'review') return
    const operation = this.begin('reading')
    if (!operation) return
    this.update({preparation: null})
    await this.execute(operation, () => reviewRunRestore(record.binding, operation.controller.signal),
      answer => this.acceptPreparation(answer, operation))
  }
  previewReturn = async (): Promise<void> => {
    const record = this.view.pending.record
    if (record?.stage !== 'restored') return
    const operation = this.begin('reading')
    if (!operation) return
    this.update({returnPreview: null})
    await this.execute(operation,
      () => previewRunRestoreReturn(record.binding, returnPins(record.binding, record.replacement), operation.controller.signal),
      answer => {
        this.decisionEpoch = this.props().sourceEpoch
        this.update({returnPreview: answer, consent: false})
      })
  }
  private confirmRequest(binding: RunRestoreBinding): RunRestoreConfirmRequest {
    return {...pins(binding), reviewed_at: binding.review.reviewed_at,
      command_id: newRunRestoreCommandId(binding.operation_id), explicit_confirmation: true,
      operator_label: this.view.operator, audit_reason: this.view.reason}
  }
  private returnRequest(binding: RunRestoreBinding, original: RestoreReplacement): RunRestoreReturnRequest {
    return {...returnPins(binding, original), command_id: newRunRestoreCommandId(binding.operation_id),
      explicit_confirmation: true, operator_label: this.view.operator, audit_reason: this.view.reason}
  }
  private async transmit(record: ConfirmRecord | ReturnRecord, operation: Operation): Promise<void> {
    const work = record.stage === 'confirm'
      ? () => confirmRunRestore(record.binding, record.request, operation.controller.signal)
      : () => returnRunRestoreBackup(record.binding, record.request, operation.controller.signal)
    await this.execute(operation, work, receipt => this.acceptReceipt(record, receipt, operation))
  }
  confirm = async (): Promise<void> => {
    const record = this.view.pending.record
    if (record?.stage !== 'review' || !this.decisionAllowsCommand()) return
    const operation = this.begin('confirming', this.decisionEpoch)
    if (!operation) return
    try {
      await this.persist({stage: 'confirm', binding: record.binding, request: this.confirmRequest(record.binding)})
      this.requireCurrent(operation)
      await this.transmit(this.view.pending.record as ConfirmRecord, operation)
    } catch (cause) {
      this.update({error: formatApiError(cause)})
      this.release(operation)
    }
  }
  returnToBackup = async (): Promise<void> => {
    const record = this.view.pending.record
    if (record?.stage !== 'restored' || !this.decisionAllowsCommand()) return
    const operation = this.begin('returning', this.decisionEpoch)
    if (!operation) return
    try {
      await this.persist({...record, stage: 'return', request: this.returnRequest(record.binding, record.replacement)})
      this.requireCurrent(operation)
      await this.transmit(this.view.pending.record as ReturnRecord, operation)
    } catch (cause) {
      this.update({error: formatApiError(cause)})
      this.release(operation)
    }
  }
  retryCommand = async (): Promise<void> => {
    const record = this.view.pending.record
    if (record?.stage !== 'confirm' && record?.stage !== 'return') return
    const operation = this.begin(record.stage === 'confirm' ? 'confirming' : 'returning')
    if (!operation) return
    try {
      await this.persist(record)
      this.requireCurrent(operation)
      await this.transmit(record, operation)
    } catch (cause) {
      this.update({error: formatApiError(cause)})
      this.release(operation)
    }
  }
}

export function useSavedRunArchiveRestore(props: SavedRunArchiveRestoreProps) {
  const latest = useRef(props)
  latest.current = props
  const controller = useRef<RestoreController>()
  controller.current ??= new RestoreController(() => latest.current)
  const state = controller.current
  const view = useSyncExternalStore(state.subscribe, state.read, state.read)
  useEffect(() => {
    state.activate()
    return state.dispose
  }, [state])
  useEffect(() => {state.sourceChanged(props.sourceEpoch)}, [state, props.sourceEpoch])
  return {...view, prepare: state.prepare, retryPreparation: state.retryPreparation,
    refresh: state.refresh, confirm: state.confirm, previewReturn: state.previewReturn,
    returnToBackup: state.returnToBackup, retryCommand: state.retryCommand,
    changeAudit: state.changeAudit, changeConsent: state.changeConsent, chooseRetryFile: state.chooseRetryFile,
    selectOperation: state.selectOperation}
}
export type SavedRunArchiveRestoreState = ReturnType<typeof useSavedRunArchiveRestore>
