import { ManagedW52Review } from './ManagedW52Review'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import {
  cancelManagedRunReservation, confirmManagedRun, importedProfileFor, listManagedPending, listManagedRuns, managedBranchPage, managedCapability,
  managedCapabilityKey, managedPage, managedPendingKey, managedRunsKey, previewManagedRun,
  atpSeasonId, chronologicalSeasonId, isW52Season, isFaxReference, isManagedPlanKey, managedPlanProfile, managedExistingPortfolioProfile, managedPortfolioProfileId,
  type CreateConfirm, type ManagedProfile, type ManagedRun,
} from '../../api/gen2Managed'
import {inspectManagedBranches, managedBranchesKey} from '../../api/gen2ManagedFork'
import { newCommandId } from '../../admin/branchSimulation'
import { PageIntro, SectionCard } from '../../components/RunScopedUi'
import { LanguageProvider, useLanguage } from '../../i18n/LanguageContext'
import {
  ManagedCalendarPlan, calendarPlanKey, clearCalendarPlan, hasCalendarPlan, plannerId, readCalendarPlan, storeCalendarPlan,
} from './ManagedCalendarPlan'
import { ManagedManualCareer } from './ManagedManualCareer'
import { ManagedPortableExport } from './ManagedPortableExport'
import { ManagedPortableImport } from './ManagedPortableImport'
import { ManagedTourCareer } from './ManagedTourCareer'
import { managedViewerEntryPage } from './managedViewerRoute'
import { useManagedOperation } from './managedOperation'
import {clearPendingManagedCreation, readPendingManagedCreation, storePendingManagedCreation} from './managedCreationRecovery'

function useManagedCapability() {
  return useQuery({queryKey: managedCapabilityKey, queryFn: ({signal}) => managedCapability(signal), retry: false})
}

export function ManagedGen2EntryLink(): JSX.Element | null {
  const cs = useLanguage().language === 'cs'
  const capability = useManagedCapability()
  return capability.isSuccess && capability.data
    ? <p><Link to={managedPage}>{cs ? 'Kariéry Gen II (experiment)' : 'Gen II careers (experimental)'}</Link></p> : null
}

function RunRow({ run, cs, viewer }: { run: ManagedRun; cs: boolean; viewer: boolean }): JSX.Element {
  return <li>
    {run.display_name}{' '}
    {run.status === 'ready' && run.branch_id
      ? <><Link to={managedBranchPage(run.run_id, run.branch_id)}>{cs ? 'Otevřít' : 'Open'} {run.display_name}</Link>
        {viewer && <> · <Link to={managedViewerEntryPage(run.run_id)}>
          {cs ? 'Zveřejněné přihlášky' : 'Published entries'} ({run.display_name})
        </Link></>}</>
      : <span>{cs ? 'Vytváření není dokončeno' : 'Creation is not complete'}</span>}
  </li>
}

