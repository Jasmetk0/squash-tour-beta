import { useEffect, useRef, useState } from 'react'

import type { PortableArchivesCapability } from '../../api/gen2Managed'
import {
  cancelArchiveJob,
  downloadArchiveJobFile,
  downloadManagedArchiveExport,
  formatArchiveBytes,
  previewManagedArchiveExport,
  startManagedExportJob,
  waitForArchiveJob,
  type ArchiveExportPreview,
  type ArchiveJobSnapshot,
  type ExportMode,
} from '../../api/gen2ManagedArchives'
import type { VerifiedBranch } from '../../api/gen2ManagedFork'
import { SectionCard } from '../../components/RunScopedUi'

function triggerBrowserSave(blob: Blob, filename: string): void {
  const link = document.createElement('a')
  const url = URL.createObjectURL(blob)
  try {
    link.href = url
    link.download = filename
    document.body.appendChild(link)
    link.click()
  } finally {
    link.remove()
    URL.revokeObjectURL(url)
  }
}

type Props = {
  runId: string
  currentBranchId: string
  primaryBranchId: string
  branches: VerifiedBranch[]
  isManual: boolean
  capability: PortableArchivesCapability
  cs: boolean
}

type ExportOperation = {
  controller: AbortController
  awaitingJob: boolean
  cancelRequested: boolean
  jobId?: string
}

function requestCancellation(operation: ExportOperation) {
  if (operation.cancelRequested) return
  operation.cancelRequested = true
  if (operation.jobId) sendCancellation(operation.jobId)
}

function sendCancellation(id: string) {
  // Only the terminal poll can confirm cancellation, even if this request fails.
  void cancelArchiveJob(id).catch(() => undefined)
}

function requireReviewedExport(job: ArchiveJobSnapshot, preview: ArchiveExportPreview) {
  const result = job.result
  if (!job.download_ready || result?.run_id !== preview.run_id
    || result?.archive_digest !== preview.archive_digest || result?.archive_size_bytes !== preview.archive_size_bytes) {
    throw new Error('Export job does not match the reviewed archive')
  }
}

const exportModes: ExportMode[] = ['full_run', 'custom_branches', 'compact_snapshot']

function availableModes({ capability, isManual }: Props): ExportMode[] {
  return exportModes.filter(mode => capability[mode] && !(mode === 'compact_snapshot' && isManual))
}

export function ManagedPortableExport(props: Props): JSX.Element {
  const modes = availableModes(props)
  if (!modes.length) {
    return (
      <SectionCard title={props.cs ? 'Přenositelný export kariéry' : 'Portable career export'}>
        <p role="note">{props.cs ? 'Pro tuto kariéru není dostupný žádný rozsah exportu.' : 'No export scope is available for this career.'}</p>
      </SectionCard>
    )
  }
  const key = JSON.stringify([props.runId, props.currentBranchId, modes, props.capability.jobs === true])
  return <ExportForm key={key} {...props} modes={modes} />
}

