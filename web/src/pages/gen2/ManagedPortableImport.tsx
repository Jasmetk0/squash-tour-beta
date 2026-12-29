import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'

import { newCommandId } from '../../admin/branchSimulation'
import { managedBranchPage, type PortableArchivesCapability } from '../../api/gen2Managed'
import {
  ArchiveApiError,
  cancelArchiveJob,
  confirmManagedArchiveImport,
  formatArchiveBytes,
  matchesImportReview,
  previewManagedArchiveImport,
  readManagedImportPreview,
  startManagedImportConfirmJob,
  startManagedImportPreviewJob,
  waitForArchiveJob,
  type ArchiveImportPreview,
  type ArchiveImportReceipt,
  type ArchiveJobSnapshot,
  type ImportMode,
} from '../../api/gen2ManagedArchives'
import { SectionCard } from '../../components/RunScopedUi'

function importReceipt(job: ArchiveJobSnapshot): ArchiveImportReceipt {
  if (job.status !== 'completed' || !job.result) {
    throw new Error(job.error?.message || 'Import job failed')
  }
  return job.result as unknown as ArchiveImportReceipt
}

function isCommitLocked(job?: ArchiveJobSnapshot): boolean {
  return Boolean(job?.kind === 'import_confirm' && (job.commit_entered || job.cancellable === false))
}

function cancellationReachedCommit(reason: unknown): boolean {
  if (!(reason instanceof ArchiveApiError)) return false
  return reason.code === 'cancel_past_commit_point' || reason.code === 'cancel_already_completed'
}

type Props = {
  capability: PortableArchivesCapability
  cs: boolean
  onImported: (receipt: ArchiveImportReceipt) => void
}

type ImportOperation = {
  kind: 'import_preview' | 'import_confirm'
  id?: string
  cancelRequested: boolean
  discard: boolean
}