function CreateCareer({profiles, authoring, created}: {profiles: ManagedProfile[]; authoring: boolean; created:(run: ManagedRun) => void}): JSX.Element {
  const cs = useLanguage().language === 'cs'
  const [initial] = useState(readPendingManagedCreation)
  const [name, setName] = useState(initial.review?.display_name ?? '')
  const [profileId, setProfileId] = useState(initial.review?.profile_id
    ?? (authoring && hasCalendarPlan() ? plannerId : profiles[0]?.id) ?? '')
  const [plan, setPlan] = useState(readCalendarPlan)
  const [review, setReview] = useState<CreateConfirm | undefined>(initial.review)
  const [attempted, setAttempted] = useState(Boolean(initial.review))
  const [notice, setNotice] = useState<string>()
  const pending = useQuery({queryKey:managedPendingKey, queryFn:({signal}) => listManagedPending(signal), retry:false})
  const client = useQueryClient()
  const operation = useManagedOperation()
  const profile = profiles.find(candidate => candidate.id === profileId)
  const editingPlan = authoring && profileId === plannerId
  const selectedKey = editingPlan ? calendarPlanKey(plan) : profile?.id
  const exactKey = review?.profile_id ?? ''
  const exact = usePlanProfile(exactKey, authoring)
  const exactPending = authoring && isManagedPlanKey(exactKey) && exact.isPending
  const reviewedProfile = profiles.find(candidate => candidate.id === exactKey) ?? exact.data
  const blocked = initial.incompatible || (review !== undefined && reviewedProfile === undefined && !exactPending)

  function updateName(value: string) {
    setName(value)
    setReview(undefined)
    operation.clearError()
  }

  function loadPending(item: CreateConfirm) {
    if (operation.busy || review) return
    setName(item.display_name)
    setProfileId(item.profile_id)
    setReview(item)
    setAttempted(true)
    setNotice(undefined)
    operation.clearError()
  }

  return <>
    <SectionCard title={cs ? 'Nedokončené vytváření' : 'Pending creations'}>
      <button type="button" disabled={pending.isFetching || operation.busy} onClick={() => {void pending.refetch()}}>
        {cs ? 'Obnovit nedokončené požadavky' : 'Refresh pending creations'}
      </button>
      {pending.isError && <p role="status">{cs ? 'Nedokončené požadavky nejsou dostupné.' : 'Pending creations are unavailable.'}</p>}
      {pending.isSuccess && pending.data.length === 0 && <p>{cs ? 'Žádné nedokončené požadavky.' : 'No pending creations.'}</p>}
      {pending.isSuccess && <ul>{pending.data.map(item => {
        const configuration = profiles.find(candidate => candidate.id === item.profile_id)
        return <li key={item.command_id}>
          <span>{configuration?.label ?? (isManagedPlanKey(item.profile_id) ? item.profile_id
            : cs ? 'Konfigurace není dostupná' : 'Configuration unavailable')}</span>{' '}
          <button type="button" disabled={operation.busy || Boolean(review)} onClick={() => loadPending(item)}>
            {cs ? 'Zkontrolovat žádost' : 'Review pending creation for'} {item.display_name}
          </button>
        </li>
      })}</ul>}
    </SectionCard>
    <SectionCard title={cs ? 'Nová kariéra Gen II' : 'New Gen II career'}>
    <form onSubmit={event => {
      event.preventDefault()
      if (!selectedKey || !name.trim() || review || attempted || blocked) return
      void operation.run(signal => previewManagedRun({display_name: name.trim(), profile_id: selectedKey}, signal),
        data => setReview({...data, command_id: newCommandId()}))
    }}>
      <label htmlFor="managed-gen2-run-name">{cs ? 'Název Runu' : 'Run name'}</label>
      <input id="managed-gen2-run-name" maxLength={256} required autoComplete="off" value={name}
        onChange={event => updateName(event.target.value)} disabled={operation.busy || attempted || blocked} />
      <label htmlFor="managed-gen2-profile">{cs ? 'Konfigurace kariéry' : 'Career configuration'}</label>
      <select id="managed-gen2-profile" value={profileId} disabled={operation.busy || attempted || blocked} onChange={event => {
        setProfileId(event.target.value)
        setReview(undefined)
        operation.clearError()
      }}>
        {!profile && !editingPlan && profileId && <option value={profileId} disabled>{reviewedProfile?.label
          ?? (cs ? 'Konfigurace není dostupná' : 'Configuration unavailable')}</option>}
        {profiles.map(item => <option value={item.id} key={item.id}>
          {cs && item.id === atpSeasonId ? 'ATP Earth · W52 · 2 syntetické sezóny'
            : cs && item.id === chronologicalSeasonId ? 'ATP Earth · W52 · 2 syntetické sezóny (chronologicky)' : item.label}
        </option>)}
        {authoring && <option value={plannerId}>{cs ? 'Sestavit ověřený kalendář' : 'Compose a reviewed calendar'}</option>}
      </select>
      {editingPlan && <>
        <ManagedCalendarPlan plan={plan} changed={value => {
          setPlan(value)
          setReview(undefined)
          setNotice(undefined)
          operation.clearError()
        }} disabled={operation.busy || attempted || Boolean(review) || blocked} cs={cs} />
        <button type="button" disabled={operation.busy || attempted || Boolean(review) || blocked} onClick={() => {
          try {
            storeCalendarPlan(plan)
            setNotice(cs ? 'Návrh je uložený v této kartě. Nevytvořil kariéru ani turnaje.'
              : 'Draft kept in this tab. No career or tournaments were created.')
          } catch {
            setNotice(cs ? 'Návrh nelze v této kartě uložit.' : 'The draft could not be kept in this tab.')
          }
        }}>{cs ? 'Nastavit později' : 'Set up later'}</button>
      </>}
      <button type="submit" disabled={!name.trim() || !selectedKey || operation.busy || Boolean(review) || attempted || blocked}>
        {cs ? 'Zkontrolovat vytvoření kariéry' : 'Review career creation'}
      </button>
    </form>
    {blocked && <p role="alert">{cs
      ? 'Rozpracovanou žádost nelze bezpečně načíst pro aktuální konfiguraci. Nové vytváření je v této kartě zablokované.'
      : 'The pending request cannot be safely read for the current configuration. Further creation is blocked in this tab.'}</p>}
    {exactPending && <p role="status">{cs ? 'Ověřuji přesný kalendář…' : 'Checking the exact calendar…'}</p>}
    {review && <div aria-label={cs ? 'Kontrola vytvoření' : 'Creation review'}>
      <p>{review.display_name} · {reviewedProfile?.label ?? (cs ? 'Konfigurace není dostupná' : 'Configuration unavailable')}</p>
      {reviewedProfile ? <p>{reviewedProfile.kind === 'manual'
        ? cs ? 'Prázdná kariéra bez balíčku, turnajů a hráčů.' : 'Empty career without a package, tournaments or players.'
        : isFaxReference(reviewedProfile) ? cs
          ? 'Referenční sezona světa FAX. S1 je příprava bez turnajů, všechny turnaje se hrají v S2.'
          : 'Reference season of the FAX world. S1 is a preparation without tournaments; every tournament is played in S2.'
          : cs ? 'Izolovaná syntetická konfigurace, nikoliv historický balíček.' : 'Isolated synthetic configuration, not a historical package.'}</p>
        : <p>{cs ? 'Požadavek nelze zopakovat, dokud není tato konfigurace dostupná.'
          : 'This request cannot be retried while its configuration is unavailable.'}</p>}
      {reviewedProfile?.kind === 'tour' && isW52Season(reviewedProfile.id) && <section>
        <h3>{cs ? 'Dvě sezóny po 52 týdnech' : 'Two 52-week seasons'}</h3>
        <p>{cs
          ? '592 hráčů, 8 velkých pavouků a 2 menší turnaje. V kvalifikaci posledního velkého turnaje je 192 míst. Třetí sezóna začíná bez dalších naplánovaných turnajů.'
          : '592 players, 8 large draws and 2 smaller events. The final large qualifier has 192 places. Season 3 opens with no further events scheduled.'}</p>
        {reviewedProfile.id === chronologicalSeasonId && <p>{cs
          ? 'Dohrané turnaje se archivují v pořadí podle termínu. Tato volba zakládá samostatnou kariéru s vlastním losem.'
          : 'Completed events are archived in calendar order. This option starts a separate career with its own draws.'}</p>}
        <details>
          <summary>{cs ? 'Termíny kvalifikací a velikosti hlavních pavouků' : 'Qualification weeks and Main draw sizes'}</summary>
          <ol>{reviewedProfile.entryPortfolio?.map((item, index) => {
            const row = reviewedProfile.w52Review?.[index]
            return <li key={item.edition_id}>
              <strong>{item.label}</strong>
              {row && <ManagedW52Review row={row} cs={cs} />}
            </li>
          })}</ol>
        </details>
      </section>}
      {reviewedProfile?.kind === 'tour' && reviewedProfile.campaign && <ul>
        {reviewedProfile.campaign.map(window => <li key={window.editions[0].edition_id}>
          S{window.season_index + 1} · W{window.review_week} · {window.template}
          <ul>{window.editions.map(edition => <li key={edition.edition_id}>
            {edition.label} · Q W{edition.qualification_week} · Main W{edition.main_week}
          </li>)}</ul>
        </li>)}
      </ul>}
      {attempted && reviewedProfile && !operation.busy && <p role="status">{cs
        ? 'Výsledek není potvrzen. Můžete zopakovat stejný příkaz nebo načíst seznam kariér.'
        : 'The outcome is unconfirmed. You can retry the same command or refresh the career list.'}</p>}
      {reviewedProfile && !blocked && <button type="button" disabled={operation.busy} onClick={() => {
        void operation.run(signal => {
          // Keep the exact command and reviewed inputs in this tab only, before
          // the first POST. A reload is a prompt to decide, never an auto-retry.
          storePendingManagedCreation(review)
          setAttempted(true)
          return confirmManagedRun(review, signal)
        }, run => {
          clearPendingManagedCreation(review)
          if (isManagedPlanKey(review.profile_id)) clearCalendarPlan()
          setReview(undefined)
          setAttempted(false)
          setName('')
          void client.invalidateQueries({queryKey:managedPendingKey})
          created(run)
        }, () => {void client.invalidateQueries({queryKey:managedPendingKey})})
      }}>{cs ? 'Potvrdit vytvoření kariéry' : 'Confirm career creation'}</button>}{' '}
      {!attempted ? <button type="button" disabled={operation.busy} onClick={() => setReview(undefined)}>
        {cs ? 'Zrušit kontrolu' : 'Cancel review'}
      </button> : <button type="button" disabled={operation.busy} onClick={() => {
        void operation.run(signal => cancelManagedRunReservation(review.command_id, signal), () => {
          clearPendingManagedCreation(review)
          setReview(undefined)
          setAttempted(false)
          setProfileId(previous => profiles.some(candidate => candidate.id === previous) ? previous : profiles[0]?.id ?? '')
          setNotice(cs ? 'Nedokončené vytvoření bylo zrušeno.' : 'Unfinished creation cancelled.')
          void client.invalidateQueries({queryKey:managedPendingKey})
        }, () => {void client.invalidateQueries({queryKey:managedPendingKey})})
      }}>{cs ? 'Zrušit nedokončené vytvoření' : 'Cancel unfinished creation'}</button>}
    </div>}
    {operation.busy && <p role="status">{cs ? 'Probíhá požadavek…' : 'Request in progress…'}</p>}
    {notice && <p role="status">{notice}</p>}
    {operation.error && <p role="alert">{operation.error}</p>}
    </SectionCard>
  </>
}

