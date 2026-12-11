import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'

import {
  getBranchWorkingDraft, getRunPackageState, inspectCalendarStandaloneMatch, listRunBranches,
  listRunContainers, saveRunPackageWorkingDraft
} from '../../api/client'
import {
  confirmPlayerPackageApplication, getPlayerPackageApplySource,
  PlayerPackageRequestError, previewPlayerPackageApplication
} from '../../api/playerPackageApply'
import type {
  PlayerApplicationConfirm, PlayerApplicationPreview, PlayerApplicationRequest,
  PlayerDateMapping, PlayerPackageDocument, PlayerPackageSource
} from '../../api/playerPackageApply'
import type { RunBranch, RunContainer, RunPackageStateResponse, ViewerBranchWorkingDraft } from '../../api/types'
import { validateCalendarMatchView } from '../../api/calendarStandaloneMatch'
import { PageIntro, SectionCard } from '../../components/RunScopedUi'
import { useLanguage } from '../../i18n/LanguageContext'
import { CalendarStandaloneMatchPanel } from '../CalendarStandaloneMatchPanel'

type Entry = { label: string; name: string; payload: Record<string, unknown> }
type DateDraft = {
  enabled: boolean; birthYear: string; birthWeek: string; asOfYear: string; asOfWeek: string
}
type Reviewed = {
  runId: string; branchId: string; request: PlayerApplicationRequest
  preview: PlayerApplicationPreview; generation: number
}
type Pending = { runId: string; branchId: string; body: PlayerApplicationConfirm }
type ConflictOption = { label: string; materialized: boolean }
type MatchCapability = { allowed: boolean; playerCount: number; reason: string | null }
type Calendar = { weeks_per_year: number; season_start_year_week: number; start_year: number }

function object(value: unknown): Record<string, unknown> {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
    ? value as Record<string, unknown> : {}
}
function text(value: unknown): string {
  return typeof value === 'string' || typeof value === 'number' ? String(value) : '—'
}
function entries(document: PlayerPackageDocument): Entry[] {
  const documents = document.package_type === 'Setup' ? document.children : [document]
  return documents.flatMap(item => item.entities
    .filter(entity => entity.entity_kind === 'player.definition.v1')
    .map(entity => ({
      label: item.package_id + '/' + entity.source_entity_id,
      name: [entity.payload.given_name, entity.payload.family_name]
        .filter(value => typeof value === 'string' && value).join(' ') || entity.source_entity_id,
      payload: entity.payload
    })))
}
function sourceReference(value: unknown): string {
  const ref = object(value)
  return typeof ref.source_package_id === 'string' && typeof ref.source_entity_id === 'string'
    ? ref.source_package_id + '/' + ref.source_entity_id : '—'
}
function conflictOptions(values: string[]): ConflictOption[] {
  const byLabel = new Map<string, ConflictOption>()
  for (const value of values) {
    const suffix = value.slice(value.lastIndexOf(':') + 1)
    if (suffix !== 'local_divergence' && suffix !== 'materialized_definition') continue
    const label = value.slice(0, value.lastIndexOf(':'))
    byLabel.set(label, { label, materialized: suffix === 'materialized_definition' || Boolean(byLabel.get(label)?.materialized) })
  }
  return [...byLabel.values()]
}
function errorText(error: unknown): string {
  return error instanceof Error ? error.message : String(error)
}
function describeIssue(value: unknown): string {
  if (typeof value === 'string') return value
  const issue = object(value)
  const location = [issue.entity_label ?? issue.entity ?? issue.source_entity_id, issue.field ?? issue.path]
    .filter(value => typeof value === 'string' && value).join(' · ')
  const message = typeof issue.message === 'string' ? issue.message
    : typeof issue.code === 'string' ? issue.code : JSON.stringify(value)
  return [location, message].filter(Boolean).join(': ')
}
function calendarFor(run: RunContainer | undefined): Calendar | null {
  const calendar = object(run?.metadata_json?.run_calendar)
  return [calendar.weeks_per_year, calendar.season_start_year_week, calendar.start_year].every(Number.isSafeInteger)
    && Number(calendar.weeks_per_year) > 0
    && Number(calendar.season_start_year_week) >= 1
    && Number(calendar.season_start_year_week) <= Number(calendar.weeks_per_year)
    ? calendar as Calendar : null
}
function dateDraft(entry: Entry, calendar: Calendar | null): DateDraft {
  const asOf = object(object(entry.payload.baseline).as_of)
  const value = (item: unknown) => Number.isSafeInteger(item) ? String(item) : ''
  return {
    enabled: false,
    birthYear: value(entry.payload.birth_year),
    birthWeek: value(entry.payload.birth_year_week),
    asOfYear: value(calendar?.start_year ?? asOf.year),
    asOfWeek: value(calendar?.season_start_year_week ?? asOf.year_week)
  }
}
function readPending(key: string, packageId: string, version: number): Pending | null {
  try {
    const raw = sessionStorage.getItem(key)
    if (!raw) return null
    const saved = JSON.parse(raw) as Pending
    if (typeof saved.runId !== 'string' || typeof saved.branchId !== 'string'
      || saved.body?.source?.package_id !== packageId || saved.body.source.source_version !== version
      || !/^[0-9a-f]{64}$/.test(saved.body.source.source_fingerprint)
      || saved.body.explicit_confirmation !== true
      || typeof saved.body.application?.command_id !== 'string'
      || !saved.body.application.command_id
      || typeof saved.body.application.materialize !== 'boolean'
      || !Array.isArray(saved.body.application.selected_entities)
      || !saved.body.application.selected_entities.every(item => typeof item === 'string' && item.length > 0)
      || !saved.body.application.date_mappings || Array.isArray(saved.body.application.date_mappings)
      || typeof saved.body.application.date_mappings !== 'object'
      || !Object.values(saved.body.application.date_mappings).every(mapping =>
        mapping !== null && typeof mapping === 'object'
        && Number.isSafeInteger(mapping.birth_year) && Number.isSafeInteger(mapping.birth_year_week)
        && mapping.as_of !== null && typeof mapping.as_of === 'object'
        && Number.isSafeInteger(mapping.as_of.year) && Number.isSafeInteger(mapping.as_of.year_week))
      || !saved.body.application.conflict_resolutions || Array.isArray(saved.body.application.conflict_resolutions)
      || typeof saved.body.application.conflict_resolutions !== 'object'
      || !Object.values(saved.body.application.conflict_resolutions).every(value => value === 'keep_run' || value === 'use_source')
      || typeof saved.body.expected_head_revision_id !== 'string' || !saved.body.expected_head_revision_id
      || (saved.body.expected_state_fingerprint !== null && !/^[0-9a-f]{64}$/.test(saved.body.expected_state_fingerprint))
      || !Number.isSafeInteger(saved.body.expected_draft_version) || saved.body.expected_draft_version < 0
      || !/^[0-9a-f]{64}$/.test(saved.body.expected_preview_fingerprint)) return null
    return saved
  } catch {
    return null
  }
}

