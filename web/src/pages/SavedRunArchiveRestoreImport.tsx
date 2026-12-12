/** Existing-Run recovery stays mounted independently of the source file picker. */
import {Link} from 'react-router-dom'
import {useLanguage} from '../i18n/LanguageContext'
import type {RunRestoreBlocker} from '../api/runRestoreOperations'
import {restoreSnapshotLocksSource, type RestoreStoredRecord} from './SavedRunArchiveRestorePending'
import {
  canPrepareRunRestore, useSavedRunArchiveRestore,
  type SavedRunArchiveRestoreProps, type SavedRunArchiveRestoreState
} from './SavedRunArchiveRestoreState'
import {SavedRunArchiveComparison} from './SavedRunArchiveComparison'
import {restoreTexts, type RestoreText} from './SavedRunArchiveRestoreText'

type ViewProps = {state: SavedRunArchiveRestoreState; l: RestoreText; disabled: boolean}

function reviewedState(state: SavedRunArchiveRestoreState): string {
  if (!state.preparation) return 'review-required'
  return state.preparation.preview.can_replace ? 'reviewed' : 'blocked'
}
function restoredState(state: SavedRunArchiveRestoreState): string {
  if (!state.returnPreview) return 'restored'
  return state.returnPreview.preview.can_return ? 'return-reviewed' : 'blocked'
}
function viewState(state: SavedRunArchiveRestoreState): string {
  if (state.pending.error) return 'storage-error'
  if (state.busy) return state.busy
  const record = state.pending.record
  if (!record) return 'idle'
  if (record.stage === 'review') return reviewedState(state)
  if (record.stage === 'restored') return restoredState(state)
  const stages = {prepare: 'prepare-uncertain', rejected: 'blocked', confirm: 'confirm-uncertain',
    return: 'return-uncertain', returned: 'returned'}
  return stages[record.stage]
}
function recordIdentity(record: RestoreStoredRecord | null): string {
  if (!record) return ''
  if ('binding' in record) return record.binding.operation_id
  return record.request.prepare_request_id
}
function recordRun(record: RestoreStoredRecord): string {
  if ('binding' in record) return record.binding.review.run_id
  return record.request.target_run_id
}
function StoredOperations({state, l, disabled}: ViewProps): JSX.Element | null {
  const active = recordIdentity(state.pending.record)
  const choices = state.retained.choices.filter(item => recordIdentity(item.record) !== active)
  if (choices.length === 0 && !state.retained.error) return null
  return <section aria-label={l.savedOperations}>
    {state.retained.error && <p role="alert">{l.storage} {state.retained.error}</p>}
    <label>{l.savedOperations}{' '}<select value="" disabled={disabled || restoreSnapshotLocksSource(state.pending)}
      onChange={event => state.selectOperation(event.target.value)}>
      <option value="">{l.selectOperation}</option>
      {choices.map(item => <option key={item.key} value={item.key}>
        {recordRun(item.record)} · {recordIdentity(item.record)} · {item.record.stage}
      </option>)}
    </select></label>
  </section>
}
function RecoveryScope({state, l}: ViewProps): JSX.Element {
  const record = state.pending.record
  if (!record) return <p>{l.scope}</p>
  if (!('binding' in record)) return <p>{l.scope}</p>
  const profile = record.binding.review.profile
  return <p data-restore-profile={profile}>{l.scopes[profile]}</p>
}
function OperationIdentity({state, l}: ViewProps): JSX.Element | null {
  const record = state.pending.record
  if (!record) return null
  if (!('binding' in record)) return <dl>
    <dt>{l.record}</dt><dd><code>{record.request.prepare_request_id}</code></dd>
    <dt>{l.run}</dt><dd><code>{record.request.target_run_id}</code></dd>
    <dt>{l.archive}</dt><dd><code>{record.request.source_archive_digest}</code></dd>
  </dl>
  const binding = record.binding
  return <details>
    <summary>{l.record} · {binding.review.run_id}</summary>
    <dl>
      <dt>{l.record}</dt><dd><code>{binding.operation_id}</code></dd>
      <dt>{l.run}</dt><dd><code>{binding.review.run_id}</code></dd>
      <dt>{l.archive}</dt><dd><code>{binding.review.archive_digest}</code></dd>
      <dt>{l.backupHash}</dt><dd><code>{binding.review.backup_sha256}</code></dd>
      <dt>{l.preparation}</dt><dd><code>{binding.review.preparation_fingerprint}</code></dd>
      <dt>{l.review}</dt><dd><code>{binding.preview_fingerprint}</code></dd>
      <dt>{l.target}</dt><dd><code>{binding.review.target_fingerprint}</code></dd>
      <dt>{l.time}</dt><dd>{binding.review.reviewed_at} UTC</dd>
    </dl>
  </details>
}
function RecoveryBlockers({items, l}: {items: readonly RunRestoreBlocker[]; l: RestoreText}): JSX.Element | null {
  if (items.length === 0) return null
  return <ul aria-label={l.blockers}>{items.map((item, index) =>
    <li key={index}><code>{item.code}</code> · {item.table} · {item.detail}</li>)}</ul>
}
function PendingPreparation({state, l, disabled}: ViewProps): JSX.Element | null {
  if (state.pending.record?.stage !== 'prepare') return null
  return <div>
    <p role="status">{l.prepareUncertain}</p>
    <label>{l.retryFile}{' '}<input type="file" accept=".sqbranch" disabled={disabled}
      onChange={event => {
        state.chooseRetryFile(event.currentTarget.files?.[0] ?? null)
        event.currentTarget.value = ''
      }}/></label>
    {state.retryFile && <p>{state.retryFile.name} · {state.retryFile.size.toLocaleString()} B</p>}
    <button type="button" disabled={disabled || !state.retryFile}
      onClick={() => void state.retryPreparation()}>{l.retryPrepare}</button>
  </div>
}
function PendingCommand({state, l, disabled}: ViewProps): JSX.Element | null {
  const record = state.pending.record
  if (record?.stage !== 'confirm' && record?.stage !== 'return') return null
  return <div>
    <p role="status">{l.uncertain}</p>
    <p><code>{record.request.command_id}</code></p>
    <dl>
      <dt>{l.operator}</dt><dd>{record.request.operator_label}</dd>
      <dt>{l.reason}</dt><dd>{record.request.audit_reason}</dd>
    </dl>
    <button type="button" disabled={disabled} onClick={() => void state.retryCommand()}>{l.retry}</button>
  </div>
}
function decisionIncomplete(state: SavedRunArchiveRestoreState): boolean {
  if (!state.consent) return true
  if (!state.operator.trim()) return true
  return !state.reason.trim()
}
function recoveryIntent(state: SavedRunArchiveRestoreState, l: RestoreText, returning: boolean) {
  if (returning) return {
    action: state.returnToBackup, legend: l.returnAudit, consent: l.returnConsent, submit: l.returnConfirm
  }
  return {action: state.confirm, legend: l.audit, consent: l.consent, submit: l.confirm}
}
function RecoveryForm({state, l, disabled, returning}: ViewProps & {returning: boolean}): JSX.Element {
  const intent = recoveryIntent(state, l, returning)
  return <form onSubmit={event => {event.preventDefault(); void intent.action()}}>
    <fieldset disabled={disabled}>
      <legend>{intent.legend}</legend>
      <label>{l.operator}{' '}<input required maxLength={160} value={state.operator}
        onChange={event => state.changeAudit('operator', event.target.value)}/></label>
      <label>{l.reason}{' '}<textarea required maxLength={1000} value={state.reason}
        onChange={event => state.changeAudit('reason', event.target.value)}/></label>
      <label><input type="checkbox" checked={state.consent}
        onChange={event => state.changeConsent(event.target.checked)}/>{' '}
        {intent.consent}</label>
    </fieldset>
    <button type="submit" disabled={disabled || decisionIncomplete(state)}>
      {intent.submit}</button>
  </form>
}
function PreparedReview(props: ViewProps): JSX.Element | null {
  const {state, l, disabled} = props
  if (state.pending.record?.stage !== 'review') return null
  const preview = state.preparation?.preview
  return <div>
    {!preview && <p role="status">{l.retained}</p>}
    <button type="button" disabled={disabled} onClick={() => void state.refresh()}>{l.refresh}</button>
    {preview && <div>
      <RecoveryBlockers items={preview.blockers} l={l}/>
      {preview.same_run_comparison ? <SavedRunArchiveComparison comparison={preview.same_run_comparison}/> :
        <p role="status">{l.comparisonUnavailable}</p>}
      {preview.can_replace && <>
        <p role="status">{l.allowed}</p>
        <RecoveryForm {...props} returning={false}/>
      </>}
    </div>}
  </div>
}
function ReturnReview(props: ViewProps): JSX.Element {
  const {state, l, disabled} = props
  const preview = state.returnPreview?.preview
  return <div>
    <button type="button" disabled={disabled} onClick={() => void state.previewReturn()}>{l.returnPreview}</button>
    {preview && <div>
      <RecoveryBlockers items={preview.blockers} l={l}/>
      {preview.can_return && <>
        <p role="status">{l.returnAllowed}</p>
        <RecoveryForm {...props} returning/>
      </>}
    </div>}
  </div>
}
function RecoveryResult(props: ViewProps): JSX.Element | null {
  const {state, l} = props
  const record = state.pending.record
  if (record?.stage === 'restored') return <div>
    <p role="status">{l.restored}{' '}<Link to={'/admin/runs/' + encodeURIComponent(record.binding.review.run_id)}>
      {l.openRestored}</Link></p>
    <ReturnReview {...props}/>
  </div>
  if (record?.stage === 'returned') return <p role="status">
    {l.returned}{' '}<Link to={'/admin/runs/' + encodeURIComponent(record.binding.review.run_id)}>
      {l.openReturned}</Link></p>
  return null
}
function PreparationControls({state, l, disabled, source}: ViewProps & Pick<SavedRunArchiveRestoreProps, 'source'>): JSX.Element | null {
  if (!canPrepareRunRestore(source)) return null
  if (restoreSnapshotLocksSource(state.pending)) return null
  return <button type="button" disabled={disabled} onClick={() => void state.prepare()}>{l.prepare}</button>
}