export function ManagedGen2CatalogPage(): JSX.Element {
  const cs = useLanguage().language === 'cs'
  const capability = useManagedCapability()
  const enabled = capability.isSuccess && capability.data !== null
  const runs = useQuery({queryKey: managedRunsKey, queryFn: ({signal}) => listManagedRuns(signal), enabled, retry: false})
  const client = useQueryClient()
  const [created, setCreated] = useState<ManagedRun>()

  return <section className="panel">
    <PageIntro title={cs ? 'Kariéry Gen II' : 'Gen II careers'} subtitle={cs
      ? 'Experimentální místní režim. Existující Runy se nepřevádějí.'
      : 'Experimental local mode. Existing Runs are not migrated.'} />
    {capability.isSuccess && capability.data === null &&
      <Link to="/admin/runs/new">{cs ? 'Běžné vytvoření Runu' : 'Standard Run creation'}</Link>}
    {capability.isPending && <p role="status">{cs ? 'Ověřuji dostupnost Gen II…' : 'Checking Gen II availability…'}</p>}
    {!capability.isPending && !capability.data && <p role="status">{cs
      ? 'Experimentální správa kariér Gen II není na tomto serveru zapnutá.'
      : 'Experimental Gen II career management is not enabled on this server.'}</p>}
    {enabled && capability.data && <>
      {created?.branch_id && <p role="status">
        <Link to={managedBranchPage(created.run_id, created.branch_id)}>{cs ? 'Otevřít právě vytvořenou kariéru' : 'Open newly created career'}</Link>
      </p>}
      <CreateCareer profiles={capability.data.profiles} authoring={capability.data.calendar_authoring === true} created={run => {
        setCreated(run)
        void client.invalidateQueries({queryKey: managedRunsKey})
      }} />
      {capability.data.portable_archives && (
        <ManagedPortableImport
          capability={capability.data.portable_archives}
          cs={cs}
          onImported={() => { void client.invalidateQueries({queryKey: managedRunsKey}) }}
        />
      )}
      <SectionCard title={cs ? 'Nativní kariéry' : 'Native careers'}>
        <button type="button" disabled={runs.isFetching} onClick={() => { void runs.refetch() }}>
          {cs ? 'Obnovit seznam kariér' : 'Refresh career list'}
        </button>
        {runs.isPending && <p role="status">{cs ? 'Načítám kariéry…' : 'Loading careers…'}</p>}
        {runs.isError && <p role="alert">{cs ? 'Seznam kariér není dostupný' : 'Career list is unavailable'}: {runs.error.message}</p>}
        {runs.isSuccess && (runs.data.length === 0
          ? <p>{cs ? 'Žádné nativní kariéry.' : 'No native careers.'}</p>
          : <ul>{runs.data.map(run => <RunRow key={run.run_id} run={run} cs={cs} viewer={
            run.profile_id === managedPortfolioProfileId || capability.data?.profiles.some(
              profile => profile.id === run.profile_id && profile.kind === 'tour' && !!profile.entryPortfolio) === true
          } />)}</ul>)}
      </SectionCard>
    </>}
  </section>
}

