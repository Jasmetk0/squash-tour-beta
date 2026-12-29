import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { cancelArchiveJob, pollArchiveJob, previewManagedArchiveExport, previewManagedArchiveImport } from '../../api/gen2ManagedArchives'
import { LanguageProvider } from '../../i18n/LanguageContext'
import { ManagedGen2CareerPage, ManagedGen2CatalogPage } from './ManagedGen2Pages'
import { ManagedPortableExport } from './ManagedPortableExport'
import { ManagedPortableImport } from './ManagedPortableImport'

const HASH_A = 'a'.repeat(64)
const HASH_B = 'b'.repeat(64)
const HASH_P = 'c'.repeat(64)

const portableCap = {
  enabled: true,
  manual_history: true,
  profiles: [{ id: 'manual-v1', kind: 'manual', label: 'Empty native career' }],
  portable_archives: {
    full_run: true,
    custom_branches: true,
    compact_snapshot: true,
    independent_copy: true,
    streaming: true,
    jobs: true,
  },
}

const importedTourRun = {
  run_id: 'run-copy-111',
  branch_id: 'branch-main',
  display_name: 'Imported Copy Tour',
  profile_id: 'imported-native-v1',
  status: 'ready',
}

function importCommandId(url: string): string {
  const id = new URL(url, 'http://localhost').searchParams.get('command_id')
  if (!id) throw new Error('Missing import command ID')
  return id
}

function json(value: unknown, status = 200) {
  return new Response(JSON.stringify(value), { status, headers: { 'Content-Type': 'application/json' } })
}

function renderRoute(element: JSX.Element, path = '/admin/gen2') {
  return render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[path]}>
        <LanguageProvider>
          <Routes>
            <Route path="/admin/gen2/:nativeRunId/:nativeBranchId" element={element} />
            <Route path="*" element={element} />
          </Routes>
        </LanguageProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

const exportReview = {
  run_id: importedTourRun.run_id, primary_branch_id: 'branch-main', display_name: 'Saved Tour',
  format: 'gen2_l5_full_archive.v1', scope: 'full_saved_run', archive_digest: HASH_A, archive_size_bytes: 4,
  branches: [{
    branch_id: 'branch-main', display_name: 'Timeline 1', role: 'included', revision_count: 1,
    head_revision_id: 'rev-1', head_root: HASH_B,
  }],
  expected_branch_heads: { 'branch-main': ['rev-1', HASH_B] },
  omitted_branch_ids: [], omitted_areas: [], revision_count: 1, blob_count: 1,
}

const importReview = {
  ...exportReview, archive_size_bytes: 7, mode: 'new', target_display_name: exportReview.display_name,
  preview_fingerprint: HASH_P, conflicts: [], can_import: true, same_run_diff: null,
}

const replaceDiff = {
  run_id: importReview.run_id, local_display_name: 'Local', overall_relation: 'identical', branches: [],
  local_has_unsaved_draft: false,
  available_resolutions: {
    replace_existing: { supported: true, requires_safety_backup: true, blocked_by_unsaved_draft: false },
    independent_copy: { supported: true },
  },
}

function exportJob(status: string) {
  return {
    job_id: 'export-late', kind: 'export', status, stage: status, progress: { percent: 0 },
    result: status === 'completed' ? exportReview : null, download_ready: status === 'completed',
  }
}

function exportPanel(
  jobs = true, runId = importedTourRun.run_id,
  modes: Partial<typeof portableCap.portable_archives> = {}, isManual = false,
) {
  return (
    <ManagedPortableExport runId={runId} currentBranchId="branch-main" primaryBranchId="branch-main"
      branches={[]} isManual={isManual} capability={{ ...portableCap.portable_archives, jobs, ...modes }} cs={false} />
  )
}

async function beginExport(jobs = true) {
  const panel = render(exportPanel(jobs))
  const user = userEvent.setup()
  await user.click(screen.getByRole('button', { name: 'Preview export' }))
  await user.click(await screen.findByRole('button', { name: 'Export and save file' }))
  return { user, ...panel }
}

function delayedReply() {
  let reply!: (result: Response) => void
  const pending = new Promise<Response>(resolve => { reply = resolve })
  return { pending, reply }
}

const validating = {
  job_id: 'archjob-validate', kind: 'import_preview', status: 'running', stage: 'checking',
  cancellable: true, commit_entered: false, progress: { percent: 35 },
}

function validated(result: unknown) {
  return json({ ...validating, result, status: 'completed', stage: 'completed',
    cancellable: false, progress: { percent: 100 } }, 202)
}

async function beginValidation() {
  const onImported = vi.fn()
  const view = renderRoute(
    <ManagedPortableImport cs={false} capability={portableCap.portable_archives} onImported={onImported} />,
  )
  const user = userEvent.setup()
  await user.upload(screen.getByLabelText('Archive file (.sqg2)'), new File(['archive'], 'validate.sqg2'))
  await user.click(screen.getByRole('button', { name: 'Validate archive' }))
  return { user, onImported, ...view }
}

async function cancelBeforeJobId(pollJobId = 'archjob-late') {
  let reply!: (response: Response) => void
  const pending = new Promise<Response>(resolve => { reply = resolve })
  const onImported = vi.fn()
  const cancel = vi.fn()
  const request: { signal?: AbortSignal | null; commandId?: string } = {}
  const cancelled = { job_id: 'archjob-late', kind: 'import_confirm', status: 'cancelled', stage: 'cancelled', progress: { percent: 0 } }
  vi.stubGlobal('fetch', vi.fn((url: string, init?: RequestInit) => {
    if (url.includes('/jobs/import/preview?')) return validated({
      ...importReview, display_name: 'Delayed', target_display_name: 'Delayed',
    })
    if (url.includes('/jobs/import/confirm?')) {
      request.signal = init?.signal
      request.commandId = importCommandId(url)
      return pending
    }
    if (url.endsWith('/cancel')) {
      cancel(url)
      return json(cancelled)
    }
    if (url.endsWith('/jobs/archjob-late')) return json({ ...cancelled, job_id: pollJobId })
    throw new Error('Unexpected URL ' + url)
  }))
  const { unmount } = renderRoute(
    <ManagedPortableImport cs={false} capability={portableCap.portable_archives} onImported={onImported} />,
  )
  const user = userEvent.setup()
  await user.upload(screen.getByLabelText('Archive file (.sqg2)'), new File(['archive'], 'late.sqg2'))
  await user.click(screen.getByRole('button', { name: 'Validate archive' }))
  const confirm = await screen.findByRole('button', { name: 'Confirm career import' })
  await user.click(confirm)
  await user.click(screen.getByRole('button', { name: 'Cancel operation' }))
  expect(confirm).toBeDisabled()
  expect(screen.queryByText('Import was safely cancelled.')).not.toBeInTheDocument()
  expect(cancel).not.toHaveBeenCalled()
  return { reply, onImported, cancel, unmount, request }
}

