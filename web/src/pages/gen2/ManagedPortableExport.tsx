import { useEffect, useRef, useState } from 'react'

import type { PortableArchivesCapability } from '../../api/gen2Managed'
import {
  cancelArchiveJob,
  downloadArchiveJobFile,
  downloadManagedArchiveExport,
  formatArchiveBytes,
  pollArchiveJob,
  previewManagedArchiveExport,
  startManagedExportJob,
  type ArchiveExportPreview,
  type ArchiveJobSnapshot,
  type ExportMode,
} from '../../api/gen2ManagedArchives'
import type { VerifiedBranch } from '../../api/gen2ManagedFork'
import { SectionCard } from '../../components/RunScopedUi'

function triggerBrowserSave(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob)
  try {
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    document.body.appendChild(link)
    link.click()
    link.remove()
  } finally {
    URL.revokeObjectURL(url)
  }
}

async function waitForExportJob(
  initial: ArchiveJobSnapshot,
  signal: AbortSignal,
  onUpdate: (job: ArchiveJobSnapshot) => void,
): Promise<ArchiveJobSnapshot> {
  let current = initial
  onUpdate(current)
  while (current.status === 'queued' || current.status === 'running') {
    if (signal.aborted) throw new Error('Operation cancelled')
    await new Promise(resolve => window.setTimeout(resolve, 150))
    current = await pollArchiveJob(current.job_id, signal)
    onUpdate(current)
  }
  return current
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

export function ManagedPortableExport({
  runId,
  currentBranchId,
  primaryBranchId,
  branches,
  isManual,
  capability,
  cs,
}: Props): JSX.Element {
  const [mode, setMode] = useState<ExportMode>('full_run')
  const [selectedBranches, setSelectedBranches] = useState<string[]>([currentBranchId])
  const [compactBranch, setCompactBranch] = useState<string>(currentBranchId)
  const [preview, setPreview] = useState<ArchiveExportPreview>()
  const [job, setJob] = useState<ArchiveJobSnapshot>()
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<string>()
  const [error, setError] = useState<string>()
  const abortRef = useRef<AbortController | null>(null)
  const activeJobIdRef = useRef<string | null>(null)

  const branchOptions: VerifiedBranch[] = branches.length
    ? branches
    : [{
        branch_id: primaryBranchId,
        display_name: 'Timeline 1',
        parent_branch_id: null,
        from_revision_id: null,
        saved_head_revision_id: '',
      }]

  useEffect(() => () => {
    abortRef.current?.abort()
    if (activeJobIdRef.current) void cancelArchiveJob(activeJobIdRef.current).catch(() => {})
  }, [])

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

  async function handleCancel() {
    abortRef.current?.abort()
    abortRef.current = null
    if (activeJobIdRef.current) {
      const id = activeJobIdRef.current
      activeJobIdRef.current = null
      try {
        setJob(await cancelArchiveJob(id))
      } catch {
        /* best-effort cancel */
      }
    }
    setBusy(false)
    setNotice(cs ? 'Exportní operace byla bezpečně zrušena.' : 'Export operation was safely cancelled.')
  }

  async function handlePreview() {
    if (busy) return
    const controller = new AbortController()
    abortRef.current = controller
    setBusy(true)
    setError(undefined)
    setNotice(undefined)
    try {
      const payload = {
        run_id: runId,
        mode,
        ...(mode === 'custom_branches' ? { selected_branch_ids: selectedBranches } : {}),
        ...(mode === 'compact_snapshot' ? { branch_id: compactBranch } : {}),
      }
      const result = await previewManagedArchiveExport(payload, controller.signal)
      if (!controller.signal.aborted) setPreview(result)
    } catch (reason) {
      if (!controller.signal.aborted) {
        setError(reason instanceof Error ? reason.message : String(reason))
      }
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null
        setBusy(false)
      }
    }
  }

  async function handleExportSave() {
    if (!preview || busy) return
    const controller = new AbortController()
    abortRef.current = controller
    setBusy(true)
    setError(undefined)
    setNotice(undefined)
    const requestPayload = {
      run_id: runId,
      mode,
      ...(mode === 'custom_branches' ? { selected_branch_ids: selectedBranches } : {}),
      ...(mode === 'compact_snapshot' ? { branch_id: compactBranch } : {}),
      expected_branch_heads: preview.expected_branch_heads,
      expected_archive_digest: preview.archive_digest,
    }
    try {
      if (capability.jobs) {
        const started = await startManagedExportJob(requestPayload, controller.signal)
        activeJobIdRef.current = started.job_id
        const finalJob = await waitForExportJob(started, controller.signal, setJob)
        activeJobIdRef.current = null
        if (finalJob.status === 'cancelled') {
          setNotice(cs ? 'Exportní operace byla zrušena.' : 'Export operation was cancelled.')
          return
        }
        if (finalJob.status !== 'completed') {
          throw new Error(finalJob.error?.message || 'Export job failed')
        }
        const saved = await downloadArchiveJobFile(
          finalJob.job_id,
          finalJob.download_filename ?? 'gen2-career.sqg2',
          controller.signal,
        )
        triggerBrowserSave(saved.blob, saved.filename)
        setNotice(
          cs
            ? `Archiv byl uložen (${saved.filename}, ${formatArchiveBytes(saved.blob.size)}).`
            : `Archive saved (${saved.filename}, ${formatArchiveBytes(saved.blob.size)}).`,
        )
      } else {
        const saved = await downloadManagedArchiveExport(requestPayload, controller.signal)
        triggerBrowserSave(saved.blob, saved.filename)
        setNotice(
          cs
            ? `Archiv byl uložen (${saved.filename}, ${formatArchiveBytes(saved.blob.size)}).`
            : `Archive saved (${saved.filename}, ${formatArchiveBytes(saved.blob.size)}).`,
        )
      }
    } catch (reason) {
      if (!controller.signal.aborted) {
        setError(reason instanceof Error ? reason.message : String(reason))
      }
    } finally {
      activeJobIdRef.current = null
      if (abortRef.current === controller) {
        abortRef.current = null
        setBusy(false)
      }
    }
  }

  const compactBlocked = isManual || !capability.compact_snapshot
  const canPreview =
    !busy
    && !(mode === 'custom_branches' && selectedBranches.length === 0)
    && !(mode === 'compact_snapshot' && compactBlocked)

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
          <button type="button" disabled={busy} onClick={() => { void handleExportSave() }}>
            {cs ? 'Exportovat a uložit soubor' : 'Export and save file'}
          </button>
        )}{' '}
        {busy && (
          <button
            type="button"
            disabled={Boolean(job && (job.commit_entered || job.cancellable === false))}
            onClick={() => { void handleCancel() }}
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