// The dedicated browser routes do not mount the stock Layout (which loads
// legacy inventories and navigation). Preserve the shared language preference.
function NativeAdminFrame({ children }: { children: JSX.Element }): JSX.Element {
  const {language, setLanguage} = useLanguage()
  return <main className="panel">
    <label>{language === 'cs' ? 'Jazyk' : 'Language'}{' '}
      <select value={language} onChange={event => setLanguage(event.target.value === 'en' ? 'en' : 'cs')}>
        <option value="cs">Čeština</option><option value="en">English</option>
      </select>
    </label>
    {children}
  </main>
}

export function NativeAdminCatalogRoute(): JSX.Element {
  return <LanguageProvider><NativeAdminFrame><ManagedGen2CatalogPage /></NativeAdminFrame></LanguageProvider>
}

export function NativeAdminCareerRoute(): JSX.Element {
  return <LanguageProvider><NativeAdminFrame><ManagedGen2CareerPage /></NativeAdminFrame></LanguageProvider>
}

function usePlanProfile(key: string, enabled: boolean) {
  return useQuery({
    queryKey: ['managed-gen2-calendar-profile', key],
    enabled: enabled && isManagedPlanKey(key),
    queryFn: ({signal}) => managedPlanProfile(key, signal),
    retry: false,
  })
}