function ExportForm({
  runId,
  currentBranchId,
  primaryBranchId,
  branches,
  isManual,
  capability,
  cs,
  modes,
}: Props & { modes: ExportMode[] }): JSX.Element {
  const [mode, setMode] = useState<ExportMode>(modes[0])
  const [selectedBranches, setSelectedBranches] = useState<string[]>([currentBranchId])
  const [compactBranch, setCompactBranch] = useState<string>(currentBranchId)
  const [preview, setPreview] = useState<ArchiveExportPreview>()
  const [job, setJob] = useState<ArchiveJobSnapshot>()
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<string>()
  const [error, setError] = useState<string>()
  const [cancelling, setCancelling] = useState(false)
  const active = useRef<ExportOperation | null>(null)

  const selection = {
    run_id: runId,
    mode,
    ...(mode === 'custom_branches' ? { selected_branch_ids: selectedBranches } : {}),
    ...(mode === 'compact_snapshot' ? { branch_id: compactBranch } : {}),
  }

  const branchOptions: VerifiedBranch[] = branches.length
    ? branches
    : [{
        branch_id: currentBranchId,
        display_name: currentBranchId === primaryBranchId ? 'Timeline 1' : (cs ? 'Aktuální větev' : 'Current branch'),
        parent_branch_id: null,
        from_revision_id: null,
        saved_head_revision_id: '',
      }]

  useEffect(() => () => {
    const operation = active.current
    if (!operation) return
    active.current = null
    operation.controller.abort()
    requestCancellation(operation)
  }, [])

  function begin(awaitingJob: boolean): ExportOperation {
    const operation = { controller: new AbortController(), awaitingJob, cancelRequested: false }
    active.current = operation
    setBusy(true)
    setCancelling(false)
    setError(undefined)
    setNotice(undefined)
    setJob(undefined)
    return operation
  }

  function finish(operation: ExportOperation) {
    if (active.current !== operation) return
    active.current = null
    setBusy(false)
    setCancelling(false)
    setJob(undefined)
  }

  function resetPreview() {
    setPreview(undefined)
    setNotice(undefined)
    setError(undefined)
  }

  function toggleBranch(branchId: string) {
    resetPreview()
    setSelectedBranches(prev =>
      prev.includes(branchId) ? prev.filter(id => id !== branchId) : [...prev, branchId],
    )
  }

  function handleCancel() {
    const operation = active.current
    if (!operation || operation.cancelRequested) return
    requestCancellation(operation)
    if (operation.awaitingJob) {
      setCancelling(true)
      setNotice(cs ? 'Čekám na výsledek exportu po žádosti o zrušení.' : 'Waiting for export status after cancellation request.')
      return
    }
    operation.controller.abort()
    finish(operation)
    setNotice(cs ? 'Místní operace byla zastavena.' : 'Local operation stopped.')
  }

  async function handlePreview() {
    if (active.current || !canPreview) return
    const operation = begin(false)
    const { signal } = operation.controller
    setPreview(undefined)
    try {
      const result = await previewManagedArchiveExport(selection, signal)
      if (!signal.aborted) setPreview(result)
    } catch (reason) {
      if (!signal.aborted) setError(reason instanceof Error ? reason.message : String(reason))
    } finally {
      finish(operation)
    }
  }

  async function monitorExport(operation: ExportOperation, started: ArchiveJobSnapshot) {
    const { signal } = operation.controller
    if (started.status === 'queued' || started.status === 'running') {
      operation.jobId = started.job_id
      if (operation.cancelRequested) sendCancellation(started.job_id)
    }
    signal.throwIfAborted()
    const result = await waitForArchiveJob(started, signal, setJob)
    signal.throwIfAborted()
    operation.awaitingJob = false
    delete operation.jobId
    setJob(undefined)
    if (result.status === 'cancelled') {
      setNotice(cs ? 'Exportní operace byla zrušena.' : 'Export operation was cancelled.')
      return
    }
    if (result.status !== 'completed') throw new Error(result.error?.message || 'Export job failed')
    if (operation.cancelRequested) {
      setNotice(cs ? 'Server dokončil export. Stažení bylo zrušeno.' : 'Export completed on the server. Download skipped.')
      return
    }
    return result
  }

  async function handleExportSave() {
    if (!preview || active.current || !canPreview) return
    const operation = begin(Boolean(capability.jobs))
    const { signal } = operation.controller
    const requestPayload = {
      ...selection,
      expected_branch_heads: preview.expected_branch_heads,
      expected_archive_digest: preview.archive_digest,
    }
    try {
      let saved: { blob: Blob; filename: string }
      if (capability.jobs) {
        // Keep the acknowledgement observable so a late job can still be cancelled.
        const started = await startManagedExportJob(requestPayload)
        const result = await monitorExport(operation, started)
        if (!result || signal.aborted) return
        requireReviewedExport(result, preview)
        saved = await downloadArchiveJobFile(result.job_id, result.download_filename ?? 'gen2-career.sqg2', signal)
      } else {
        saved = await downloadManagedArchiveExport(requestPayload, signal)
      }
      if (signal.aborted) return
      if (saved.blob.size !== preview.archive_size_bytes) throw new Error('Archive download size differs from preview')
      triggerBrowserSave(saved.blob, saved.filename)
      setNotice(
        cs
          ? `Archiv byl uložen (${saved.filename}, ${formatArchiveBytes(saved.blob.size)}).`
          : `Archive saved (${saved.filename}, ${formatArchiveBytes(saved.blob.size)}).`,
      )
    } catch (reason) {
      if (!signal.aborted) {
        // If polling failed, do not orphan the original job or cancel an unrelated response ID.
        if (operation.jobId) requestCancellation(operation)
        setNotice(undefined)
        setError(reason instanceof Error ? reason.message : String(reason))
      }
    } finally {
      finish(operation)
    }
  }

  const compactBlocked = isManual || !capability.compact_snapshot
  const visibleBranches = new Set(branchOptions.map(branch => branch.branch_id))
  const missingBranches = selectedBranches.filter(id => !visibleBranches.has(id))
  const canPreview = !busy && modes.includes(mode)
    && (mode !== 'custom_branches' || (selectedBranches.length > 0 && missingBranches.length === 0))
    && (mode !== 'compact_snapshot' || visibleBranches.has(compactBranch))

  return (
    <SectionCard title={cs ? 'Přenositelný export kariéry' : 'Portable career export'}>
      <label htmlFor="portable-export-mode">{cs ? 'Rozsah exportu' : 'Export scope'}</label>
      <select
        id="portable-export-mode"
        value={mode}
        disabled={busy}
        onChange={event => {
          setMode(event.target.value as ExportMode)
          resetPreview()
        }}
      >
        {capability.full_run && (
          <option value="full_run">{cs ? 'Úplný archiv (všechny větve a historie)' : 'Full archive (all branches & history)'}</option>
        )}
        {capability.custom_branches && (
          <option value="custom_branches">{cs ? 'Vlastní export (vybrané větve + závislosti)' : 'Custom export (selected branches + dependencies)'}</option>
        )}
        {capability.compact_snapshot && (
          <option value="compact_snapshot" disabled={isManual}>
            {cs ? 'Kompaktní snapshot (aktuální stav jedné větve)' : 'Compact snapshot (current state of one branch)'}
          </option>
        )}
      </select>

      {isManual && (
        <p role="note">
          {cs
            ? 'Manuální/prázdné kariéry podporují Úplný archiv a Vlastní export; Kompaktní snapshot je dostupný jen pro nativní Tour kariéry.'
            : 'Manual/empty careers support Full and Custom archives; Compact snapshot requires a native Tour career.'}
        </p>
      )}

      {mode === 'custom_branches' && (
        <fieldset disabled={busy}>
          <legend>{cs ? 'Vybrané větve (společná minulost a povinné závislosti se přidají automaticky)' : 'Selected branches (shared history and required dependencies are added automatically)'}</legend>
          {missingBranches.map(id => (
            <label key={id} style={{ display: 'block' }}>
              <input type="checkbox" checked onChange={() => toggleBranch(id)} />{' '}
              {cs ? 'Nedostupná větev, zrušte výběr' : 'Unavailable branch, deselect to continue'} ({id})
            </label>
          ))}
          {branchOptions.map(branch => (
            <label key={branch.branch_id} style={{ display: 'block' }}>
              <input
                type="checkbox"
                checked={selectedBranches.includes(branch.branch_id)}
                onChange={() => toggleBranch(branch.branch_id)}
              />{' '}
              {branch.display_name} ({branch.branch_id})
            </label>
          ))}
        </fieldset>
      )}

      {mode === 'compact_snapshot' && !compactBlocked && (
        <div>
          <label htmlFor="portable-compact-branch">{cs ? 'Cílová větev snapshotu' : 'Target snapshot branch'}</label>
          <select
            id="portable-compact-branch"
            value={compactBranch}
            disabled={busy}
            onChange={event => {
              setCompactBranch(event.target.value)
              resetPreview()
            }}
          >
            {!visibleBranches.has(compactBranch) && (
              <option value={compactBranch} disabled>
                {cs ? 'Nedostupná větev' : 'Unavailable branch'} ({compactBranch})
              </option>
            )}
            {branchOptions.map(branch => (
              <option key={branch.branch_id} value={branch.branch_id}>
                {branch.display_name} ({branch.branch_id})
              </option>
            ))}
          </select>
          <p role="note">
            {cs
              ? 'Kompaktní snapshot zahodí předchozí uložené revize a ostatní větve, ale zachová kompletní aktuální stav pro bezpečné pokračování.'
              : 'Compact snapshot drops prior Saved revisions and other branches while keeping full current Saved state for continuation.'}
          </p>
        </div>
      )}

      <div>
        <button type="button" disabled={!canPreview} onClick={() => { void handlePreview() }}>
          {cs ? 'Zobrazit preview exportu' : 'Preview export'}
        </button>{' '}
        {preview && (
          <button type="button" disabled={!canPreview} onClick={() => { void handleExportSave() }}>
            {cs ? 'Exportovat a uložit soubor' : 'Export and save file'}
          </button>
        )}{' '}
        {busy && (
          <button
            type="button"
            disabled={cancelling}
            onClick={handleCancel}
          >
            {cs ? 'Zrušit operaci' : 'Cancel operation'}
          </button>
        )}
      </div>

      {busy && (
        <div role="status" aria-live="polite">
          <p>
            {cs ? 'Probíhá export' : 'Export in progress'}: {job ? `${job.stage} (${job.progress.percent} %)` : '…'}
          </p>
          {job && <progress value={job.progress.percent} max={100} />}
        </div>
      )}

      {preview && (
        <div aria-label={cs ? 'Preview exportu' : 'Export preview'}>
          <p>
            <strong>{preview.display_name}</strong> · {preview.format} ·{' '}
            {cs ? 'Odhad velikosti' : 'Estimated size'}: <strong>{formatArchiveBytes(preview.archive_size_bytes)}</strong>
          </p>
          <p>
            {cs ? 'Větve' : 'Branches'}: {preview.branches.length} · {cs ? 'Revize' : 'Revisions'}: {preview.revision_count} ·{' '}
            Blobs: {preview.blob_count} · SHA-256: <code>{preview.archive_digest.slice(0, 16)}</code>
          </p>
          <ul>
            {preview.branches.map(b => (
              <li key={b.branch_id}>
                {b.display_name} ({b.branch_id}) — {b.role}, {b.revision_count} {cs ? 'rev.' : 'revs'}
              </li>
            ))}
          </ul>
          {preview.omitted_branch_ids.length > 0 && (
            <p>
              {cs ? 'Vynechané větve' : 'Omitted branches'}: {preview.omitted_branch_ids.join(', ')}
            </p>
          )}
          <p>
            {cs ? 'Vynechané technické oblasti' : 'Omitted technical areas'}: {preview.omitted_areas.join(', ')}
          </p>
        </div>
      )}

      {notice && <p role="status">{notice}</p>}
      {error && <p role="alert">{error}</p>}
    </SectionCard>
  )
}
