/** Admin archive review, confirmed cold restore and separately reviewed copy. */
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { useLanguage } from '../i18n/LanguageContext'
import {
  ArchiveRestoreRejected, MAX_IMPORT_ARCHIVE_BYTES, confirmSavedBranchImport,
  previewSavedBranchImport, type ArchiveRestoreCommand, type SavedBranchImportPreview
} from '../api/runBranchArchiveImportPreview'
import { formatApiError } from '../utils/apiErrors'
import { SavedRunArchiveComparison } from './SavedRunArchiveComparison'
import { SavedRunArchiveCopyImport } from './SavedRunArchiveCopyImport'
import type { ArchiveCopyActivity } from './SavedRunArchiveCopyState'
import {SavedRunArchiveRestoreImport} from './SavedRunArchiveRestoreImport'
import {readRestorePending, restoreSnapshotLocksSource} from './SavedRunArchiveRestorePending'
import {restoreActivityLocksSource, type RestoreActivity} from './SavedRunArchiveRestoreState'

const texts = {
  cs: {
    title: 'Kontrola importu Saved Branch', intro: 'Nejdřív nezávisle ověř soubor a případné kolize s cílovou databází. Tento náhled nic neobnovuje, neukládá ani nepřepisuje.',
    runs: 'Zpět na Runy', file: 'Soubor archivu .sqbranch', choose: 'Vybrat archiv do 128 MiB',
    invalid: 'Vyber platný neprázdný soubor .sqbranch do 128 MiB.',
    review: 'Ověřit archiv a konflikty', reviewing: 'Ověřuji archiv a původní historii…',
    clear: 'Zrušit náhled', loading: 'Ověřuji skutečný obsah přes SHA-256 a backend…',
    ready: 'Archiv je ověřený a v této chvíli nemá konflikt identit.',
    blocked: 'Obnova je zablokovaná: cílová databáze již obsahuje kolidující identity.',
    name: 'Původní Run', selected: 'Vybraná Branch', viewer: 'Původní Viewer Branch',
    head: 'Saved HEAD', digest: 'SHA-256 archivu', size: 'Velikost',
    branches: 'Obsažené Branche', revisions: 'Uložené revize', audit: 'Události auditu',
    checkpoints: 'Checkpointy', omissions: 'Záměrně vynechané oblasti',
    unresolved: 'Nevyřešené reference balíčků', conflicts: 'Konflikty v cílové databázi',
    more: 'Další konflikty nejsou v náhledu vypsané; celkový počet:',
    limitation: 'Obnova zachová původní identifikátory a vyžaduje volné identity v cílové databázi.',
    confirmHeading: 'Obnova ověřeného archivu', operator: 'Jméno operátora',
    reason: 'Důvod obnovy', consent: 'Potvrzuji obnovu z ověřeného souboru.',
    restore: 'Obnovit Run', restoring: 'Obnovuji Run…',
    retry: 'Ověřit výsledek opakováním obnovy',
    retryHint: 'Výsledek obnovy se nepodařilo potvrdit. Opakování použije stejný příkaz a nevytvoří duplicitní Run.',
    refresh: 'Ověř archiv znovu, protože cílový stav se změnil.',
    restored: 'Run byl úspěšně obnoven.', openRun: 'Otevřít obnovený Run',
    fullArchive: 'Celý uložený Run', customArchive: 'Vlastní výběr větví', branchArchive: 'Vybraná větev s historií', scope: 'Rozsah archivu'
  },
  en: {
    title: 'Saved Branch import review', intro: 'Independently validate the file and target-database collisions first. This preview never restores, saves or overwrites anything.',
    runs: 'Back to Runs', file: 'Archive .sqbranch file', choose: 'Select an archive up to 128 MiB',
    invalid: 'Select a valid nonempty .sqbranch archive up to 128 MiB.',
    review: 'Validate archive and conflicts', reviewing: 'Validating archive and original history…',
    clear: 'Clear review', loading: 'Verifying exact SHA-256 file bytes and backend history…',
    ready: 'The archive is verified and currently has no target identity conflicts.',
    blocked: 'Restore is blocked: the target already contains conflicting identities.',
    name: 'Original Run', selected: 'Selected Branch', viewer: 'Original Viewer Branch',
    head: 'Saved HEAD', digest: 'Archive SHA-256', size: 'Size',
    branches: 'Included Branches', revisions: 'Saved revisions', audit: 'Audit events',
    checkpoints: 'Checkpoints', omissions: 'Intentionally omitted areas',
    unresolved: 'Unresolved package references', conflicts: 'Target database conflicts',
    more: 'Additional conflicts are not shown here; total count:',
    limitation: 'Restore preserves original identities and requires those identities to be available in the target database.',
    confirmHeading: 'Restore the reviewed archive', operator: 'Operator name',
    reason: 'Restore reason', consent: 'I confirm restoration from the reviewed file.',
    restore: 'Restore Run', restoring: 'Restoring Run…',
    retry: 'Retry the same restore',
    retryHint: 'The restore outcome could not be confirmed. Retrying uses the same command and cannot create a duplicate Run.',
    refresh: 'Review the archive again because the target state has changed.',
    restored: 'The Run was restored successfully.', openRun: 'Open restored Run',
    fullArchive: 'Entire Saved Run', customArchive: 'Custom Branch selection', branchArchive: 'Selected Branch with history', scope: 'Archive scope'
  }
}