function visibleRecovery(state: SavedRunArchiveRestoreState, source: SavedRunArchiveRestoreProps['source']): boolean {
  if (canPrepareRunRestore(source)) return true
  if (state.pending.record !== null) return true
  if (state.pending.error !== null) return true
  if (state.retained.error !== null) return true
  return state.retained.choices.length > 0
}
function interactionDisabled(state: SavedRunArchiveRestoreState, disabled: boolean): boolean {
  if (disabled) return true
  if (state.busy !== null) return true
  return state.pending.error !== null
}

function RecoveryFeedback({state, l}: ViewProps): JSX.Element {
  return <>
    {state.busy && <p role="status">{l[state.busy]}</p>}
    {state.pending.error && <p role="alert" className="error">{l.storage} {state.pending.error}</p>}
    {state.error && <p role="alert" className="error">{state.error}</p>}
    {state.pending.record?.stage === 'rejected' && <p role="status">
      {l.rejected} <code>{state.pending.record.code}</code></p>}
  </>
}

export function SavedRunArchiveRestoreImport(props: SavedRunArchiveRestoreProps): JSX.Element | null {
  const {language} = useLanguage()
  const l = restoreTexts[language]
  const state = useSavedRunArchiveRestore(props)
  if (!visibleRecovery(state, props.source)) return null
  const disabled = interactionDisabled(state, props.disabled)
  const view = {state, l, disabled}
  return <section className="run-home-status-block" aria-label={l.title}
    data-restore-state={viewState(state)} data-operation-id={recordIdentity(state.pending.record)}>
    <h3>{l.title}</h3>
    <RecoveryScope {...view}/><p>{l.backup}</p><p>{l.draft}</p>
    <StoredOperations {...view}/>
    <OperationIdentity {...view}/>
    <RecoveryFeedback {...view}/>
    <PreparationControls {...view} source={props.source}/>
    <PendingPreparation {...view}/>
    <PendingCommand {...view}/>
    <PreparedReview {...view}/>
    <RecoveryResult {...view}/>
  </section>
}