/** Source versions stay immutable. Confirm changes Working; Save is a separate choice. */
export function PlayerPackageApplyPage(): JSX.Element {
  const { packageId = '', sourceVersion = '' } = useParams()
  const version = Number(sourceVersion)
  const [query, setQuery] = useSearchParams()
  const runId = query.get('run') ?? ''
  const branchId = query.get('branch') ?? ''
  const storageKey = 'player-package-application:' + packageId + ':' + sourceVersion
  const cs = useLanguage().language === 'cs'
  const t = (czech: string, english: string) => cs ? czech : english

  const [source, setSource] = useState<PlayerPackageSource | null>(null)
  const [runs, setRuns] = useState<RunContainer[]>([])
  const [branches, setBranches] = useState<RunBranch[]>([])
  const [working, setWorking] = useState<ViewerBranchWorkingDraft | null>(null)
  const [packageState, setPackageState] = useState<RunPackageStateResponse | null>(null)
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [dates, setDates] = useState<Record<string, DateDraft>>({})
  const [materialize, setMaterialize] = useState(true)
  const [resolutions, setResolutions] = useState<Record<string, 'keep_run' | 'use_source'>>({})
  const [resolutionOptions, setResolutionOptions] = useState<ConflictOption[]>([])
  const [matchCapability, setMatchCapability] = useState<MatchCapability | null>(null)
  const [reviewed, setReviewed] = useState<Reviewed | null>(null)
  const [pending, setPending] = useState<Pending | null>(null)
  const [confirmed, setConfirmed] = useState(false)
  const [saveConfirmed, setSaveConfirmed] = useState(false)
  const [loadingSource, setLoadingSource] = useState(true)
  const [loadingTarget, setLoadingTarget] = useState(false)
  const [busy, setBusy] = useState<'preview' | 'confirm' | 'save' | 'refresh' | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [saveUncertain, setSaveUncertain] = useState(false)
  const [showMatch, setShowMatch] = useState(false)
  const busyRef = useRef(false)
  const generation = useRef(0)
  const context = useRef({ runId, branchId, storageKey })
  context.current = { runId, branchId, storageKey }

  const invalidate = useCallback(() => {
    generation.current += 1
    setReviewed(null)
    setConfirmed(false)
    setSaveConfirmed(false)
    setError(null)
  }, [])
  const isContext = (run: string, branch: string, key: string) => {
    const current = context.current
    return current.runId === run && current.branchId === branch && current.storageKey === key
  }

  useEffect(() => {
    let ignore = false
    invalidate()
    setSource(null)
    setResolutions({})
    setResolutionOptions([])
    setLoadingSource(true)
    setError(null)
    setNotice(null)
    const restored = readPending(storageKey, packageId, version)
    setPending(restored)
    if (!packageId || !Number.isSafeInteger(version) || version < 1) {
      setError('Invalid source package version')
      setLoadingSource(false)
      return
    }
    void Promise.allSettled([
      getPlayerPackageApplySource(packageId, version),
      listRunContainers()
    ]).then(([sourceResult, runResult]) => {
      if (ignore) return
      if (sourceResult.status === 'fulfilled') {
        setSource(sourceResult.value)
        setSelected(new Set(restored?.body.application.selected_entities ?? entries(sourceResult.value.document).map(row => row.label)))
        setMaterialize(restored?.body.application.materialize ?? true)
        setResolutions(restored?.body.application.conflict_resolutions ?? {})
        const restoredDates: Record<string, DateDraft> = {}
        for (const [label, mapping] of Object.entries(restored?.body.application.date_mappings ?? {})) {
          restoredDates[label] = {
            enabled: true, birthYear: String(mapping.birth_year), birthWeek: String(mapping.birth_year_week),
            asOfYear: String(mapping.as_of.year), asOfWeek: String(mapping.as_of.year_week)
          }
        }
        setDates(restoredDates)
      } else setError(errorText(sourceResult.reason))
      if (runResult.status === 'fulfilled') setRuns(runResult.value.run_containers)
      else setError(errorText(runResult.reason))
      setLoadingSource(false)
    })
    return () => { ignore = true }
  }, [packageId, version, storageKey, invalidate])

  useEffect(() => {
    let ignore = false
    invalidate()
    setBranches([])
    setShowMatch(false)
    setWorking(null)
    setPackageState(null)
    setLoadingTarget(Boolean(runId))
    if (!runId) return
    void listRunBranches(runId).then(result => {
      if (!ignore) setBranches(result.run_branches.filter(branch => branch.run_id === runId))
    }).catch(reason => {
      if (!ignore) setError(errorText(reason))
    }).finally(() => {
      if (!ignore) setLoadingTarget(false)
    })
    return () => { ignore = true }
  }, [runId, storageKey, invalidate])

  useEffect(() => {
    let ignore = false
    invalidate()
    setWorking(null)
    setPackageState(null)
    setShowMatch(false)
    setResolutions({})
    setResolutionOptions([])
    if (!runId || !branchId) return
    setLoadingTarget(true)
    void Promise.all([getBranchWorkingDraft(runId, branchId), getRunPackageState(runId, branchId)])
      .then(([draft, state]) => {
        if (ignore) return
        if (draft.run_id !== runId || draft.branch_id !== branchId) throw Error('Working Draft scope mismatch')
        setWorking(draft)
        setPackageState(state)
        setSaveUncertain(false)
      }).catch(reason => { if (!ignore) setError(errorText(reason)) })
      .finally(() => { if (!ignore) setLoadingTarget(false) })
    return () => { ignore = true }
  }, [runId, branchId, storageKey, invalidate])

  useEffect(() => {
    let ignore = false
    setMatchCapability(null)
    if (!runId || !branchId || working?.status !== 'clean' || !working.base_saved_revision_id) return
    const savedHead = working.base_saved_revision_id
    void inspectCalendarStandaloneMatch(runId, branchId).then(response => {
      if (ignore) return
      const view = validateCalendarMatchView(response, runId, branchId, savedHead)
      const allowed = view.player_ids.length >= 2 && view.player_ids.every(id => typeof id === 'string' && id.length > 0)
      setMatchCapability({ allowed, playerCount: view.player_ids.length, reason: null })
    }).catch(reason => {
      if (!ignore) setMatchCapability({ allowed: false, playerCount: 0, reason: errorText(reason) })
    })
    return () => { ignore = true }
  }, [runId, branchId, working])

  const playerEntries = useMemo(() => source ? entries(source.document) : [], [source])
  const run = runs.find(item => item.run_id === runId)
  const branch = branches.find(item => item.branch_id === branchId && item.run_id === runId)
  const calendar = calendarFor(run)
  const writable = Boolean(run && branch && !run.read_only && !branch.read_only)
  const targetReady = Boolean(writable && !loadingTarget && working && working.run_id === runId && working.branch_id === branchId)
  const frozen = Boolean(busy || pending)
  const pendingHere = pending?.runId === runId && pending.branchId === branchId
  const stateEntities = Array.isArray(packageState?.state?.entities) ? packageState?.state?.entities as unknown[] : []
  const currentPlayers = stateEntities.filter(item => object(item).entity_kind === 'player.definition.v1')
  const runtimeReview = object(reviewed?.preview.player_review.runtime)
  const runtimePlayers = Array.isArray(runtimeReview.players) ? runtimeReview.players.map(object) : []
  const reviewedCalendar = object(runtimeReview.target_calendar)
  const countryLabel = (localId: unknown) => {
    if (!Number.isSafeInteger(localId)) return '—'
    const country = stateEntities.map(object).find(item => item.run_local_id === localId)
    const payload = object(country?.payload)
    const name = payload.display_name ?? payload.name ?? payload.country_code
    return (typeof name === 'string' && name ? name + ' · ' : '') + 'Run #' + String(localId)
  }
  const resetResolutions = () => { setResolutions({}); setResolutionOptions([]) }

  const retainPending = (value: Pending | null) => {
    setPending(value)
    try {
      if (value) sessionStorage.setItem(storageKey, JSON.stringify(value))
      else sessionStorage.removeItem(storageKey)
    } catch {
      // The exact in-memory request remains available when session storage is disabled.
    }
  }

  const refresh = async (targetRun: string, targetBranch: string, key: string) => {
    const [draft, state, branchList] = await Promise.all([
      getBranchWorkingDraft(targetRun, targetBranch),
      getRunPackageState(targetRun, targetBranch),
      listRunBranches(targetRun)
    ])
    if (!isContext(targetRun, targetBranch, key)) return
    if (draft.run_id !== targetRun || draft.branch_id !== targetBranch) throw Error('Working Draft scope mismatch')
    setWorking(draft)
    setPackageState(state)
    setBranches(branchList.run_branches.filter(item => item.run_id === targetRun))
    setSaveUncertain(false)
    setSaveConfirmed(false)
  }

  const buildRequest = (): PlayerApplicationRequest => {
    if (!source || !selected.size) throw Error(t('Vyber alespoň jednoho hráče.', 'Select at least one player.'))
    const mappings: Record<string, PlayerDateMapping> = {}
    for (const label of selected) {
      const row = playerEntries.find(item => item.label === label)
      if (!row) throw Error(t('Výběr již neodpovídá zdroji.', 'The selection no longer matches the source.'))
      const mapping = dates[label]
      if (!mapping?.enabled) continue
      const values = [mapping.birthYear, mapping.birthWeek, mapping.asOfYear, mapping.asOfWeek]
      if (values.some(value => !/^-?[0-9]+$/.test(value) || !Number.isSafeInteger(Number(value)))) {
        throw Error(row.name + ': ' + t('Vyplň všechny čtyři cílové hodnoty jako celá čísla.', 'Enter all four target date values as integers.'))
      }
      const [birthYear, birthWeek, asOfYear, asOfWeek] = values.map(Number)
      if (birthWeek < 1 || asOfWeek < 1 || (calendar && (birthWeek > calendar.weeks_per_year || asOfWeek > calendar.weeks_per_year))) {
        throw Error(row.name + ': ' + t('Týden leží mimo cílový kalendář.', 'The week is outside the target calendar.'))
      }
      if (calendar && (asOfYear !== calendar.start_year || asOfWeek !== calendar.season_start_year_week)) {
        throw Error(row.name + ': ' + t('Počáteční stav musí platit k prvnímu týdnu cílového Runu.', 'The baseline must be effective at the opening week of the target Run.'))
      }
      mappings[label] = { birth_year: birthYear, birth_year_week: birthWeek, as_of: { year: asOfYear, year_week: asOfWeek } }
    }
    return {
      source: { package_id: source.package_id, source_version: source.source_version, source_fingerprint: source.source_fingerprint },
      application: {
        command_id: crypto.randomUUID(), selected_entities: playerEntries.filter(item => selected.has(item.label)).map(item => item.label),
        materialize, date_mappings: mappings, conflict_resolutions: { ...resolutions }
      }
    }
  }

  const preview = async () => {
    if (busyRef.current || pending || !targetReady) return
    busyRef.current = true
    setBusy('preview')
    invalidate()
    const token = generation.current
    const key = storageKey
    try {
      const request = buildRequest()
      const result = await previewPlayerPackageApplication(runId, branchId, request)
      if (!isContext(runId, branchId, key) || token !== generation.current) return
      setReviewed({ runId, branchId, request, preview: result, generation: token })
      setResolutionOptions(previous => {
        const merged = new Map(previous.map(option => [option.label, option]))
        for (const option of conflictOptions(result.conflicts)) {
          merged.set(option.label, { ...option, materialized: option.materialized || Boolean(merged.get(option.label)?.materialized) })
        }
        return [...merged.values()]
      })
    } catch (reason) {
      if (isContext(runId, branchId, key)) setError(errorText(reason))
    } finally {
      busyRef.current = false
      setBusy(null)
    }
  }

  const confirm = async (retry?: Pending) => {
    if (busyRef.current) return
    let operation = retry
    if (!operation) {
      if (pending || !reviewed || !confirmed || reviewed.generation !== generation.current
        || reviewed.runId !== runId || reviewed.branchId !== branchId || !reviewed.preview.player_review.can_apply) return
      const result = reviewed.preview
      operation = {
        runId, branchId,
        body: {
          ...reviewed.request,
          expected_head_revision_id: result.saved_head_revision_id,
          expected_draft_version: result.draft_version,
          expected_state_fingerprint: result.current_state_fingerprint,
          expected_preview_fingerprint: result.preview_fingerprint,
          explicit_confirmation: true
        }
      }
    }
    if (operation.runId !== runId || operation.branchId !== branchId) return
    busyRef.current = true
    setBusy('confirm')
    setError(null)
    const key = storageKey
    retainPending(operation)
    try {
      const receipt = await confirmPlayerPackageApplication(operation.runId, operation.branchId, operation.body)
      // A receipt applies to the frozen target, even if navigation happened while waiting.
      try { sessionStorage.removeItem(key) } catch { /* read-back remains available */ }
      if (context.current.storageKey === key) setPending(null)
      if (!isContext(operation.runId, operation.branchId, key)) return
      invalidate()
      setNotice(receipt.already_applied
        ? t('Toto potvrzení už je zaznamenané. Nevznikla další kopie.', 'This confirmation is already recorded. No additional copy was created.')
        : t('Potvrzeno do Working. Pro novou Saved Revision použij samostatné Save.', 'Confirmed into Working. Use the separate Save action to create a Saved Revision.'))
      try { await refresh(operation.runId, operation.branchId, key) }
      catch (reason) {
        if (isContext(operation.runId, operation.branchId, key)) {
          setError(t('Potvrzení uspělo; stav je potřeba znovu načíst. ', 'Confirmation succeeded; reload the state. ') + errorText(reason))
        }
      }
    } catch (reason) {
      if (!isContext(operation.runId, operation.branchId, key)) return
      const uncertain = !(reason instanceof PlayerPackageRequestError) || reason.uncertain
      if (!uncertain) {
        retainPending(null)
        invalidate()
      }
      setError((uncertain
        ? t('Výsledek potvrzení není ověřen. Opakuj přesně uložený požadavek. ', 'The confirmation result is unverified. Retry the exact saved request. ')
        : '') + errorText(reason))
    } finally {
      busyRef.current = false
      setBusy(null)
    }
  }

  const save = async () => {
    if (busyRef.current || pending || !targetReady || !working?.can_save || !saveConfirmed || saveUncertain) return
    busyRef.current = true
    setBusy('save')
    setError(null)
    const key = storageKey
    const expectedVersion = working.draft_version
    try {
      const saved = await saveRunPackageWorkingDraft(runId, branchId, expectedVersion)
      if (!isContext(runId, branchId, key)) return
      if (saved.run_id !== runId || saved.branch_id !== branchId || !saved.saved_revision?.revision_id) throw Error('Save receipt scope mismatch')
      invalidate()
      setNotice(t('Save dokončeno. Nová Saved Revision: ', 'Save completed. New Saved Revision: ') + saved.saved_revision.revision_id)
      await refresh(runId, branchId, key)
    } catch (reason) {
      if (!isContext(runId, branchId, key)) return
      setSaveUncertain(true)
      setSaveConfirmed(false)
      setError(t('Stav Save je potřeba ověřit načtením aktuálního Saved a Working. ', 'Reload current Saved and Working to verify the Save state. ') + errorText(reason))
    } finally {
      busyRef.current = false
      setBusy(null)
    }
  }

  const reload = async () => {
    if (busyRef.current || !runId || !branchId) return
    busyRef.current = true
    setBusy('refresh')
    invalidate()
    try { await refresh(runId, branchId, storageKey) }
    catch (reason) { setError(errorText(reason)) }
    finally { busyRef.current = false; setBusy(null) }
  }
  const setDate = (label: string, value: DateDraft) => {
    if (frozen) return
    invalidate()
    resetResolutions()
    setDates(previous => ({ ...previous, [label]: value }))
  }

  return <section className="panel">
    <PageIntro title={t('Použít Player Package v Runu', 'Apply Player Package to a Run')}
      subtitle={t('Vyber časovou osu, zkontroluj hráče a potvrď nezávislé kopie. Save zůstává samostatný krok.',
        'Choose a timeline, review the players and confirm independent copies. Save remains a separate step.')} />
    <p><Link to="/admin/packages/players">{t('Zpět na Player Packages', 'Back to Player Packages')}</Link></p>
    {loadingSource && <p role="status">{t('Načítám zdroj…', 'Loading source…')}</p>}
    {error && <p role="alert" className="error">{error}</p>}
    {notice && <p role="status" className="status">{notice}</p>}
    {pending && <SectionCard title={t('Nevyřízené potvrzení', 'Pending confirmation')}>
      <p>{t('Požadavek je uchovaný pro přesné opakování. Cíl:', 'The request is retained for an exact retry. Target:')}
        {' '}{pending.runId} / {pending.branchId}</p>
      {!pendingHere
        ? <button type="button" disabled={Boolean(busy)} onClick={() => setQuery({ run: pending.runId, branch: pending.branchId })}>
          {t('Otevřít cíl potvrzení', 'Open the confirmation target')}</button>
        : <button type="button" disabled={Boolean(busy)} onClick={() => void confirm(pending)}>
          {t('Ověřit přesným opakováním', 'Verify by exact retry')}</button>}
    </SectionCard>}

    <SectionCard title={t('1. Cílový Run a větev', '1. Target Run and Branch')}>
      <label>{t('Run', 'Run')}
        <select value={runId} disabled={frozen || loadingSource} onChange={event => {
          invalidate(); setQuery(event.target.value ? { run: event.target.value } : {})
        }}>
          <option value="">{t('Vyber Run…', 'Choose a Run…')}</option>
          {runs.map(item => <option key={item.run_id} value={item.run_id} disabled={item.read_only}>
            {item.display_name || item.run_id}{item.read_only ? t(' · pouze čtení', ' · read-only') : ''}
          </option>)}
        </select>
      </label>
      <label>{t('Větev', 'Branch')}
        <select value={branchId} disabled={frozen || !runId || loadingTarget} onChange={event => {
          invalidate(); setQuery({ run: runId, ...(event.target.value ? { branch: event.target.value } : {}) })
        }}>
          <option value="">{t('Vyber větev…', 'Choose a Branch…')}</option>
          {branches.map(item => <option key={item.branch_id} value={item.branch_id} disabled={item.read_only}>
            {item.display_name}{item.read_only ? t(' · pouze čtení', ' · read-only') : ''}
          </option>)}
        </select>
      </label>
      {calendar && <p>{t('Cílový kalendář', 'Target calendar')}: W{calendar.weeks_per_year}
        {' · '}{t('První týden', 'Opening week')}: {calendar.start_year} / W{calendar.season_start_year_week}</p>}
      <p>{t('Tento řez vytváří hráče před prvním týdnem na podporovaných kořenech Runu. Způsobilost cíle ověří preview.',
        'This slice creates players before the first week on supported root Runs. Preview checks target capability.')}</p>
      {loadingTarget && <p role="status">{t('Načítám cílový stav…', 'Loading target state…')}</p>}
    </SectionCard>

    {source && <SectionCard title={t('2. Hráči a časové zařazení', '2. Players and dates')}>
      <p>{source.package_id} · {t('verze', 'version')} {source.source_version}</p>
      <label><input type="checkbox" checked={materialize} disabled={frozen}
        onChange={event => { invalidate(); resetResolutions(); setMaterialize(event.target.checked) }} />
        {t('Vytvořit skutečné hráče v počátečním světě Runu', 'Create runtime players in the Run initial world')}</label>
      {!materialize && <p>{t('Budou přeneseny pouze definice do Runu. Tím ještě nevzniknou hratelní hráči.',
        'Only definitions will be copied into the Run. This does not create playable players.')}</p>}
      <div style={{ overflowX: 'auto' }}>
        <table>
          <thead><tr><th>{t('Výběr', 'Select')}</th><th>{t('Hráč', 'Player')}</th><th>{t('Zdrojové narození', 'Source birth')}</th>
            <th>{t('Počáteční stav platí k', 'Baseline as of')}</th><th>{t('Cílové datum', 'Target dates')}</th></tr></thead>
          <tbody>{playerEntries.map(entry => {
            const baseline = object(entry.payload.baseline)
            const asOf = object(baseline.as_of)
            const basis = object(entry.payload.time_basis)
            const mapping = dates[entry.label] ?? dateDraft(entry, calendar)
            return <tr key={entry.label}>
              <td><input type="checkbox" aria-label={t('Vybrat ', 'Select ') + entry.name + ' · ' + entry.label}
                checked={selected.has(entry.label)} disabled={frozen} onChange={event => {
                  invalidate(); resetResolutions(); setSelected(previous => {
                    const next = new Set(previous)
                    if (event.target.checked) next.add(entry.label); else next.delete(entry.label)
                    return next
                  })
                }} /></td>
              <td>{entry.name}<br /><small>{entry.label}</small></td>
              <td>{text(entry.payload.birth_year)} / W{text(entry.payload.birth_year_week)}<br />
                <small>W{text(basis.weeks_per_year)}</small></td>
              <td>{text(asOf.year)} / W{text(asOf.year_week)}</td>
              <td><details><summary>{mapping.enabled ? t('Vlastní cílová data', 'Explicit target dates') : t('Přezkoumat mapování', 'Review date mapping')}</summary>
                <label><input type="checkbox" checked={mapping.enabled} disabled={frozen || !selected.has(entry.label)}
                  onChange={event => setDate(entry.label, { ...mapping, enabled: event.target.checked })} />
                  {t('Použít výslovně zadaná cílová data', 'Use explicitly entered target dates')}</label>
                {mapping.enabled && <div>
                  <p>{t('Zdroj zůstává zachovaný. Atributy se kvůli novému zasazení automaticky nepřepočítají.',
                    'The source remains unchanged. Repositioning does not automatically evolve the attributes.')}</p>
                  {([
                    ['birthYear', t('Rok narození', 'Birth year')],
                    ['birthWeek', t('Týden narození', 'Birth week')],
                    ['asOfYear', t('Rok počátečního stavu', 'Baseline year')],
                    ['asOfWeek', t('Týden počátečního stavu', 'Baseline week')]
                  ] as const).map(([field, caption]) => <label key={field}>{caption}
                    <input type="number" step="1" value={mapping[field]} disabled={frozen}
                      aria-label={caption + ' · ' + entry.label}
                      onChange={event => setDate(entry.label, { ...mapping, [field]: event.target.value })} />
                  </label>)}
                </div>}
              </details></td>
            </tr>
          })}</tbody>
        </table>
      </div>
      {!playerEntries.length && <p>{t('Tato verze neobsahuje hráčské definice.', 'This version contains no player definitions.')}</p>}
      <p>{t('Vybráno', 'Selected')}: {selected.size} / {playerEntries.length}</p>
      {resolutionOptions.length > 0 && <div>
        <h3>{t('Výslovné řešení kolizí', 'Explicit conflict decisions')}</h3>
        <p>{t('Každá změna volby vyžaduje nové preview. Zachování Runu ponechá jeho místní hráčskou definici.',
          'Each changed decision requires a fresh preview. Keeping the Run retains its local player definition.')}</p>
        {resolutionOptions.map(option => <label key={option.label}>
          {option.label}
          {option.materialized && <small>{' · '}{t('Hráč už existuje v běhu; zdroj nesmí přepsat jeho vývoj.',
            'The player already exists in the Run; the source cannot overwrite its evolution.')}</small>}
          <select aria-label={t('Řešení kolize', 'Conflict decision') + ' · ' + option.label}
            value={resolutions[option.label] ?? ''} disabled={frozen}
            onChange={event => {
              invalidate()
              const value = event.target.value
              setResolutions(previous => {
                const next = { ...previous }
                if (value === 'keep_run' || (value === 'use_source' && !option.materialized)) next[option.label] = value
                else delete next[option.label]
                return next
              })
            }}>
            <option value="">{t('Vyber rozhodnutí…', 'Choose a decision…')}</option>
            <option value="keep_run">{t('Zachovat definici v Runu', 'Keep the Run definition')}</option>
            <option value="use_source" disabled={option.materialized}>{t('Použít zdrojovou definici', 'Use the source definition')}</option>
          </select>
        </label>)}
      </div>}
      <button type="button" disabled={frozen || !targetReady || !selected.size || loadingSource} onClick={() => void preview()}>
        {busy === 'preview' ? t('Kontroluji…', 'Reviewing…') : t('Připravit preview', 'Prepare preview')}
      </button>
    </SectionCard>}

    {reviewed && <SectionCard title={t('3. Zkontrolované změny', '3. Reviewed changes')}>
      <p>{t('Přidání', 'Additions')}: {reviewed.preview.additions.length}
        {' · '}{t('Beze změny', 'Unchanged')}: {reviewed.preview.unchanged.length}
        {' · '}{t('Změny definic', 'Definition updates')}: {reviewed.preview.updates.length}</p>
      {runtimePlayers.length > 0 && <div>
        <h3>{t('Počáteční hráči podle serverového preview', 'Initial players from the server preview')}</h3>
        <p>{t('Cílový kalendář', 'Target calendar')}: W{text(reviewedCalendar.weeks_per_year)}
          {' · '}{t('Atributy se automaticky nepřepočítávají a Save zůstává samostatný krok.',
            'Attributes are not automatically evolved, and Save remains a separate action.')}</p>
        <div style={{ overflowX: 'auto' }}><table aria-label={t('Serverové preview hráčů', 'Server player preview')}>
          <thead><tr>
            <th>{t('Hráč a identity', 'Player and identities')}</th>
            <th>{t('Zdrojové narození a stav', 'Source birth and baseline')}</th>
            <th>{t('Cílové narození a stav', 'Target birth and baseline')}</th>
            <th>{t('Zdrojový věk → cílový věk', 'Source age → target age')}</th>
            <th>{t('Země původu', 'Origin country')}</th>
            <th>{t('Sportovní reprezentace', 'Sporting representation')}</th>
            <th>{t('Výslovné mapování a režim', 'Explicit mapping and status')}</th>
          </tr></thead>
          <tbody>{runtimePlayers.map((player, index) => {
            const origin = sourceReference(player.origin_country_ref)
            const representation = object(player.sporting_representation)
            const sourceBirth = object(player.source_birth)
            const sourceAsOf = object(player.source_as_of)
            const targetBirth = object(player.target_birth)
            const targetAsOf = object(player.target_as_of)
            const hasExplicitMapping = player.explicit_date_mapping !== null
              && typeof player.explicit_date_mapping === 'object'
              && !Array.isArray(player.explicit_date_mapping)
            return <tr key={typeof player.source_label === 'string' ? player.source_label : index}>
              <td>{text(player.display_name)}<br /><small>{text(player.source_label)}<br />
                Run #{text(player.run_local_id)} · {text(player.player_id)}</small></td>
              <td>{text(sourceBirth.year)} / W{text(sourceBirth.year_week)}<br />
                {t('Stav k', 'As of')} {text(sourceAsOf.year)} / W{text(sourceAsOf.year_week)}<br />
                <small>W{text(object(player.source_time_basis).weeks_per_year)}</small></td>
              <td>{text(targetBirth.year)} / W{text(targetBirth.year_week)}<br />
                {t('Stav k', 'As of')} {text(targetAsOf.year)} / W{text(targetAsOf.year_week)}</td>
              <td><span>{t('Zdroj', 'Source')}: {text(player.source_age_years)} {t('let', 'years')} · {text(player.source_age_weeks)} {t('týdnů', 'weeks')}</span><br />
                → <span>{t('Cíl', 'Target')}: {text(player.age_years)} {t('let', 'years')} · {text(player.age_weeks)} {t('týdnů', 'weeks')}</span></td>
              <td>{countryLabel(player.origin_country_run_local_id)}<br /><small>{origin}</small></td>
              <td>{text(representation.kind)} · {countryLabel(player.representation_country_run_local_id)}<br />
                <small>{sourceReference(representation.country_ref)}</small></td>
              <td>{hasExplicitMapping ? t('Výslovně namapováno', 'Explicitly mapped')
                : t('Původní zdrojová data', 'Source dates unchanged')}<br />
                {player.locked_from_initial_pool === true ? t('Zamčený', 'Locked') : t('Nezamčený', 'Unlocked')}
                {' · '}{player.state === 'unchanged' ? t('Beze změny', 'Unchanged') : t('Nový', 'New')}<br />
                {player.attributes_changed === false ? t('Atributy beze změny', 'Attributes unchanged') : t('Ověřit změnu atributů', 'Review attribute changes')}</td>
            </tr>
          })}</tbody>
        </table></div>
      </div>}
      {reviewed.preview.player_review.errors.length > 0 && <ul role="alert">
        {reviewed.preview.player_review.errors.map((issue, index) => <li key={index}>{describeIssue(issue)}</li>)}
      </ul>}
      {(['unresolved', 'invalid', 'conflicts'] as const).map(kind => reviewed.preview[kind].length > 0 && <div key={kind}>
        <strong>{kind === 'unresolved' ? t('Chybějící vazby', 'Unresolved references')
          : kind === 'invalid' ? t('Neplatné definice', 'Invalid definitions') : t('Kolize', 'Conflicts')}</strong>
        <ul>{reviewed.preview[kind].map((item, index) => <li key={index}>{item}</li>)}</ul>
      </div>)}
      {!reviewed.preview.player_review.can_apply && <p className="error">
        {t('Potvrzení je blokované. Oprav dotčené hráče, mapování nebo výběr a vytvoř nové preview.',
          'Confirmation is blocked. Correct the affected players, mapping or selection and create a fresh preview.')}</p>}
      <label><input type="checkbox" checked={confirmed} disabled={frozen || !reviewed.preview.player_review.can_apply}
        onChange={event => setConfirmed(event.target.checked)} />
        {t('Schvaluji zobrazený výběr a jeho použití v této větvi do Working.',
          'I approve the reviewed selection and its application to Working in this Branch.')}</label>
      <button type="button" disabled={frozen || !confirmed || !reviewed.preview.player_review.can_apply}
        onClick={() => void confirm()}>{t('Potvrdit do Working', 'Confirm into Working')}</button>
    </SectionCard>}

    {runId && branchId && <SectionCard title={t('4. Working a Saved', '4. Working and Saved')}>
      <p><strong>Saved</strong>: {working?.base_saved_revision_id ?? branch?.saved_head_revision_id ?? '—'}</p>
      <p><strong>Working</strong>: {working?.status === 'dirty'
        ? t('Obsahuje neuložené změny', 'Contains unsaved changes')
        : working?.status === 'clean' ? t('Shodné s uloženým základem', 'Matches its Saved base') : t('Neověřeno', 'Unverified')}
        {working && <> · {t('verze', 'version')} {working.draft_version} · {working.change_count} {t('změn', 'changes')}</>}</p>
      {packageState && <p>{t('Hráčské definice v aktuálním Runovém stavu', 'Player definitions in the current Run state')}: {currentPlayers.length}</p>}
      <button type="button" disabled={Boolean(busy)} onClick={() => void reload()}>{t('Znovu načíst Saved a Working', 'Reload Saved and Working')}</button>
      {working?.status === 'dirty' && <div>
        <label><input type="checkbox" checked={saveConfirmed} disabled={frozen || saveUncertain}
          onChange={event => setSaveConfirmed(event.target.checked)} />
          {t('Uložit celý aktuální Working Draft včetně všech ostatních připravených změn.',
            'Save the entire current Working Draft, including all other pending changes.')}</label>
        <button type="button" disabled={frozen || !targetReady || !working.can_save || !saveConfirmed || saveUncertain}
          onClick={() => void save()}>{busy === 'save' ? t('Ukládám…', 'Saving…') : 'Save'}</button>
      </div>}
      {working?.status === 'clean' && working.base_saved_revision_id && !matchCapability &&
        <p>{t('Ověřuji hráče v uloženém počátečním světě…', 'Checking players in the Saved initial world…')}</p>}
      {working?.status === 'clean' && matchCapability && !matchCapability.allowed &&
        <p>{t('Samostatný zápas není v tomto Saved stavu dostupný.', 'A standalone match is not available in this Saved state.')}
          {' '}{matchCapability.reason ?? t('Uložený počáteční svět neobsahuje dvě způsobilé hráčské identity.',
            'The Saved initial world does not contain two eligible player identities.')}</p>}
      {working?.status === 'clean' && working.base_saved_revision_id && matchCapability?.allowed && <>
        <button type="button" disabled={frozen || !targetReady} onClick={() => setShowMatch(value => !value)}>
          {showMatch ? t('Zavřít zápasový panel', 'Close the match panel') : t('Otevřít samostatný zápas', 'Open a standalone match')}
        </button>
        {showMatch && <div>
          <p>{t('Po uložení zápasu znovu načti Saved a Working výše; panel se naváže na novou uloženou revizi.',
            'After saving the match, reload Saved and Working above to bind the panel to the new Saved revision.')}</p>
          <CalendarStandaloneMatchPanel key={runId + '/' + branchId + '/' + working.base_saved_revision_id}
            runId={runId} branchId={branchId} savedHead={working.base_saved_revision_id} />
        </div>}
      </>}
      <p>{t('Potvrzení balíčku samo nepřepíná Saved ani Viewer. Po Save lze uložený stav ověřit opětovným načtením.',
        'Package confirmation does not switch Saved or Viewer. Reload after Save to verify the stored state.')}</p>
    </SectionCard>}
  </section>
}