const fileAllowed = (file: File | null) => file !== null &&
  Number.isSafeInteger(file.size) && file.size > 0 &&
  file.size <= MAX_IMPORT_ARCHIVE_BYTES && /\.sqbranch$/i.test(file.name)

export function SavedBranchArchiveImportPage(): JSX.Element {
  const {language} = useLanguage()
  const l = texts[language]
  const [file,setFile] = useState<File | null>(null)
  const [reviewed,setReviewed] = useState<{file: File; preview: SavedBranchImportPreview; generation: number} | null>(null)
  const [busy,setBusy] = useState<'preview' | 'restore' | null>(null)
  const [error,setError] = useState<string | null>(null)
  const [operator,setOperator] = useState('')
  const [reason,setReason] = useState('')
  const [consent,setConsent] = useState(false)
  const [pendingCommand,setPendingCommand] = useState<ArchiveRestoreCommand | null>(null)
  const [restoredRun,setRestoredRun] = useState<string | null>(null)
  const [copyActivity,setCopyActivity] = useState<ArchiveCopyActivity>('idle')
  const copyActivityRef = useRef<ArchiveCopyActivity>('idle')
  const [restoreInitial] = useState(readRestorePending)
  const [restoreActivity,setRestoreActivity] = useState<RestoreActivity>(() =>
    restoreSnapshotLocksSource(restoreInitial) ? 'uncertain' : 'idle')
  const restoreActivityRef = useRef<RestoreActivity>(restoreActivity)
  const pendingRestoreRef = useRef<ArchiveRestoreCommand | null>(null)
  const generation = useRef(0)
  const inFlight = useRef<AbortController | null>(null)

  const onCopyActivity = useCallback((activity: ArchiveCopyActivity, sourceGeneration?: number): boolean => {
    if (sourceGeneration !== undefined && sourceGeneration !== generation.current) return false
    if ((activity === 'preview' || activity === 'confirm') &&
        (sourceGeneration === undefined || inFlight.current || pendingRestoreRef.current ||
          copyActivityRef.current === 'complete' || restoreActivityLocksSource(restoreActivityRef.current))) return false
    if (activity === 'complete') {
      generation.current += 1
      setConsent(false)
    }
    copyActivityRef.current = activity
    setCopyActivity(activity)
    return true
  }, [])
  const onRestoreActivity = useCallback((activity: RestoreActivity, sourceGeneration?: number): boolean => {
    if (sourceGeneration !== undefined && sourceGeneration !== generation.current) return false
    if (activity === 'read' || activity === 'write') {
      if (inFlight.current || pendingRestoreRef.current) return false
      if (['preview','confirm','uncertain'].includes(copyActivityRef.current)) return false
    }
    if (activity === 'complete') {
      generation.current += 1
      setConsent(false)
    }
    restoreActivityRef.current = activity
    setRestoreActivity(activity)
    return true
  }, [])
  const copyLocksSource = ['preview','confirm','uncertain'].includes(copyActivity)
  const restoreLocksSource = restoreActivityLocksSource(restoreActivity)

  useEffect(() => () => {
    generation.current += 1
    inFlight.current?.abort()
  }, [])

  const invalidate = (): boolean => {
    if (pendingRestoreRef.current || ['confirm','uncertain'].includes(copyActivityRef.current)) return false
    if (restoreActivityLocksSource(restoreActivityRef.current)) return false
    generation.current += 1
    inFlight.current?.abort()
    inFlight.current = null
    setReviewed(null)
    setError(null)
    setBusy(null)
    setConsent(false)
    setReason('')
    setPendingCommand(null)
    pendingRestoreRef.current = null
    onCopyActivity('idle')
    onRestoreActivity('idle')
    setRestoredRun(null)
    return true
  }
  const choose = (selected: File | null) => {
    if (!invalidate()) return
    setFile(selected)
    if (selected && !fileAllowed(selected)) setError(l.invalid)
  }
  const preview = async () => {
    if (!fileAllowed(file) || inFlight.current || pendingRestoreRef.current ||
        ['preview','confirm','uncertain'].includes(copyActivityRef.current)) return
    if (restoreActivityLocksSource(restoreActivityRef.current)) return
    onCopyActivity('idle')
    onRestoreActivity('idle')
    const exactFile = file!
    const current = ++generation.current
    const controller = new AbortController()
    inFlight.current = controller
    setBusy('preview')
    setError(null)
    setReviewed(null)
    setConsent(false)
    setReason('')
    setRestoredRun(null)
    try {
      const answer = await previewSavedBranchImport(exactFile, controller.signal)
      if (current !== generation.current || controller.signal.aborted) return
      setReviewed({file: exactFile,preview: answer,generation: current})
    } catch (cause) {
      if (current === generation.current && !controller.signal.aborted) {
        setError(formatApiError(cause))
      }
    } finally {
      if (inFlight.current === controller) inFlight.current = null
      if (current === generation.current) setBusy(null)
    }
  }
  const data = reviewed?.file === file ? reviewed.preview : null
  const sourceFresh = reviewed?.generation === generation.current
  const restore = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!file || !data?.can_restore || !consent || !operator.trim() || !reason.trim() ||
        inFlight.current || restoredRun || copyActivityRef.current !== 'idle' ||
        restoreActivityRef.current !== 'idle' ||
        (!pendingRestoreRef.current && reviewed?.generation !== generation.current)) return
    const command = pendingRestoreRef.current ?? {
      commandId: crypto.randomUUID(), operatorLabel: operator.trim(), auditReason: reason.trim()
    }
    const current = ++generation.current
    const controller = new AbortController()
    inFlight.current = controller
    pendingRestoreRef.current = command
    setPendingCommand(command)
    setBusy('restore')
    setError(null)
    try {
      await confirmSavedBranchImport(file, data, command, controller.signal)
      if (current !== generation.current || controller.signal.aborted) return
      setRestoredRun(data.run_id)
      setPendingCommand(null)
      pendingRestoreRef.current = null
      setConsent(false)
    } catch (cause) {
      if (current !== generation.current || controller.signal.aborted) return
      if (cause instanceof ArchiveRestoreRejected &&
          ['stale_import_preview', 'identity_conflict'].includes(cause.code ?? '')) {
        setReviewed(null)
        setConsent(false)
        setPendingCommand(null)
        pendingRestoreRef.current = null
        setError(l.refresh + ' ' + formatApiError(cause))
      } else {
        setError(formatApiError(cause))
      }
    } finally {
      if (inFlight.current === controller) inFlight.current = null
      if (current === generation.current) setBusy(null)
    }
  }
  return <section className="panel" aria-label={l.title}>
    <div className="page-intro">
      <h2>{l.title}</h2>
      <p>{l.intro}</p>
    </div>
    <p><Link to="/admin/runs">{l.runs}</Link></p>
    <div className="run-home-status-block">
      <label htmlFor="saved-branch-import-file">{l.file}</label>
      <input id="saved-branch-import-file" type="file" accept=".sqbranch"
        aria-label={l.choose} disabled={busy !== null || pendingCommand !== null || copyLocksSource || restoreLocksSource}
        onChange={event => {
          const picked = event.currentTarget.files?.[0] ?? null
          choose(picked)
          event.currentTarget.value = ''
        }} />
      {file && <p className="status">{file.name} · {file.size.toLocaleString()} B</p>}
      <div className="actions">
        <button type="button" disabled={!fileAllowed(file) || busy !== null || pendingCommand !== null || copyLocksSource || restoreLocksSource}
          onClick={() => void preview()}>{busy === 'preview' ? l.reviewing : l.review}</button>
        {(file || data || error || busy) && !pendingCommand &&
          copyActivity !== 'confirm' && copyActivity !== 'uncertain' && !restoreLocksSource && <button type="button" onClick={() => {
          if (invalidate()) setFile(null)
        }}>{l.clear}</button>}
      </div>
    </div>
    {busy === 'preview' && <p role="status">{l.loading}</p>}
    {error && <p role="alert" className="error">{error}</p>}
    {data && <section aria-label={l.title + ' result'}>
      {sourceFresh && !restoredRun && <p role={data.can_restore ? 'status' : 'alert'}>
        {data.can_restore ? l.ready : l.blocked}</p>}
      <dl>
        <dt>{l.name}</dt><dd>{data.display_name} · <code>{data.run_id}</code></dd>
        <dt>{l.scope}</dt><dd>{data.scope === 'custom_saved_branches' ? l.customArchive :
          data.scope === 'full_saved_run' ? l.fullArchive : l.branchArchive}</dd>
        <dt>{l.selected}</dt><dd><code>{data.selected_branch_id}</code></dd>
        <dt>{l.viewer}</dt><dd><code>{data.viewer_branch_id}</code></dd>
        <dt>{l.head}</dt><dd><code>{data.selected_head_revision_id}</code></dd>
        <dt>{l.digest}</dt><dd><code style={{overflowWrap:'anywhere'}}>{data.archive_digest}</code></dd>
        <dt>{l.size}</dt><dd>{data.archive_size_bytes.toLocaleString()} B</dd>
        <dt>{l.branches}</dt><dd>{data.branches.length}</dd>
        <dt>{l.revisions}</dt><dd>{data.history.length}</dd>
        <dt>{l.audit}</dt><dd>{data.audit_event_count}</dd>
        <dt>{l.checkpoints}</dt><dd>{data.checkpoint_count}</dd>
        <dt>{l.unresolved}</dt><dd>{data.unresolved_package_references.length}</dd>
        <dt>{l.conflicts}</dt><dd>{data.conflicts.length}</dd>
      </dl>
      {data.conflicts.length > 0 && <ul aria-label={l.conflicts}>
        {data.conflicts.slice(0,50).map((conflict,i)=><li key={i}>
          {conflict.code} · {conflict.identity} {conflict.area ? ' · ' + conflict.area : ''}
        </li>)}
      </ul>}
      {data.conflicts.length > 50 && <p role="status">{l.more} {data.conflicts.length}</p>}
      {data.same_run_comparison?.run_id === data.run_id &&
        data.conflicts.some(conflict => conflict.code === 'run_identity_exists' &&
          conflict.area === 'runs' && conflict.identity === data.run_id) &&
        <SavedRunArchiveComparison key={data.preview_fingerprint} comparison={data.same_run_comparison}/>}
      <h3>{l.omissions}</h3>
      <ul>{data.omitted_areas.map((area,i)=><li key={i}>{area}</li>)}</ul>
      <p className="status">{l.limitation}</p>
      {restoredRun && <p role="status">
        {l.restored}{' '}<Link to={'/admin/runs/' + encodeURIComponent(restoredRun)}>{l.openRun}</Link>
      </p>}
      {data.can_restore && !restoredRun && copyActivity !== 'complete' && (sourceFresh || pendingCommand !== null) && <form onSubmit={restore}>
        <fieldset disabled={busy !== null || pendingCommand !== null || copyActivity !== 'idle' || restoreActivity !== 'idle'}>
          <legend>{l.confirmHeading}</legend>
          <label>{l.operator}{' '}<input value={operator} required maxLength={160}
            onChange={event => setOperator(event.target.value)} /></label>
          <label>{l.reason}{' '}<textarea value={reason} required maxLength={1000}
            onChange={event => setReason(event.target.value)} /></label>
          <label><input type="checkbox" checked={consent}
            onChange={event => setConsent(event.target.checked)} /> {l.consent}</label>
        </fieldset>
        {pendingCommand && busy === null && <p className="status">{l.retryHint}</p>}
        <button type="submit" disabled={busy !== null || copyActivity !== 'idle' || restoreActivity !== 'idle' || !consent || !operator.trim() || !reason.trim()}>
          {busy === 'restore' ? l.restoring : pendingCommand ? l.retry : l.restore}
        </button>
      </form>}
      {file && !restoredRun && <SavedRunArchiveCopyImport
        key={data.archive_digest + ':' + data.preview_fingerprint + ':' + reviewed?.generation}
        file={file} source={data} disabled={busy !== null || pendingCommand !== null || restoreLocksSource || !sourceFresh}
        onActivity={activity => onCopyActivity(activity,reviewed?.generation)}/>}
    </section>}
    <SavedRunArchiveRestoreImport
      initial={restoreInitial} sourceEpoch={generation.current}
      source={sourceFresh && file && data ? {file, preview: data, generation: reviewed!.generation} : null}
      disabled={busy !== null || pendingCommand !== null || copyLocksSource}
      onActivity={onRestoreActivity}/>
  </section>
}