export function ManagedPortableImport({ capability, cs, onImported }: Props): JSX.Element {
  const [file, setFile] = useState<File | null>(null)
  const [mode, setMode] = useState<ImportMode>('new')
  const [targetName, setTargetName] = useState('')
  // Repeating confirmation after a lost response must query the original command.
  const [review, setReview] = useState<{ preview: ArchiveImportPreview; commandId: string; uncertain?: boolean }>()
  const preview = review?.preview
  const [replaceConfirmed, setReplaceConfirmed] = useState(false)
  const [receipt, setReceipt] = useState<ArchiveImportReceipt>()
  const [job, setJob] = useState<ArchiveJobSnapshot>()
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<string>()
  const [error, setError] = useState<string>()
  const abortRef = useRef<AbortController | null>(null)
  const operationRef = useRef<ImportOperation | null>(null)
  const commitLockedRef = useRef(false)

  useEffect(() => () => {
    abortRef.current?.abort()
    abortRef.current = null
    const active = operationRef.current
    if (active?.id && !active.cancelRequested && !commitLockedRef.current) {
      void cancelArchiveJob(active.id).catch(() => {})
    }
    operationRef.current = null
  }, [])

  function updateJob(next: ArchiveJobSnapshot | undefined) {
    // A poll started before a cancellation reply must not reopen a committed job.
    commitLockedRef.current = !!next && (commitLockedRef.current || isCommitLocked(next))
    setJob(next)
  }

  function handleFileChange(next: File | null) {
    setFile(next)
    setMode('new')
    setTargetName('')
    setReview(undefined)
    setReplaceConfirmed(false)
    setReceipt(undefined)
    updateJob(undefined)
    setNotice(undefined)
    setError(undefined)
  }

  async function handleCancel() {
    if (commitLockedRef.current) return
    const active = operationRef.current
    if (active) {
      if (active.cancelRequested) return
      active.cancelRequested = true
      active.discard = active.kind === 'import_preview'
      if (active.id) {
        await requestImportCancellation(active, active.id)
        return
      }
      setNotice(cs
        ? 'Čekám na ID importu, abych mohl požádat o zrušení.'
        : 'Waiting for the import job ID to request cancellation.')
      return
    }
    abortRef.current?.abort()
    abortRef.current = null
    setBusy(false)
    setNotice(cs ? 'Náhled byl zahozen. Server může ověření dokončovat.'
      : 'Review discarded. The server may still be validating the archive.')
  }

  async function requestImportCancellation(active: ImportOperation, id: string) {
    setNotice(cs ? 'Čekám na výsledek žádosti o zrušení.' : 'Waiting for the cancellation result.')
    try {
      const cancelled = await cancelArchiveJob(id)
      if (operationRef.current !== active) return
      if (cancelled.kind !== active.kind) throw new Error('Unconfirmed cancellation')
      if (cancelled.status !== 'cancelled') updateJob(cancelled)
    } catch (reason) {
      if (operationRef.current !== active) return
      if (active.kind === 'import_confirm' && cancellationReachedCommit(reason)) {
        commitLockedRef.current = true
        setNotice(cs
          ? 'Operace překročila hranici commitu — nelze ji zrušit, dokončuje se bezpečná publikace.'
          : 'Operation has passed the commit boundary and can no longer be cancelled; waiting for completion.')
      } else {
        active.cancelRequested = false
        setNotice(cs ? 'Zrušení se nepodařilo potvrdit. Sleduji stav importu.' : 'Cancellation could not be confirmed. Waiting for the import status.')
      }
    }
  }

  async function runValidate(nextMode: ImportMode = mode, nextName: string = targetName) {
    if (!file || busy) return
    const controller = new AbortController()
    abortRef.current = controller
    setBusy(true)
    setError(undefined)
    setNotice(undefined)
    setReceipt(undefined)
    setReplaceConfirmed(false)
    setReview(undefined)
    updateJob(undefined)
    try {
      const options = { mode: nextMode, targetDisplayName: nextName.trim() || undefined }
      const archive = file
      let result: ArchiveImportPreview
      if (capability.jobs) {
        const final = await followImport('import_preview',
          () => startManagedImportPreviewJob(archive, options), controller.signal)
        if (!final) return
        result = readManagedImportPreview(final, archive, options)
      } else {
        result = await previewManagedArchiveImport(archive, options, controller.signal)
      }
      if (!controller.signal.aborted) {
        setMode(nextMode)
        setReview({ preview: result, commandId: newCommandId() })
        setTargetName(result.suggested_display_name ?? result.target_display_name)
      }
    } catch (reason) {
      if (!controller.signal.aborted) {
        setNotice(undefined)
        setError(reason instanceof Error ? reason.message : String(reason))
      }
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null
        setBusy(false)
      }
    }
  }

  async function followImport(
    kind: ImportOperation['kind'], start: () => Promise<ArchiveJobSnapshot>, signal: AbortSignal,
  ) {
    const active: ImportOperation = { kind, cancelRequested: false, discard: false }
    operationRef.current = active
    try {
      // Keep the acknowledgement observable across route changes. A late ID
      // is needed to cancel an accepted job even after the panel unmounts.
      const started = await start()
      const running = started.status === 'queued' || started.status === 'running'
      const canCancel = running && !isCommitLocked(started)
      if (signal.aborted) {
        if (canCancel) void cancelArchiveJob(started.job_id).catch(() => {})
        return
      }
      active.id = started.job_id
      const completion = waitForArchiveJob(started, signal, next => {
        if (!signal.aborted) updateJob(next)
      })
      if (active.cancelRequested && canCancel) void requestImportCancellation(active, started.job_id)
      const final = await completion
      if (signal.aborted) return
      // A late validation may be discarded, but a committed import must still show its receipt.
      if (kind === 'import_preview' && (active.discard || final.status === 'cancelled')) {
        setNotice(cs ? 'Náhled archivu byl zahozen.' : 'Archive validation discarded.')
        return
      }
      return final
    } catch (reason) {
      if (active.id && kind === 'import_preview' && !active.cancelRequested && !signal.aborted) {
        void cancelArchiveJob(active.id).catch(() => {})
      }
      throw reason
    } finally {
      if (operationRef.current === active) operationRef.current = null
    }
  }

  function readCompletedImport(finalJob: ArchiveJobSnapshot) {
    if (finalJob.status !== 'cancelled') return importReceipt(finalJob)
    setNotice(review?.uncertain
      ? cs ? 'Zrušen byl pouze poslední pokus. V seznamu kariér ověřte, zda se předchozí import dokončil.'
        : 'Only this retry was cancelled. Check the career list to see if the earlier import completed.'
      : cs ? 'Import byl bezpečně zrušen.' : 'Import was safely cancelled.')
    return undefined
  }

  async function submitImport(
    archive: File,
    options: Parameters<typeof startManagedImportConfirmJob>[1],
    signal: AbortSignal,
  ) {
    if (!capability.jobs) {
      commitLockedRef.current = true
      return confirmManagedArchiveImport(archive, options, signal)
    }
    const final = await followImport('import_confirm', () => startManagedImportConfirmJob(archive, options), signal)
    return final && readCompletedImport(final)
  }

  async function handleConfirm() {
    if (!file || !review || !preview?.can_import || busy) return
    if (mode === 'replace_existing' && !replaceConfirmed) return
    const controller = new AbortController()
    abortRef.current = controller
    setBusy(true)
    setError(undefined)
    setNotice(undefined)
    setReceipt(undefined)
    updateJob(undefined)
    const options = {
      commandId: review.commandId,
      expectedPreviewFingerprint: preview.preview_fingerprint,
      mode,
      targetDisplayName: preview.target_display_name,
    }
    try {
      const confirmed = await submitImport(file, options, controller.signal)
      if (capability.jobs && !confirmed) return
      if (controller.signal.aborted) return
      if (!confirmed || !matchesImportReview(confirmed, preview, options.commandId)) {
        throw new Error(cs
          ? 'Potvrzení importu neodpovídá ověřenému archivu. Před dalším importem zkontrolujte seznam kariér.'
          : 'The receipt does not match the reviewed import. Check the career list before importing again.')
      }
      setReceipt(confirmed)
      setReview(undefined)
      setNotice(undefined)
      onImported(confirmed)
    } catch (reason) {
      if (!controller.signal.aborted) {
        setReview(current => current?.commandId === options.commandId ? { ...current, uncertain: true } : current)
        setNotice(undefined)
        setError(reason instanceof Error ? reason.message : String(reason))
      }
    } finally {
      commitLockedRef.current = false
      if (abortRef.current === controller) {
        abortRef.current = null
        setBusy(false)
      }
    }
  }

  const sameRun = preview?.same_run_diff
  const commitLocked = commitLockedRef.current || isCommitLocked(job)
  const canConfirm = Boolean(
    preview?.can_import && !busy && (mode !== 'replace_existing' || replaceConfirmed),
  )

  return (
    <SectionCard title={cs ? 'Import přenositelné kariéry' : 'Import portable career'}>
      <div>
        <label htmlFor="portable-import-file">{cs ? 'Soubor archivu (.sqg2)' : 'Archive file (.sqg2)'}</label>{' '}
        <input
          id="portable-import-file"
          type="file"
          accept=".sqg2,.zip,application/octet-stream"
          disabled={busy}
          onChange={event => handleFileChange(event.target.files?.[0] ?? null)}
        />
      </div>

      <div>
        <label htmlFor="portable-import-name">{cs ? 'Cílový název kariéry' : 'Target career name'}</label>{' '}
        <input
          id="portable-import-name"
          type="text"
          maxLength={256}
          value={targetName}
          disabled={busy || !file}
          placeholder={cs ? 'Výchozí název z archivu' : 'Default name from archive'}
          onChange={event => {
            setTargetName(event.target.value)
            setReview(undefined)
          }}
        />
      </div>

      <div>
        <button type="button" disabled={!file || busy} onClick={() => { void runValidate(mode, targetName) }}>
          {cs ? 'Validovat archiv' : 'Validate archive'}
        </button>{' '}
        {busy && (
          <button type="button" disabled={commitLocked || operationRef.current?.cancelRequested}
            onClick={() => { void handleCancel() }}>
            {commitLocked
              ? cs ? 'Commit nelze zrušit' : 'Committing (cannot cancel)'
              : cs ? 'Zrušit operaci' : 'Cancel operation'}
          </button>
        )}
      </div>

      {busy && (
        <div role="status" aria-live="polite">
          <p>
            {preview ? (cs ? 'Probíhá import' : 'Import in progress')
              : (cs ? 'Ověřuji archiv' : 'Validating archive')} · {job ? `${job.stage} (${job.progress.percent} %)` : '…'}
          </p>
          {commitLocked && (
            <p role="note">
              {cs
                ? 'Hranice commitu dosažena — operaci již nelze zrušit, aby byla zachována transakční integrita.'
                : 'Commit boundary reached — cancellation is locked while durable publication completes.'}
            </p>
          )}
          {job && <progress value={job.progress.percent} max={100} />}
        </div>
      )}

      {preview && (
        <div aria-label={cs ? 'Výsledek validace archivu' : 'Archive validation preview'}>
          <p>
            <strong>{preview.display_name}</strong> · {preview.format} · {formatArchiveBytes(preview.archive_size_bytes)} ·{' '}
            {preview.branches.length} {cs ? 'větví' : 'branches'} · {preview.revision_count}{' '}
            {cs ? 'revizí' : 'revisions'} · {preview.blob_count} blobs
          </p>
          {preview.compact_source && (
            <p role="note">
              {cs
                ? 'Kompaktní snapshot: obsahuje aktuální uložený stav bez předchozích revizí.'
                : 'Compact snapshot: contains current Saved state without prior revisions.'}
            </p>
          )}

          {preview.conflicts.length > 0 && (
            <ul role="alert" aria-label={cs ? 'Konflikty importu' : 'Import conflicts'}>
              {preview.conflicts.map(conflict => (
                <li key={conflict.code}>
                  <strong>{conflict.code}:</strong> {conflict.message}
                  {conflict.suggested_display_name && (
                    <>
                      {' '}
                      ({cs ? 'návrh' : 'suggested'}: <code>{conflict.suggested_display_name}</code>)
                    </>
                  )}
                </li>
              ))}
            </ul>
          )}

          {sameRun && (
            <div aria-label={cs ? 'Porovnání stejné identity Runu' : 'Same run_id diff'}>
              <p>
                {cs ? 'Konflikt stejné identity Runu' : 'Same run_id detected'}: <code>{sameRun.run_id}</code> (
                {cs ? 'vztah' : 'relation'}: <strong>{sameRun.overall_relation}</strong>)
              </p>
              <table>
                <thead>
                  <tr>
                    <th scope="col">{cs ? 'Větev' : 'Branch'}</th>
                    <th scope="col">{cs ? 'Vztah' : 'Relation'}</th>
                    <th scope="col">{cs ? 'Lokální revize' : 'Local revs'}</th>
                    <th scope="col">{cs ? 'Archiv revize' : 'Archive revs'}</th>
                  </tr>
                </thead>
                <tbody>
                  {sameRun.branches.map(row => (
                    <tr key={row.branch_id}>
                      <td>{row.branch_id}</td>
                      <td>{row.relation}</td>
                      <td>{row.local?.revision_count ?? '—'}</td>
                      <td>{row.archive?.revision_count ?? '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div>
                {capability.independent_copy && sameRun.available_resolutions.independent_copy.supported && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => {
                      const copyName =
                        preview.suggested_display_name || `${preview.display_name} (Copy 1)`
                      void runValidate('independent_copy', copyName)
                    }}
                  >
                    {cs ? 'Připravit jako nezávislou kopii' : 'Prepare as independent copy'}
                  </button>
                )}{' '}
                <button
                  type="button"
                  disabled={busy || !sameRun.available_resolutions.replace_existing.supported
                    || sameRun.available_resolutions.replace_existing.blocked_by_unsaved_draft}
                  onClick={() => { void runValidate('replace_existing', sameRun.local_display_name) }}
                >
                  {cs ? 'Připravit obnovu existující kariéry' : 'Prepare explicit replace of existing career'}
                </button>
              </div>
            </div>
          )}

          {mode === 'independent_copy' && (
            <p role="note">
              {cs
                ? 'Nezávislá kopie dostane novou lokální identitu Runu a zachová původní sportovní historii i RNG seed bez přepisování historických hashů.'
                : 'Independent copy receives a new local Run ID while preserving original sporting history and RNG seeds without rewriting historical hashes.'}
            </p>
          )}

          {mode === 'replace_existing' && preview.can_import && (
            <label style={{ display: 'block' }}>
              <input
                type="checkbox"
                checked={replaceConfirmed}
                disabled={busy}
                onChange={event => setReplaceConfirmed(event.target.checked)}
              />{' '}
              {cs
                ? 'Potvrzuji zálohování současného stavu a výslovné nahrazení existující kariéry.'
                : 'I confirm creating a verified safety backup and explicitly replacing the existing career.'}
            </label>
          )}

          {preview.can_import && (
            <button type="button" disabled={!canConfirm} onClick={() => { void handleConfirm() }}>
              {mode === 'independent_copy'
                ? cs ? 'Potvrdit nezávislou kopii' : 'Confirm independent copy'
                : mode === 'replace_existing'
                  ? cs ? 'Zálohovat a obnovit kariéru' : 'Backup and replace career'
                  : cs ? 'Potvrdit import kariéry' : 'Confirm career import'}
            </button>
          )}
        </div>
      )}

      {receipt && (
        <div role="status" aria-label={cs ? 'Import dokončen' : 'Import complete'}>
          <p>
            {cs ? 'Kariéra byla úspěšně importována' : 'Career imported successfully'}:{' '}
            <strong>{receipt.display_name}</strong> ({receipt.mode}) ·{' '}
            <Link to={managedBranchPage(receipt.run_id, receipt.branch_id)}>
              {cs ? 'Otevřít importovanou kariéru' : 'Open imported career'}
            </Link>
          </p>
          {receipt.safety_backup && (
            <p>
              {cs ? 'Bezpečnostní záloha' : 'Safety backup'}: <code>{receipt.safety_backup.backup_id}</code>
            </p>
          )}
          {receipt.independent_copy_provenance && (
            <p>
              {cs ? 'Nové lokální ID' : 'New local ID'}: <code>{receipt.independent_copy_provenance.local_run_id}</code> ·{' '}
              {cs ? 'Původní sportovní ID' : 'Original sporting ID'}:{' '}
              <code>{receipt.independent_copy_provenance.sporting_run_id}</code>
            </p>
          )}
        </div>
      )}

      {notice && <p role="status">{notice}</p>}
      {error && <p role="alert">{error}</p>}
    </SectionCard>
  )
}