export function ManagedGen2CareerPage(): JSX.Element {
  const cs = useLanguage().language === 'cs'
  const {nativeRunId, nativeBranchId} = useParams()
  const capability = useManagedCapability()
  const enabled = capability.isSuccess && capability.data !== null
  const runs = useQuery({queryKey: managedRunsKey, queryFn: ({signal}) => listManagedRuns(signal), enabled, retry: false})
  const career = runs.isSuccess ? runs.data.find(run =>
    run.status === 'ready' && run.run_id === nativeRunId && run.branch_id) : undefined
  const exactKey = career?.profile_id ?? ''
  const authoring = capability.data?.calendar_authoring === true
  const exact = usePlanProfile(exactKey, authoring)
  const listed = capability.data?.profiles.find(item => item.id === exactKey)
  const existingPortfolio = useQuery({queryKey:[...managedCapabilityKey,'admitted-portfolio'],
    enabled:enabled && !listed && exactKey === managedPortfolioProfileId,
    queryFn:({signal}) => managedExistingPortfolioProfile(signal),retry:false})
  const profile = listed ?? exact.data ?? (exactKey === managedPortfolioProfileId ? existingPortfolio.data : importedProfileFor(exactKey))
  const chronologicalProfile = capability.data?.profiles.find(item => item.id === chronologicalSeasonId)
  const w52Profile = capability.data?.profiles.find(item => item.id === atpSeasonId)
  const tour = profile?.kind === 'tour' && career?.branch_id
  const manualBranchHistory = profile?.kind === 'manual' && capability.data?.manual_history === true
  const hasDirectory = Boolean(tour || manualBranchHistory)
  const cache = useQueryClient()
  const directory = useQuery({
    queryKey: managedBranchesKey(career?.run_id ?? ''),
    enabled:hasDirectory,
    queryFn:({signal}) => {
      if (!career?.branch_id || !hasDirectory) throw new Error('Registered Gen II career is required')
      return inspectManagedBranches(career.run_id, career.branch_id, signal)
    },
    retry:false,
  })
  const exactPrimary = career?.branch_id === nativeBranchId
  const selectedBranch = directory.isSuccess ? directory.data.branches.find(item => item.branch_id === nativeBranchId) : undefined
  const mayOpen = exactPrimary || Boolean(hasDirectory && selectedBranch)
  const loading = capability.isPending || (enabled && runs.isPending)
    || (authoring && isManagedPlanKey(exactKey) && exact.isPending)
    || (enabled && !listed && exactKey === managedPortfolioProfileId && existingPortfolio.isPending)
    || Boolean(hasDirectory && !exactPrimary && directory.isPending)

  return <section className="panel">
    <PageIntro title={career?.display_name ?? (cs ? 'Kariéra Gen II' : 'Gen II career')} subtitle={cs
      ? 'Nativní experimentální Admin. Neotevírá starší Runy.'
      : 'Native experimental Admin. Does not open legacy Runs.'} />
    <Link to={managedPage}>{cs ? 'Zpět na kariéry Gen II' : 'Back to Gen II careers'}</Link>
    {loading && <p role="status">{cs ? 'Ověřuji kariéru a větev…' : 'Checking career and Branch…'}</p>}
    {!loading && (!career || !profile || !mayOpen) && <p role="alert">{cs
      ? 'Přesná kariéra a větev nejsou dostupné v registru Gen II.'
      : 'The exact career and Branch are unavailable in the Gen II catalogue.'}</p>}
    {hasDirectory && career && <SectionCard title={cs ? 'Větve této kariéry' : 'Branches of this career'}>
      <button type="button" disabled={directory.isFetching} onClick={() => {void directory.refetch()}}>
        {cs ? 'Načíst ověřené větve' : 'Reload verified Branches'}
      </button>
      {directory.isError && <p role="status">{cs ? 'Ověřené větve nejsou dostupné.' : 'Verified Branches are unavailable.'}</p>}
      {directory.isSuccess && <ul>{directory.data.branches.map(item => <li key={item.branch_id}>
        {item.branch_id === nativeBranchId
          ? <strong aria-current="page">{item.display_name} ({cs ? 'aktuální větev' : 'current Branch'})</strong>
          : <Link to={managedBranchPage(career.run_id,item.branch_id)}>{cs ? 'Otevřít' : 'Open'} {item.display_name}</Link>}
      </li>)}</ul>}
    </SectionCard>}
    {mayOpen && career?.branch_id && nativeBranchId && capability.data?.portable_archives && profile?.kind === 'manual' && (
      <ManagedPortableExport
        runId={career.run_id}
        currentBranchId={nativeBranchId}
        primaryBranchId={career.branch_id}
        branches={directory.isSuccess ? directory.data.branches : []}
        isManual
        capability={capability.data.portable_archives}
        cs={cs}
      />
    )}
    {mayOpen && career?.branch_id && nativeBranchId && profile?.kind === 'manual'
      && <ManagedManualCareer key={JSON.stringify([career.run_id,nativeBranchId])}
        run={career.run_id} branch={nativeBranchId} primaryBranch={career.branch_id} historyEnabled={manualBranchHistory}
        directory={directory.isSuccess ? directory.data : undefined}
        onBranchesChanged={next => cache.setQueryData(managedBranchesKey(career.run_id),next)} />}
    {career?.branch_id && nativeBranchId && mayOpen && profile?.kind === 'tour'
      && <ManagedTourCareer key={JSON.stringify([career.run_id,nativeBranchId,profile.id])}
        run={career.run_id} branch={nativeBranchId} profile={profile}
        chronologicalProfile={chronologicalProfile?.kind === 'tour' ? chronologicalProfile : undefined}
        w52Profile={w52Profile?.kind === 'tour' ? w52Profile : undefined}
        portable={capability.data?.portable_archives && {
          primaryBranchId:career.branch_id, capability:capability.data.portable_archives,
        }}
        openingStatus={capability.data?.tour_opening_status === true}
        directory={directory.isSuccess ? directory.data : undefined}
        onBranchesChanged={next => cache.setQueryData(managedBranchesKey(career.run_id),next)} />}
  </section>
}
