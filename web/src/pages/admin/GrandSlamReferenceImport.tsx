import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import {
  confirmGrandSlamReference, getBranchWorkingDraft, previewGrandSlamReference,
  saveRunPackageWorkingDraft,
} from '../../api/client'
import type { GrandSlamSetup, GrandSlamSetupPreview } from '../../api/grandSlamReferenceImport'
import { validGrandSlamWeekEvents } from '../../api/atpCalendarReferencePackages'
import { GrandSlamWeekTable } from './GrandSlamWeekTable'
import { readGrandSlamSetup } from '../../api/grandSlamReferenceImport'
import { useLanguage } from '../../i18n/LanguageContext'
import { formatApiError } from '../../utils/apiErrors'

export function GrandSlamReferenceImport({ runId, branchId, revisionId }: {
  runId: string
  branchId: string
  revisionId: string
}): JSX.Element {
  const { language } = useLanguage()
  const cs = language === 'cs'
  const qc = useQueryClient()
  const [document, setDocument] = useState<GrandSlamSetup>()
  const [fileError, setFileError] = useState('')
  const [loadingFile, setLoadingFile] = useState(false)
  const [approved, setApproved] = useState(false)
  const [savedRevision, setSavedRevision] = useState('')
  const draftKey = ['package-working-draft', runId, branchId]
  const draft = useQuery({
    queryKey: draftKey,
    queryFn: () => getBranchWorkingDraft(runId, branchId),
    retry: false,
  })
  const refresh = () => Promise.all([
    qc.invalidateQueries({ queryKey: draftKey }),
    qc.invalidateQueries({ queryKey: ['run-package-state', runId, branchId] }),
    qc.invalidateQueries({ queryKey: ['run-branches', runId] }),
    qc.invalidateQueries({ queryKey: ['atp-calendar-reference-preview', runId, branchId] }),
  ])

  const preview = useMutation({
    mutationFn: async (source: GrandSlamSetup) => {
      const result = await previewGrandSlamReference(runId, branchId, source)
      if (result.run_id !== runId || result.branch_id !== branchId ||
          result.saved_head_revision_id !== revisionId ||
          result.document.package_id !== source.package_id ||
          result.document.source_version !== source.source_version ||
          result.source_reference_only !== true || !validGrandSlamWeekEvents(result.reference_windows) ||
          result.reference_window_count !== result.reference_windows.length) {
        throw new Error(cs ? 'Náhled neodpovídá vybranému zdroji nebo cíli.'
          : 'Preview does not match the selected source or target.')
      }
      return result
    },
    onError: refresh,
  })
  const confirm = useMutation({
    mutationFn: async ({ source, review }: { source: GrandSlamSetup; review: GrandSlamSetupPreview }) => {
      const commandId = `grand-slam-reference-${crypto.randomUUID()}`
      const applied = await confirmGrandSlamReference(runId, branchId, source, {
        command_id: commandId,
        expected_head_revision_id: review.saved_head_revision_id,
        expected_draft_version: review.draft_version,
        expected_state_fingerprint: review.current_state_fingerprint,
        expected_preview_fingerprint: review.preview_fingerprint,
        conflict_resolutions: {},
      })
      if (applied.command_id !== commandId || applied.state?.run_id !== runId ||
          applied.state.branch_id !== branchId || applied.draft_version < review.draft_version) {
        throw new Error(cs ? 'Potvrzení neodpovídá vybrané větvi.'
          : 'Confirmation does not match the selected Branch.')
      }
      return applied.draft_version > review.draft_version
        ? { version: applied.draft_version, head: review.saved_head_revision_id }
        : null
    },
    onSettled: async () => {
      setApproved(false)
      await refresh()
    },
  })
  const save = useMutation({
    mutationFn: async (version: number) => {
      const result = await saveRunPackageWorkingDraft(runId, branchId, version)
      if (result.run_id !== runId || result.branch_id !== branchId ||
          result.working_draft.status !== 'clean' ||
          result.working_draft.base_saved_revision_id !== result.saved_revision.revision_id) {
        throw new Error(cs ? 'Uloženou revizi se nepodařilo ověřit.'
          : 'The Saved revision could not be verified.')
      }
      return result.saved_revision.revision_id
    },
    onSuccess: async (head) => {
      setSavedRevision(head)
      setDocument(undefined)
      preview.reset()
      confirm.reset()
      await refresh()
    },
  })

  const review = preview.data
  const staged = confirm.data
  const busy = loadingFile || preview.isPending || confirm.isPending || save.isPending
  const clean = draft.isSuccess && !draft.isFetching && draft.data.status === 'clean' &&
    draft.data.base_saved_revision_id === revisionId
  const blockers = review ? [...review.conflicts, ...review.invalid, ...review.unresolved] : []
  const reviewIsCurrent = Boolean(review && draft.data &&
    review.saved_head_revision_id === revisionId &&
    review.saved_head_revision_id === draft.data.base_saved_revision_id &&
    review.draft_version === draft.data.draft_version)
  const canApprove = Boolean(document && review && reviewIsCurrent && clean && !busy && !confirm.isSuccess &&
    blockers.length === 0)
  const canSave = Boolean(staged && draft.isSuccess && !draft.isFetching && !busy &&
    draft.data.status === 'dirty' && draft.data.draft_version === staged.version &&
    draft.data.base_saved_revision_id === staged.head && staged.head === revisionId)

  async function pickFile(file?: File): Promise<void> {
    setDocument(undefined)
    setFileError('')
    setApproved(false)
    setSavedRevision('')
    preview.reset()
    confirm.reset()
    save.reset()
    if (!file) return
    setLoadingFile(true)
    try {
      const source = readGrandSlamSetup(JSON.parse(await file.text()))
      if (!source) {
        setFileError(cs ? 'Soubor musí obsahovat Grand Slam Setup s Category, Series a Calendar.'
          : 'Choose a Grand Slam Setup with Category, Series and Calendar.')
        return
      }
      setDocument(source)
    } catch {
      setFileError(cs ? 'Soubor se nepodařilo načíst jako JSON.' : 'The file could not be read as JSON.')
    } finally {
      setLoadingFile(false)
    }
  }

  return <section className="package-apply-step" aria-label={cs ? 'Import zdroje Grand Slamů' : 'Grand Slam source import'}>
    <h3>{cs ? 'Import zdroje Grand Slamů' : 'Grand Slam source import'}</h3>
    <label>{cs ? 'Soubor Grand Slam Setup (JSON)' : 'Grand Slam Setup file (JSON)'}
      <input type="file" accept=".json,application/json" disabled={busy || Boolean(staged)}
        onChange={event => {
          const file = event.currentTarget.files?.[0]
          event.currentTarget.value = ''
          void pickFile(file)
        }} />
    </label>
    {fileError && <p role="alert">{fileError}</p>}
    {document && <p><code>{document.package_id}</code> · {cs ? 'Verze' : 'Version'} {document.source_version}</p>}
    <button type="button" disabled={!document || !clean || busy || Boolean(staged)}
      onClick={() => {
        if (!document) return
        setApproved(false)
        confirm.reset()
        preview.mutate(document)
      }}>{cs ? 'Náhled importu Grand Slamů' : 'Preview Grand Slam import'}</button>
    {document && !clean && !staged && !draft.isFetching &&
      <p role="status">{cs ? 'Pro náhled je potřeba čistý Working Draft.'
        : 'A clean Working Draft is required for preview.'}</p>}
    {review && !reviewIsCurrent && !draft.isFetching && !staged && <p role="status">{cs
      ? 'Náhled zestárl. Zkontroluj aktuální větev a vytvoř nový náhled.'
      : 'The review is stale. Check the current Branch and request a new preview.'}</p>}
    {review && reviewIsCurrent && !staged && !confirm.isSuccess && <>
      <p>{cs ? 'Ověřená okna hlavní soutěže' : 'Validated main-draw windows'}: {review.reference_window_count}</p>
      <GrandSlamWeekTable events={review.reference_windows} cs={cs} />
      <p>{cs ? 'Přidávané' : 'Added'}: {review.additions.length} ·
        {' '}{cs ? 'Aktualizované' : 'Updated'}: {review.updates.length}</p>
      {[...review.additions, ...review.updates].length > 0 && <details>
        <summary>{cs ? 'Dotčené položky' : 'Changed entries'}</summary>
        <ul>{[...review.additions, ...review.updates].map(item => <li key={item}><code>{item}</code></li>)}</ul>
      </details>}
      {blockers.length > 0 && <p role="alert">{blockers.join('; ')}</p>}
      <label className="package-apply-approval">
        <input type="checkbox" checked={approved && canApprove} disabled={!canApprove}
          onChange={event => setApproved(event.target.checked)} />
        {cs ? 'Zkontroloval jsem náhled a potvrzuji import Grand Slamů.'
          : 'I reviewed and approve the Grand Slam import.'}
      </label>
      <button type="button" disabled={!canApprove || !approved}
        onClick={() => {
          if (document) confirm.mutate({ source: document, review })
        }}>{cs ? 'Potvrdit Grand Slamy do Working Draftu' : 'Confirm Grand Slams into Working Draft'}</button>
    </>}
    {confirm.isSuccess && !staged && <p role="status">{cs ? 'Tato verze už je v Runu.'
      : 'This source version is already in the Run.'}</p>}
    {staged && <>
      <p role="status">{cs ? 'Zdroj je ve Working Draftu. Ulož ho ručním Save.'
        : 'Grand Slams are staged in Working Draft. Save the revision to publish them.'}</p>
      <button type="button" disabled={!canSave}
        onClick={() => save.mutate(staged.version)}>{cs ? 'Uložit revizi Grand Slamů' : 'Save Grand Slam revision'}</button>
    </>}
    {savedRevision && <p role="status">{cs ? 'Zdroj Grand Slamů je uložený.'
      : 'Grand Slam source saved.'} <code>{savedRevision}</code></p>}
    {[draft.error, preview.error, confirm.error, save.error].filter(Boolean).map((error, index) =>
      <p key={index} role="alert">{formatApiError(error)}</p>)}
  </section>
}