describe('Gen II Admin Portable Career Export & Import UI', () => {
  beforeEach(() => {
    localStorage.clear()
    sessionStorage.clear()
    localStorage.setItem('squash-engine-language-v1', 'en')
    URL.createObjectURL = vi.fn(() => 'blob:mock-archive')
    URL.revokeObjectURL = vi.fn()
  })

  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
  })

  it.each(['cancelled', 'completed'])('waits for terminal export status %s after a late ID', async terminal => {
    const { pending, reply } = delayedReply()
    const cancel = vi.fn()
    const download = vi.fn()
    vi.stubGlobal('fetch', vi.fn((url: string) => {
      if (url.endsWith('/export/preview')) return json(exportReview)
      if (url.endsWith('/jobs/export')) return pending
      if (url.endsWith('/jobs/export-late/cancel')) {
        cancel()
        if (terminal === 'completed') throw new Error('Cancel response lost')
        return json(exportJob('running'))
      }
      if (url.endsWith('/jobs/export-late')) return json(exportJob(terminal))
      if (url.endsWith('/download')) download()
      throw new Error('Unexpected URL ' + url)
    }))
    const { user } = await beginExport()
    const button = screen.getByRole('button', { name: 'Cancel operation' })
    await user.click(button)
    expect(button).toBeDisabled()
    expect(screen.queryByText('Export operation was cancelled.')).not.toBeInTheDocument()
    expect(cancel).not.toHaveBeenCalled()
    reply(json(exportJob('queued'), 202))
    const message = terminal === 'cancelled' ? 'Export operation was cancelled.' : 'Export completed on the server. Download skipped.'
    expect(await screen.findByText(message)).toBeInTheDocument()
    expect(cancel).toHaveBeenCalledTimes(1)
    expect(download).not.toHaveBeenCalled()
    expect(URL.createObjectURL).not.toHaveBeenCalled()
    expect(screen.getByRole('button', { name: 'Export and save file' })).toBeEnabled()
  })

  it.each(['wrong ID', 'transport failure'])('releases only the original export after polling fails with %s', async fault => {
    const cancel = vi.fn()
    vi.stubGlobal('fetch', vi.fn((url: string) => {
      if (url.endsWith('/export/preview')) return json(exportReview)
      if (url.endsWith('/jobs/export')) return json(exportJob('running'), 202)
      if (url.endsWith('/jobs/export-late')) {
        if (fault === 'transport failure') throw new Error('Status unavailable')
        return json({ ...exportJob('completed'), job_id: 'another-job' })
      }
      if (url.endsWith('/cancel')) {
        cancel(url)
        return json(exportJob('cancelled'))
      }
      throw new Error('Unexpected URL ' + url)
    }))
    await beginExport()
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent(fault === 'wrong ID' ? 'does not match' : 'Status unavailable')
    expect(cancel).toHaveBeenCalledTimes(1)
    expect(cancel).toHaveBeenCalledWith(expect.stringMatching(/\/jobs\/export-late\/cancel$/))
    expect(URL.createObjectURL).not.toHaveBeenCalled()
  })

  it('cancels the late export ID exactly once when moving to another career', async () => {
    const { pending, reply } = delayedReply()
    const cancel = vi.fn()
    vi.stubGlobal('fetch', vi.fn((url: string) => {
      if (url.endsWith('/export/preview')) return json(exportReview)
      if (url.endsWith('/jobs/export')) return pending
      if (url.endsWith('/jobs/export-late/cancel')) {
        cancel()
        return json(exportJob('cancelled'))
      }
      throw new Error('Unexpected URL ' + url)
    }))
    const { rerender } = await beginExport()
    rerender(exportPanel(true, 'another-career'))
    reply(json(exportJob('running'), 202))
    await waitFor(() => expect(cancel).toHaveBeenCalledTimes(1))
    expect(screen.queryByRole('button', { name: 'Export and save file' })).not.toBeInTheDocument()
    expect(URL.createObjectURL).not.toHaveBeenCalled()
  })

  it.each([true, false])('discards late download bytes after local cancellation with jobs=%s', async jobs => {
    const { pending, reply } = delayedReply()
    const started = vi.fn()
    vi.stubGlobal('fetch', vi.fn((url: string) => {
      if (url.endsWith('/export/preview')) return json(exportReview)
      if (url.endsWith('/jobs/export')) return json(exportJob('completed'), 202)
      if (url.endsWith('/download') || url.endsWith('/archives/export')) {
        started()
        return pending
      }
      throw new Error('Unexpected URL ' + url)
    }))
    const { user } = await beginExport(jobs)
    await waitFor(() => expect(started).toHaveBeenCalledTimes(1))
    await user.click(screen.getByRole('button', { name: 'Cancel operation' }))
    expect(screen.getByText('Local operation stopped.')).toBeInTheDocument()
    reply(new Response(new Uint8Array(4)))
    await user.click(screen.getByRole('button', { name: 'Preview export' }))
    expect(await screen.findByRole('button', { name: 'Export and save file' })).toBeEnabled()
    expect(URL.createObjectURL).not.toHaveBeenCalled()
  })

  it.each([true, false])('blocks partial archive bytes with jobs=%s', async jobs => {
    vi.stubGlobal('fetch', vi.fn((url: string) => {
      if (url.endsWith('/export/preview')) return json(exportReview)
      if (url.endsWith('/jobs/export')) return json(exportJob('completed'), 202)
      return new Response(new Uint8Array(3))
    }))
    await beginExport(jobs)
    expect(await screen.findByRole('alert')).toHaveTextContent('Archive download size differs from preview')
    expect(URL.createObjectURL).not.toHaveBeenCalled()
  })

  it.each([{ archive_digest: HASH_B }, { run_id: 'another-career' }, { archive_size_bytes: 8 }])(
    'blocks an export receipt inconsistent with the preview %j', async changes => {
      const download = vi.fn()
      vi.stubGlobal('fetch', vi.fn((url: string) => {
        if (url.endsWith('/export/preview')) return json(exportReview)
        if (url.endsWith('/jobs/export')) {
          return json({ ...exportJob('completed'), result: { ...exportReview, ...changes } }, 202)
        }
        download()
        throw new Error('Unexpected URL ' + url)
      }))
      await beginExport()
      expect(await screen.findByRole('alert')).toHaveTextContent('Export job does not match the reviewed archive')
      expect(download).not.toHaveBeenCalled()
    },
  )

  it.each([
    { run_id: 'another-career' }, { scope: 'custom_saved_branches' },
    { primary_branch_id: 'missing' }, { omitted_branch_ids: ['fork-alt'] },
    { expected_branch_heads: { 'branch-main': ['rev-2', HASH_B] } },
    { branches: [...exportReview.branches, ...exportReview.branches] },
  ])('refuses an unrelated or inconsistent preview %j', async changes => {
    vi.stubGlobal('fetch', vi.fn(() => json({ ...exportReview, ...changes })))
    render(exportPanel())
    await userEvent.setup().click(screen.getByRole('button', { name: 'Preview export' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Export preview does not match')
    expect(screen.queryByRole('button', { name: 'Export and save file' })).not.toBeInTheDocument()
  })

  it.each([
    { mode: 'custom_branches', selection: { selected_branch_ids: ['branch-main'] } },
    { mode: 'compact_snapshot', selection: { branch_id: 'branch-main' } },
  ])('submits the only advertised export scope $mode', async ({ mode, selection }) => {
    const requests: unknown[] = []
    vi.stubGlobal('fetch', vi.fn((_url: string, init?: RequestInit) => {
      requests.push(JSON.parse(String(init?.body)))
      return json(exportReview)
    }))
    render(exportPanel(true, importedTourRun.run_id, {
      full_run: false, custom_branches: mode === 'custom_branches', compact_snapshot: mode === 'compact_snapshot',
    }))
    expect(screen.getByRole('combobox', { name: 'Export scope' })).toHaveValue(mode)
    await userEvent.setup().click(screen.getByRole('button', { name: 'Preview export' }))
    expect(requests).toEqual([{ run_id: importedTourRun.run_id, mode, ...selection }])
    expect(await screen.findByRole('alert')).toHaveTextContent('Export preview does not match')
  })

  it('shows the active fork while its directory is loading', () => {
    render(
      <ManagedPortableExport runId={importedTourRun.run_id} currentBranchId="fork-alt" primaryBranchId="branch-main"
        branches={[]} isManual={false} capability={{ ...portableCap.portable_archives, full_run: false }} cs={false} />,
    )
    expect(screen.getByRole('checkbox', { name: /fork-alt/ })).toBeChecked()
    expect(screen.queryByRole('checkbox', { name: /branch-main/ })).not.toBeInTheDocument()
  })

  it('keeps a removed branch visible until the user drops it from the export', async () => {
    const main = {
      branch_id: 'branch-main', display_name: 'Main', saved_head_revision_id: 'rev-1',
      parent_branch_id: null, from_revision_id: null,
    }
    const fork = { ...main, branch_id: 'fork-alt', display_name: 'Fork' }
    const panelFor = (withFork: boolean) => (
      <ManagedPortableExport runId={importedTourRun.run_id} currentBranchId="branch-main" primaryBranchId="branch-main"
        branches={withFork ? [main, fork] : [main]} isManual={false}
        capability={{ ...portableCap.portable_archives, full_run: false }} cs={false} />
    )
    const panel = render(panelFor(true))
    const user = userEvent.setup()
    await user.click(screen.getByRole('checkbox', { name: /fork-alt/ }))
    panel.rerender(panelFor(false))
    const missing = screen.getByRole('checkbox', { name: /Unavailable branch.*fork-alt/ })
    expect(missing).toBeChecked()
    expect(screen.getByRole('button', { name: 'Preview export' })).toBeDisabled()
    await user.click(missing)
    expect(screen.getByRole('checkbox', { name: /branch-main/ })).toBeChecked()
    expect(screen.getByRole('button', { name: 'Preview export' })).toBeEnabled()
    expect(screen.queryByRole('checkbox', { name: /fork-alt/ })).not.toBeInTheDocument()
  })

  it('discards a full preview when export permissions change and blocks manual compact-only export', async () => {
    const request = vi.fn(() => json(exportReview))
    vi.stubGlobal('fetch', request)
    const panel = render(exportPanel())
    await userEvent.setup().click(screen.getByRole('button', { name: 'Preview export' }))
    expect(await screen.findByRole('button', { name: 'Export and save file' })).toBeEnabled()
    panel.rerender(exportPanel(true, importedTourRun.run_id, { full_run: false }))
    expect(screen.queryByRole('button', { name: 'Export and save file' })).not.toBeInTheDocument()
    expect(screen.getByRole('combobox', { name: 'Export scope' })).toHaveValue('custom_branches')
    panel.rerender(exportPanel(true, importedTourRun.run_id, { full_run: false, custom_branches: false }, true))
    expect(screen.queryByRole('button', { name: 'Preview export' })).not.toBeInTheDocument()
    expect(screen.getByText('No export scope is available for this career.')).toBeInTheDocument()
    expect(request).toHaveBeenCalledTimes(1)
  })

  it('accepts a required dependency without treating it as a selected branch', async () => {
    const fork = { ...exportReview.branches[0], branch_id: 'fork-alt', role: 'selected' }
    const custom = {
      ...exportReview, format: 'gen2_l5_custom_archive.v1', scope: 'custom_saved_branches',
      branches: [{ ...exportReview.branches[0], role: 'dependency' }, fork],
      expected_branch_heads: { ...exportReview.expected_branch_heads, 'fork-alt': ['rev-1', HASH_B] },
    }
    vi.stubGlobal('fetch', vi.fn(() => json(custom)))
    const selection = { mode: 'custom_branches' as const, run_id: exportReview.run_id }
    await expect(previewManagedArchiveExport({ ...selection, selected_branch_ids: ['fork-alt'] })).resolves.toEqual(custom)
    await expect(previewManagedArchiveExport({ ...selection, selected_branch_ids: ['branch-main'] }))
      .rejects.toThrow('Export preview does not match')
  })

  it('supports the implicit primary snapshot but rejects a different explicit target', async () => {
    const compact = {
      ...exportReview, format: 'gen2_l5_compact_snapshot.v1', scope: 'compact_saved_branch_snapshot',
      branches: [{ ...exportReview.branches[0], role: 'selected' }],
    }
    vi.stubGlobal('fetch', vi.fn(() => json(compact)))
    const selection = { mode: 'compact_snapshot' as const, run_id: exportReview.run_id }
    await expect(previewManagedArchiveExport(selection)).resolves.toEqual(compact)
    await expect(previewManagedArchiveExport({ ...selection, branch_id: 'fork-alt' }))
      .rejects.toThrow('Export preview does not match')
  })

  it.each([true, false])('reuses the reviewed command after a lost reply with jobs=%s', async jobs => {
    const ids: string[] = []
    const onImported = vi.fn()
    vi.stubGlobal('fetch', vi.fn((url: string) => {
      if (url.includes('/import/preview?')) {
        expect(url.includes('/jobs/import/preview?')).toBe(jobs)
        const review = { ...importReview, ...importedTourRun, target_display_name: importedTourRun.display_name }
        return jobs ? validated(review) : json(review)
      }
      if (!url.includes('/import/confirm?')) throw new Error('Unexpected URL ' + url)
      const id = importCommandId(url)
      ids.push(id)
      if (ids.length < 3) return Promise.reject(new TypeError('Lost confirmation response'))
      const result = {
        ...importedTourRun, command_id: id, mode: 'new', preview_fingerprint: HASH_P, archive_digest: HASH_A,
        sporting_run_id: importedTourRun.run_id, restored_branch_ids: [importedTourRun.branch_id], revision_count: 1,
      }
      return jobs ? json({
        job_id: 'retried', kind: 'import_confirm', status: 'completed', result,
        stage: 'completed', progress: { percent: 100 },
      }, 202) : json(result)
    }))
    renderRoute(
      <ManagedPortableImport cs={false} capability={{ ...portableCap.portable_archives, jobs }} onImported={onImported} />,
    )
    const user = userEvent.setup()
    await user.upload(screen.getByLabelText('Archive file (.sqg2)'), new File(['archive'], 'retry.sqg2'))
    const validate = screen.getByRole('button', { name: 'Validate archive' })
    await user.click(validate)
    for (let attempt = 0; attempt < 2; attempt++) {
      await user.click(await screen.findByRole('button', { name: 'Confirm career import' }))
      expect(await screen.findByRole('alert')).toHaveTextContent('Lost confirmation response')
      expect(onImported).not.toHaveBeenCalled()
    }
    expect(ids).toHaveLength(2)
    expect(ids[1]).toBe(ids[0])
    await user.click(validate)
    await user.click(await screen.findByRole('button', { name: 'Confirm career import' }))
    await waitFor(() => expect(onImported).toHaveBeenCalledTimes(1))
    expect(ids).toHaveLength(3)
    expect(ids[2]).not.toBe(ids[0])
  })

  it('does not claim that cancelling a retry undid an earlier unacknowledged import', async () => {
    const ids: string[] = []
    vi.stubGlobal('fetch', vi.fn((url: string) => {
      if (url.includes('/jobs/import/preview?')) return validated(importReview)
      ids.push(importCommandId(url))
      if (ids.length === 1) throw new Error('Lost confirmation response')
      return json({ ...validating, kind: 'import_confirm', status: 'cancelled', cancellable: false }, 202)
    }))
    const { user, onImported } = await beginValidation()
    const button = await screen.findByRole('button', { name: 'Confirm career import' })
    await user.click(button)
    expect(await screen.findByRole('alert')).toHaveTextContent('Lost confirmation response')
    await user.click(button)
    await screen.findByText(/Only this retry was cancelled/)
    expect(ids).toEqual([expect.any(String),ids[0]])
    expect(screen.queryByText('Import was safely cancelled.')).not.toBeInTheDocument()
    expect(onImported).not.toHaveBeenCalled()
  })

  it('waits for the import job ID and confirmed cancellation before allowing a retry', async () => {
    const { reply, onImported, cancel } = await cancelBeforeJobId()
    reply(json({ job_id: 'archjob-late', kind: 'import_confirm', status: 'queued', stage: 'queued', progress: { percent: 0 } }, 202))
    expect(await screen.findByText('Import was safely cancelled.')).toBeInTheDocument()
    expect(cancel).toHaveBeenCalledTimes(1)
    expect(cancel).toHaveBeenCalledWith(expect.stringMatching(/\/jobs\/archjob-late\/cancel$/))
    expect(onImported).not.toHaveBeenCalled()
    expect(screen.getByRole('button', { name: 'Confirm career import' })).toBeEnabled()
  })

  it('keeps the delayed import ID observable after leaving the page to cancel it', async () => {
    const { reply, onImported, cancel, unmount, request } = await cancelBeforeJobId()
    unmount()
    expect(request.signal?.aborted).not.toBe(true)
    reply(json({ job_id: 'archjob-late', kind: 'import_confirm', status: 'queued', stage: 'queued', progress: { percent: 0 } }, 202))
    await waitFor(() => expect(cancel).toHaveBeenCalledTimes(1))
    expect(cancel).toHaveBeenCalledWith(expect.stringMatching(/\/jobs\/archjob-late\/cancel$/))
    expect(onImported).not.toHaveBeenCalled()
  })

  it('honors completion if publication won the race with a pending cancellation', async () => {
    const { reply, onImported, cancel, request } = await cancelBeforeJobId()
    reply(json({
      job_id: 'archjob-late', kind: 'import_confirm', status: 'completed', stage: 'completed', progress: { percent: 100 },
      commit_entered: true, result: {
        ...importedTourRun, mode: 'new', display_name: 'Delayed', command_id: request.commandId,
        preview_fingerprint: HASH_P, archive_digest: HASH_A, sporting_run_id: importedTourRun.run_id,
        restored_branch_ids: [importedTourRun.branch_id], revision_count: 1,
      },
    }, 202))
    await screen.findByRole('link', { name: 'Open imported career' })
    expect(cancel).not.toHaveBeenCalled()
    expect(onImported).toHaveBeenCalledTimes(1)
    expect(screen.queryByText('Import was safely cancelled.')).not.toBeInTheDocument()
  })

  it.each([
    { command_id: 'another-command' },
    { preview_fingerprint: HASH_B },
    { archive_digest: HASH_B },
    { run_id: 'another-run' },
    { sporting_run_id: 'another-owner' },
    { branch_id: 'not-restored' },
    { restored_branch_ids: ['other'] },
    { revision_count: 0 }, { revision_count: 2 }, { revision_count: undefined },
    { mode: 'replace_existing' },
    { display_name: 'Unexpected target' },
  ])('does not announce success for an unrelated receipt %j', async difference => {
    const { reply, onImported, request } = await cancelBeforeJobId()
    reply(json({
      job_id: 'archjob-late', kind: 'import_confirm', status: 'completed', stage: 'completed', progress: { percent: 100 },
      commit_entered: true, result: {
        ...importedTourRun, mode: 'new', display_name: 'Delayed', command_id: request.commandId,
        preview_fingerprint: HASH_P, archive_digest: HASH_A, sporting_run_id: importedTourRun.run_id,
        restored_branch_ids: [importedTourRun.branch_id], revision_count: 1, ...difference,
      },
    }, 202))
    expect(await screen.findByRole('alert')).toHaveTextContent('The receipt does not match')
    expect(onImported).not.toHaveBeenCalled()
    expect(screen.queryByRole('link', { name: 'Open imported career' })).not.toBeInTheDocument()
  })

  it.each([
    { job_id: 'another-task', kind: 'export' },
    { job_id: ' ', kind: 'import_confirm' },
  ])('does not cancel an invalid import acknowledgement %j', async acknowledgement => {
    const { reply, onImported, cancel } = await cancelBeforeJobId()
    reply(json({ ...acknowledgement, status: 'queued', stage: 'queued', progress: { percent: 0 } }, 202))
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid archive job acknowledgement')
    expect(cancel).not.toHaveBeenCalled()
    expect(onImported).not.toHaveBeenCalled()
  })

  it('shows validation progress and waits for the reviewed file before enabling a separate confirmation', async () => {
    const response = delayedReply()
    const request = vi.fn((url: string, init?: RequestInit) => {
      if (url.includes('/jobs/import/preview?mode=new')) {
        expect(init?.method).toBe('POST')
        return json(validating, 202)
      }
      if (url.endsWith('/jobs/archjob-validate')) return response.pending
      throw new Error('Unexpected request ' + url)
    })
    vi.stubGlobal('fetch', request)
    const { onImported } = await beginValidation()
    expect(await screen.findByRole('status')).toHaveTextContent('checking (35 %)')
    expect(screen.queryByRole('button', { name: 'Confirm career import' })).not.toBeInTheDocument()
    response.reply(validated(importReview))
    expect(await screen.findByRole('button', { name: 'Confirm career import' })).toBeEnabled()
    expect(request).toHaveBeenCalledTimes(2)
    expect(onImported).not.toHaveBeenCalled()
  })

  it.each(['cancel', 'leave', 'already completed'])('handles a late validation ID after %s', async choice => {
    const start = delayedReply()
    const cancel = vi.fn()
    const cancelled = { ...validating, status: 'cancelled', cancellable: false, stage: 'cancelled' }
    vi.stubGlobal('fetch', vi.fn((url: string) => {
      if (url.includes('/jobs/import/preview?')) return start.pending
      if (url.endsWith('/jobs/archjob-validate/cancel')) {
        cancel()
        return json(cancelled)
      }
      if (url.endsWith('/jobs/archjob-validate')) return json(cancelled)
      throw new Error('Unexpected request ' + url)
    }))
    const { user, onImported, unmount } = await beginValidation()
    if (choice === 'leave') unmount()
    else await user.click(screen.getByRole('button', { name: 'Cancel operation' }))
    expect(cancel).not.toHaveBeenCalled()
    start.reply(choice === 'already completed' ? validated(importReview) : json(validating, 202))
    if (choice !== 'already completed') await waitFor(() => expect(cancel).toHaveBeenCalledTimes(1))
    if (choice !== 'leave') {
      await waitFor(() => expect(screen.getByRole('button', { name: 'Validate archive' })).toBeEnabled())
      expect(screen.queryByRole('button', { name: 'Confirm career import' })).not.toBeInTheDocument()
      expect(screen.getByText('Archive validation discarded.')).toBeInTheDocument()
    }
    expect(onImported).not.toHaveBeenCalled()
  })

  it.each(['transport', 'foreign job'])('cancels the known preview ID after a polling error (%s)', async failure => {
    const cleanup = vi.fn()
    vi.stubGlobal('fetch', vi.fn((url: string) => {
      if (url.includes('/jobs/import/preview?')) return json(validating, 202)
      if (url.endsWith('/cancel')) {
        cleanup(url)
        return json({ ...validating, cancel_requested: true })
      }
      if (failure === 'transport') throw new Error('Offline')
      return json({ ...validating, job_id: 'other-job' })
    }))
    const { onImported } = await beginValidation()
    await screen.findByRole('alert')
    expect(cleanup).toHaveBeenCalledTimes(1)
    expect(cleanup).toHaveBeenCalledWith(expect.stringMatching(/\/jobs\/archjob-validate\/cancel$/))
    expect(screen.queryByRole('button', { name: 'Confirm career import' })).not.toBeInTheDocument()
    expect(onImported).not.toHaveBeenCalled()
  })

  it.each(['import_confirm', 'import_preview'])('a lost cancel reply permits a new request for %s', async kind => {
    const status = delayedReply()
    const active = { ...validating, kind, job_id: 'same-job' }
    const stopped = { ...active, status: 'cancelled', cancellable: false, stage: 'cancelled' }
    const cancel = vi.fn()
    vi.stubGlobal('fetch', vi.fn((url: string) => {
      if (url.includes('/jobs/import/preview?') && kind === 'import_confirm') return validated(importReview)
      if (url.includes('/jobs/import/')) return json(active, 202)
      if (url.endsWith('/jobs/same-job/cancel')) {
        cancel()
        if (cancel.mock.calls.length === 1) throw new Error('Network failed')
        return json(stopped)
      }
      if (url.endsWith('/jobs/same-job')) return status.pending
      throw new Error('Unexpected request ' + url)
    }))
    const { user, onImported } = await beginValidation()
    if (kind === 'import_confirm') await user.click(await screen.findByRole('button', { name: 'Confirm career import' }))
    const button = await screen.findByRole('button', { name: 'Cancel operation' })
    await user.click(button)
    await screen.findByText(/Cancellation could not be confirmed/)
    expect(button).toBeEnabled()
    await user.click(button)
    expect(cancel).toHaveBeenCalledTimes(2)
    status.reply(kind === 'import_confirm' ? json(stopped) : json({
      ...active, result: importReview, status: 'completed', cancellable: false, progress: { percent: 100 },
    }))
    await screen.findByText(kind === 'import_confirm' ? 'Import was safely cancelled.' : 'Archive validation discarded.')
    if (kind === 'import_preview') expect(screen.queryByRole('button', {name:'Confirm career import'})).not.toBeInTheDocument()
    expect(onImported).not.toHaveBeenCalled()
  })

  it.each(['cancelled', 'completed'])('discards a cancelled review when the server has %s', async status => {
    const request = delayedReply()
    const cancel = vi.fn()
    vi.stubGlobal('fetch', vi.fn((url: string) => {
      if (url.includes('/jobs/import/preview?')) return json(validating, 202)
      if (url.endsWith('/jobs/archjob-validate/cancel')) {
        cancel()
        return status === 'completed'
          ? json({ code: 'cancel_already_completed', message: 'Already completed' }, 409)
          : json({ ...validating, cancel_requested: true })
      }
      if (url.endsWith('/jobs/archjob-validate')) return request.pending
      throw new Error('Unexpected request ' + url)
    }))
    const { user, onImported } = await beginValidation()
    await user.click(await screen.findByRole('button', { name: 'Cancel operation' }))
    expect(cancel).toHaveBeenCalledTimes(1)
    request.reply(status === 'completed' ? validated(importReview) : json({ ...validating, status }))
    expect(await screen.findByText('Archive validation discarded.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Confirm career import' })).not.toBeInTheDocument()
    expect(onImported).not.toHaveBeenCalled()
  })

  it.each([
    { kind: 'import_confirm' }, { job_id: 'other' }, { commit_entered: true },
    { result: null }, { result: { ...importReview, target_display_name: 'Other' } },
    { status: 'failed', error: { message: 'Invalid payload' } },
  ])('cannot confirm an invalid validation result %j', async changes => {
    const invalid = { ...validating, status: 'completed', result: importReview, ...changes }
    vi.stubGlobal('fetch', vi.fn((url: string) => {
      if (url.includes('/jobs/import/preview?')) return json(validating, 202)
      if (url.endsWith('/jobs/archjob-validate')) return json(invalid)
      throw new Error('Unexpected request ' + url)
    }))
    const { onImported } = await beginValidation()
    expect(await screen.findByRole('alert')).toHaveTextContent(/Archive job response|Invalid import preview|Invalid payload/)
    expect(screen.queryByRole('button', { name: 'Confirm career import' })).not.toBeInTheDocument()
    expect(onImported).not.toHaveBeenCalled()
  })

  it('never enables confirmation when the server previews a different import mode', async () => {
    const onImported = vi.fn()
    vi.stubGlobal('fetch', vi.fn(() => validated({
      ...importReview, mode: 'replace_existing', target_display_name: 'Unexpected mode', same_run_diff: replaceDiff,
    })))
    renderRoute(
      <ManagedPortableImport cs={false} capability={portableCap.portable_archives} onImported={onImported} />,
    )
    const user = userEvent.setup()
    await user.upload(screen.getByLabelText('Archive file (.sqg2)'), new File(['archive'], 'wrong-mode.sqg2'))
    await user.click(screen.getByRole('button', { name: 'Validate archive' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid import preview response')
    expect(screen.queryByRole('button', { name: 'Confirm career import' })).not.toBeInTheDocument()
    expect(onImported).not.toHaveBeenCalled()
  })

  it.each([
    { target_display_name: 'Unexpected target' },
    { can_import: 'false' }, { can_import: 1 }, { conflicts: undefined }, { conflicts: [null], can_import: false },
    { conflicts: [{ code: 'same_run_id', message: 'Already present' }] },
    { preview_fingerprint: 'short' }, { archive_digest: 'wrong' }, { branches: [null] }, { archive_size_bytes: 8 },
    { expected_branch_heads: { 'branch-main': ['unreviewed', HASH_B] } },
    { same_run_diff: { run_id: importReview.run_id, branches: [] } },
  ])('does not present malformed import data for confirmation %j', async changes => {
    const onImported = vi.fn()
    vi.stubGlobal('fetch', vi.fn(() => validated({ ...importReview, ...changes })))
    renderRoute(
      <ManagedPortableImport cs={false} capability={portableCap.portable_archives} onImported={onImported} />,
    )
    const user = userEvent.setup()
    await user.upload(screen.getByLabelText('Archive file (.sqg2)'), new File(['archive'], 'bad.sqg2'))
    await user.click(screen.getByRole('button', { name: 'Validate archive' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid import preview response')
    expect(screen.queryByRole('button', { name: 'Confirm career import' })).not.toBeInTheDocument()
    expect(onImported).not.toHaveBeenCalled()
  })

  it('requires a renamed import to retain the exact requested name', async () => {
    const file = new File(['archive'], 'restore.sqg2')
    const options = {mode: 'new' as const, targetDisplayName: '  W52 Copy  '}
    const request = vi.fn().mockResolvedValueOnce(json({...importReview, target_display_name: 'W52 Copy'}))
      .mockResolvedValueOnce(json(importReview))
    vi.stubGlobal('fetch', request)
    await expect(previewManagedArchiveImport(file, options)).resolves.toMatchObject({target_display_name: 'W52 Copy'})
    await expect(previewManagedArchiveImport(file, options)).rejects.toThrow('Invalid import preview response')
  })

  it('does not open a restored secondary Branch as the reviewed primary', async () => {
    const onImported = vi.fn()
    const fork = {...exportReview.branches[0], branch_id: 'fork-alt', head_revision_id: 'rev-2'}
    const review = {...importReview, branches: [...exportReview.branches, fork], revision_count: 2,
      expected_branch_heads: {...exportReview.expected_branch_heads, 'fork-alt': ['rev-2', HASH_B]}}
    vi.stubGlobal('fetch', vi.fn((url: string) => {
      if (url.includes('/import/preview?')) return json(review)
      return json({ ...importedTourRun, branch_id: fork.branch_id, display_name: review.display_name,
        command_id: importCommandId(url), mode: 'new', preview_fingerprint: HASH_P, archive_digest: HASH_A,
        sporting_run_id: importedTourRun.run_id, restored_branch_ids: ['branch-main', 'fork-alt'], revision_count: 2 })
    }))
    renderRoute(<ManagedPortableImport cs={false} capability={{...portableCap.portable_archives, jobs:false}}
      onImported={onImported} />)
    const user = userEvent.setup()
    await user.upload(screen.getByLabelText('Archive file (.sqg2)'), new File(['archive'], 'two.sqg2'))
    await user.click(screen.getByRole('button', {name:'Validate archive'}))
    await user.click(await screen.findByRole('button', {name:'Confirm career import'}))
    expect(await screen.findByRole('alert')).toHaveTextContent('The receipt does not match')
    expect(onImported).not.toHaveBeenCalled()
  })

  it('requires an eligible local career and safety backup to confirm replacement', async () => {
    const file = new File(['archive'], 'restore.sqg2')
    const options = { mode: 'replace_existing' as const }
    const review = { ...importReview, ...options, same_run_diff: replaceDiff }
    const resolutions = replaceDiff.available_resolutions
    const request = vi.fn().mockResolvedValueOnce(json(review))
    vi.stubGlobal('fetch', request)
    await expect(previewManagedArchiveImport(file, options)).resolves.toEqual(review)
    request.mockResolvedValueOnce(json({ ...review, same_run_diff: { ...replaceDiff, local_has_unsaved_draft: true } }))
    await expect(previewManagedArchiveImport(file, options)).rejects.toThrow('Invalid import preview response')
    for (const change of [{ supported: false }, { requires_safety_backup: false }, { blocked_by_unsaved_draft: true }]) {
      const altered = { ...resolutions, replace_existing: { ...resolutions.replace_existing, ...change } }
      const diff = { ...replaceDiff, local_has_unsaved_draft: altered.replace_existing.blocked_by_unsaved_draft,
        available_resolutions: altered }
      request.mockResolvedValueOnce(json({ ...review, same_run_diff: diff }))
      await expect(previewManagedArchiveImport(file, options)).rejects.toThrow('Invalid import preview response')
    }
  })

  it('only offers a separate copy when a local ID has another sporting owner', async () => {
    const onImported = vi.fn()
    vi.stubGlobal('fetch', vi.fn(() => validated({
      ...importReview, run_id: 'same-local-id',
      display_name: 'Archive', target_display_name: 'Archive',
      can_import: false, conflicts: [{ code: 'sporting_identity_conflict', message: 'Different owner' }],
      same_run_diff: {
        run_id: 'same-local-id', local_display_name: 'Local', overall_relation: 'diverged', branches: [],
        local_has_unsaved_draft: false,
        available_resolutions: {
          replace_existing: { supported: false, requires_safety_backup: true, blocked_by_unsaved_draft: false },
          independent_copy: { supported: true },
        },
      },
    })))
    renderRoute(
      <ManagedPortableImport cs={false} capability={portableCap.portable_archives} onImported={onImported} />,
    )
    const user = userEvent.setup()
    await user.upload(screen.getByLabelText('Archive file (.sqg2)'), new File(['archive'], 'collision.sqg2'))
    await user.click(screen.getByRole('button', { name: 'Validate archive' }))
    const replace = await screen.findByRole('button', { name: 'Prepare explicit replace of existing career' })
    expect(replace).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Prepare as independent copy' })).toBeEnabled()
    expect(screen.queryByRole('button', { name: 'Confirm career import' })).not.toBeInTheDocument()
    expect(onImported).not.toHaveBeenCalled()
  })

  it.each([
    { progress: null }, { progress: {} }, { progress: { percent: '50' } },
    { progress: { percent: -1 } }, { progress: { percent: 101 } },
    { status: 'done' }, { stage: {} }, { commit_entered: 'false' }, { job_id: 'another-id' },
  ])('rejects a malformed job update on both read and cancel %j', async changes => {
    vi.stubGlobal('fetch', vi.fn(() => json({ ...exportJob('running'), ...changes })))
    await expect(pollArchiveJob('export-late')).rejects.toThrow('Archive job response does not match')
    await expect(cancelArchiveJob('export-late')).rejects.toThrow('Archive job response does not match')
  })

  it('does not render a queued acknowledgement without progress', async () => {
    const { reply, onImported, cancel } = await cancelBeforeJobId()
    reply(json({ job_id: 'archjob-late', kind: 'import_confirm', status: 'queued', stage: 'queued' }, 202))
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid archive job acknowledgement')
    expect(cancel).not.toHaveBeenCalled()
    expect(onImported).not.toHaveBeenCalled()
  })

  it('refuses to follow a different job returned by polling', async () => {
    const { reply, onImported } = await cancelBeforeJobId('different-id')
    reply(json({ job_id: 'archjob-late', kind: 'import_confirm', status: 'running', stage: 'validating', progress: { percent: 1 } }, 202))
    expect(await screen.findByRole('alert')).toHaveTextContent('Archive job response does not match')
    expect(screen.queryByText('Import was safely cancelled.')).not.toBeInTheDocument()
    expect(onImported).not.toHaveBeenCalled()
  })

  it('does not render portable archive panels when backend does not advertise portable_archives', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string) => {
        if (url.endsWith('/capabilities')) return json({ enabled: true, profiles: portableCap.profiles })
        if (url.endsWith('/runs/pending')) return json({ pending: [] })
        if (url.endsWith('/runs')) return json({ runs: [] })
        throw new Error('Unexpected URL ' + url)
      }),
    )
    renderRoute(<ManagedGen2CatalogPage />)
    await screen.findByText('No native careers.')
    expect(screen.queryByText('Import portable career')).not.toBeInTheDocument()
  })

  it('validates an archive, displays same_run_id diff, and creates an independent copy with provenance', async () => {
    const mockFetch = vi.fn((url: string) => {
      if (url.endsWith('/capabilities')) return json(portableCap)
      if (url.endsWith('/runs/pending')) return json({ pending: [] })
      if (url.endsWith('/runs')) return json({ runs: [] })
      if (url.includes('/archives/jobs/import/preview?mode=new')) {
        return validated({
          format: 'gen2_l5_full_archive.v1',
          scope: 'full_saved_run',
          archive_digest: HASH_A,
          archive_size_bytes: 204800,
          run_id: 'run-orig',
          primary_branch_id: 'branch-main',
          display_name: 'Alpha Tour',
          payload_schema_version: 'calendar_tour_authority.v5',
          branches: [
            {
              branch_id: 'branch-main',
              display_name: 'Timeline 1',
              status: 'active',
              head_revision_id: 'rev-1',
              head_root: HASH_B,
              parent_branch_id: null,
              from_revision_id: null,
              role: 'included',
              revision_count: 5,
            },
          ],
          expected_branch_heads: { 'branch-main': ['rev-1', HASH_B] },
          omitted_branch_ids: [],
          omitted_areas: ['working_drafts'],
          revision_count: 5,
          blob_count: 42,
          compact_source: null,
          mode: 'new',
          target_display_name: 'Alpha Tour',
          suggested_display_name: 'Alpha Tour (Copy 1)',
          conflicts: [{ code: 'same_run_id', message: 'A local career with this run_id already exists' }],
          same_run_diff: {
            run_id: 'run-orig',
            local_display_name: 'Alpha Tour',
            archive_display_name: 'Alpha Tour',
            local_has_unsaved_draft: false,
            overall_relation: 'archive_ahead',
            branches: [
              {
                branch_id: 'branch-main',
                relation: 'archive_ahead',
                local: { head_revision_id: 'rev-0', revision_count: 3 },
                archive: { head_revision_id: 'rev-1', revision_count: 5 },
              },
            ],
            available_resolutions: {
              replace_existing: { supported: true, requires_safety_backup: true, blocked_by_unsaved_draft: false },
              independent_copy: { supported: true, schema_version: 'gen2_l5_independent_copy.v1' },
            },
          },
          can_import: false,
          preview_fingerprint: HASH_P,
        })
      }
      if (url.includes('/archives/jobs/import/preview?mode=independent_copy')) {
        return validated({
          format: 'gen2_l5_full_archive.v1',
          scope: 'full_saved_run',
          archive_digest: HASH_A,
          archive_size_bytes: 204800,
          run_id: 'run-orig',
          primary_branch_id: 'branch-main',
          display_name: 'Alpha Tour',
          payload_schema_version: 'calendar_tour_authority.v5',
          branches: [
            {
              branch_id: 'branch-main',
              display_name: 'Timeline 1',
              status: 'active',
              head_revision_id: 'rev-1',
              head_root: HASH_B,
              parent_branch_id: null,
              from_revision_id: null,
              role: 'included',
              revision_count: 5,
            },
          ],
          expected_branch_heads: { 'branch-main': ['rev-1', HASH_B] },
          omitted_branch_ids: [],
          omitted_areas: ['working_drafts'],
          revision_count: 5,
          blob_count: 42,
          compact_source: null,
          mode: 'independent_copy',
          target_display_name: 'Alpha Tour (Copy 1)',
          suggested_display_name: null,
          conflicts: [],
          same_run_diff: null,
          can_import: true,
          preview_fingerprint: HASH_P,
        })
      }
      if (url.includes('/archives/jobs/import/confirm')) {
        return json(
          {
            job_id: 'archjob-imp1',
            kind: 'import_confirm',
            status: 'completed',
            stage: 'completed',
            progress: { current: 1, total: 1, percent: 100 },
            result: {
              command_id: importCommandId(url),
              preview_fingerprint: HASH_P,
              mode: 'independent_copy',
              archive_digest: HASH_A,
              run_id: 'run-copy-111',
              sporting_run_id: 'run-orig',
              branch_id: 'branch-main',
              display_name: 'Alpha Tour (Copy 1)',
              restored_branch_ids: ['branch-main'],
              revision_count: 5,
              safety_backup: null,
              independent_copy_provenance: {
                schema_version: 'gen2_l5_independent_copy.v1',
                local_run_id: 'run-copy-111',
                sporting_run_id: 'run-orig',
                source_local_run_id: 'run-orig',
                source_archive_format: 'gen2_l5_full_archive.v1',
                source_archive_digest: HASH_A,
                source_primary_branch_id: 'branch-main',
                source_branch_heads: { 'branch-main': ['rev-1', HASH_B] },
                rng_identity_policy: 'preserve_sporting_run_id_no_implicit_reseed',
                history_rewrite_policy: 'immutable_historical_hashes_preserved',
              },
            },
            error: null,
            download_ready: false,
            download_filename: null,
          },
          202,
        )
      }
      throw new Error('Unexpected URL ' + url)
    })
    vi.stubGlobal('fetch', mockFetch)

    renderRoute(<ManagedGen2CatalogPage />)
    const user = userEvent.setup()
    const fileInput = await screen.findByLabelText('Archive file (.sqg2)')
    await user.upload(fileInput, new File([new Uint8Array(204800)], 'alpha.sqg2'))
    await user.click(screen.getByRole('button', { name: 'Validate archive' }))

    expect(await screen.findByText(/same_run_id/)).toBeInTheDocument()
    expect(screen.getAllByText('archive_ahead').length).toBeGreaterThanOrEqual(2)

    await user.click(screen.getByRole('button', { name: 'Prepare as independent copy' }))
    const confirmBtn = await screen.findByRole('button', { name: 'Confirm independent copy' })
    expect(confirmBtn).toBeEnabled()
    await user.click(confirmBtn)

    expect(await screen.findByRole('link', { name: 'Open imported career' })).toHaveAttribute(
      'href',
      '/admin/gen2/run-copy-111/branch-main',
    )
    expect(screen.getByText('run-copy-111')).toBeInTheDocument()
    expect(screen.getByText('run-orig')).toBeInTheDocument()
  })

  it('opens an imported native Tour career, previews Custom/Compact export, and saves via export job', async () => {
    const mockFetch = vi.fn((url: string, init?: RequestInit) => {
      if (url.endsWith('/capabilities')) return json(portableCap)
      if (url.endsWith('/runs')) return json({ runs: [importedTourRun] })
      if (url.endsWith('/runs/run-copy-111/branches')) {
        return json({
          run_id: 'run-copy-111',
          primary_branch_id: 'branch-main',
          branches: [
            {
              branch_id: 'branch-main',
              display_name: 'Timeline 1',
              parent_branch_id: null,
              from_revision_id: null,
              saved_head_revision_id: 'rev-1',
            },
            {
              branch_id: 'fork-alt',
              display_name: 'Timeline 2',
              parent_branch_id: 'branch-main',
              from_revision_id: 'rev-1',
              saved_head_revision_id: 'rev-2',
            },
          ],
        })
      }
      if (url.includes('/calendar-tour')) {
        return json({
          schema_version: 'calendar_tour_inspection.v1',
          run_id: 'run-copy-111',
          branch_id: 'branch-main',
          saved_head_revision_id: 'rev-1',
          draft_version: 0,
          checkpoint_fingerprint: HASH_A,
          tour_fingerprint: HASH_B,
          saved: true,
          can_initialize: false,
          players: [],
          transition_blockers: [],
          season_transition_blockers: [],
          saved_completed_seasons: [],
          edition_evidence: {},
          state: null,
        })
      }
      if (url.endsWith('/archives/export/preview')) {
        const body = JSON.parse(String(init?.body))
        return json({
          format: body.mode === 'custom_branches' ? 'gen2_l5_custom_archive.v1' : 'gen2_l5_full_archive.v1',
          scope: body.mode === 'custom_branches' ? 'custom_saved_branches' : 'full_saved_run',
          archive_digest: HASH_A,
          archive_size_bytes: 153600,
          run_id: 'run-copy-111',
          primary_branch_id: 'branch-main',
          display_name: 'Imported Copy Tour',
          payload_schema_version: 'calendar_tour_authority.v5',
          branches: [
            {
              branch_id: 'branch-main',
              display_name: 'Timeline 1',
              status: 'active',
              head_revision_id: 'rev-1',
              head_root: HASH_B,
              parent_branch_id: null,
              from_revision_id: null,
              role: 'selected',
              revision_count: 2,
            },
            {
              branch_id: 'fork-alt',
              display_name: 'Timeline 2',
              status: 'active',
              head_revision_id: 'rev-2',
              head_root: HASH_P,
              parent_branch_id: 'branch-main',
              from_revision_id: 'rev-1',
              role: 'selected',
              revision_count: 3,
            },
          ],
          expected_branch_heads: { 'branch-main': ['rev-1', HASH_B], 'fork-alt': ['rev-2', HASH_P] },
          omitted_branch_ids: [],
          omitted_areas: ['working_drafts'],
          revision_count: 4,
          blob_count: 28,
          compact_source: null,
        })
      }
      if (url.endsWith('/archives/jobs/export')) {
        return json(
          {
            job_id: 'archjob-exp1',
            kind: 'export',
            status: 'completed',
            stage: 'completed',
            progress: { current: 28, total: 28, percent: 100 },
            result: { run_id: importedTourRun.run_id, archive_digest: HASH_A, archive_size_bytes: 153600 },
            error: null,
            download_ready: true,
            download_filename: 'gen2-custom-career-v1.sqg2',
          },
          202,
        )
      }
      if (url.endsWith('/archives/jobs/archjob-exp1/download')) {
        const archive = new Uint8Array(153600)
        archive.set([80, 75, 5, 6])
        return new Response(archive, {
          status: 200,
          headers: {
            'Content-Type': 'application/vnd.squash.gen2-archive+zip',
            'Content-Disposition': 'attachment; filename="gen2-custom-career-v1.sqg2"',
          },
        })
      }
      throw new Error('Unexpected URL ' + url)
    })
    vi.stubGlobal('fetch', mockFetch)

    renderRoute(<ManagedGen2CareerPage />, '/admin/gen2/run-copy-111/branch-main')
    const user = userEvent.setup()

    const modeSelect = await screen.findByLabelText('Export scope')
    await user.selectOptions(modeSelect, 'custom_branches')
    const forkBox = await screen.findByLabelText(/Timeline 2/)
    await user.click(forkBox)
    await user.click(screen.getByRole('button', { name: 'Preview export' }))

    expect(await screen.findByText(/150\.0 KiB/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Export and save file' }))

    await waitFor(() =>
      expect(screen.getByText(/Archive saved \(gen2-custom-career-v1\.sqg2/)).toBeInTheDocument(),
    )
  })

  it.each(['commit boundary', 'transport failure'])('still shows the receipt after cancellation hits %s', async failure => {
    let pollCount = 0
    let submittedId = ''
    const mockFetch = vi.fn((url: string) => {
      if (url.endsWith('/capabilities')) return json(portableCap)
      if (url.endsWith('/runs')) return json({ runs: [] })
      if (url.endsWith('/runs/pending')) return json({ pending: [] })
      if (url.includes('/archives/jobs/import/preview')) {
        return validated({
          format: 'gen2_l5_full_archive.v1',
          scope: 'full_saved_run',
          archive_digest: HASH_A,
          archive_size_bytes: 51200,
          run_id: 'run-tx',
          primary_branch_id: 'branch-main',
          display_name: 'Committed Tour',
          payload_schema_version: 'gen2_l5.v1',
          branches: [
            {
              branch_id: 'branch-main',
              display_name: 'Timeline 1',
              status: 'active',
              head_revision_id: 'rev-1',
              head_root: HASH_B,
              parent_branch_id: null,
              from_revision_id: null,
              role: 'included',
              revision_count: 2,
            },
          ],
          expected_branch_heads: { 'branch-main': ['rev-1', HASH_B] },
          omitted_branch_ids: [],
          omitted_areas: ['working_drafts'],
          revision_count: 2,
          blob_count: 10,
          compact_source: null,
          mode: 'new',
          target_display_name: 'Committed Tour',
          suggested_display_name: null,
          conflicts: [],
          same_run_diff: null,
          can_import: true,
          preview_fingerprint: HASH_P,
        })
      }
      if (url.includes('/archives/jobs/import/confirm')) {
        submittedId = importCommandId(url)
        return json(
          {
            job_id: 'archjob-tx1',
            kind: 'import_confirm',
            status: 'running',
            stage: 'validating',
            cancellable: true,
            commit_entered: false,
            progress: { current: 1, total: 2, percent: 50 },
            result: null,
            error: null,
            download_ready: false,
            download_filename: null,
          },
          202,
        )
      }
      if (url.endsWith('/archives/jobs/archjob-tx1/cancel')) {
        if (failure === 'transport failure') return Promise.reject(new TypeError('Connection interrupted'))
        return json(
          {
            detail: {
              code: 'cancel_past_commit_point',
              message: 'Operation has passed the commit boundary and can no longer be cancelled',
            },
          },
          409,
        )
      }
      if (url.endsWith('/archives/jobs/archjob-tx1')) {
        pollCount += 1
        if (pollCount === 1) {
          return json({
            job_id: 'archjob-tx1',
            kind: 'import_confirm',
            status: 'running',
            stage: 'committing',
            cancellable: false,
            commit_entered: true,
            progress: { current: 1, total: 1, percent: 99 },
            result: null,
            error: null,
            download_ready: false,
            download_filename: null,
          })
        }
        return json({
          job_id: 'archjob-tx1',
          kind: 'import_confirm',
          status: 'completed',
          stage: 'completed',
          cancellable: false,
          commit_entered: true,
          progress: { current: 1, total: 1, percent: 100 },
          result: {
            command_id: submittedId,
            preview_fingerprint: HASH_P,
            sporting_run_id: 'run-tx',
            mode: 'new',
            archive_digest: HASH_A,
            run_id: 'run-tx',
            branch_id: 'branch-main',
            display_name: 'Committed Tour',
            restored_branch_ids: ['branch-main'],
            revision_count: 2,
            safety_backup: null,
          },
          error: null,
          download_ready: false,
          download_filename: null,
        })
      }
      throw new Error('Unexpected URL ' + url)
    })
    vi.stubGlobal('fetch', mockFetch)

    renderRoute(<ManagedGen2CatalogPage />)
    const user = userEvent.setup()
    const fileInput = await screen.findByLabelText('Archive file (.sqg2)')
    await user.upload(fileInput, new File([new Uint8Array(51200)], 'tx.sqg2'))
    await user.click(screen.getByRole('button', { name: 'Validate archive' }))
    await user.click(await screen.findByRole('button', { name: 'Confirm career import' }))

    // The failed cancellation leaves the job live and the receipt can still arrive.
    const cancelBtn = await screen.findByRole('button', { name: 'Cancel operation' })
    await user.click(cancelBtn)

    // Must NOT mark the import cancelled; must continue polling and surface the committed career!
    expect(await screen.findByRole('link', { name: 'Open imported career' })).toHaveAttribute(
      'href',
      '/admin/gen2/run-tx/branch-main',
    )
    expect(screen.queryByText(/safely cancelled/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/waiting for the import status/i)).not.toBeInTheDocument()
  })
})
