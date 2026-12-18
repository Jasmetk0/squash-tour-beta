import {useEffect, useId, useState} from 'react'
import {newCommandId} from '../../admin/branchSimulation'
import type {TourPreview, TourWeek} from '../../api/calendarTour'
import {digest, managedBranchApi, managedRequestWithHeaders, record} from '../../api/gen2Managed'
import {executeManagedTour, inspectManagedTour, previewManagedTour, saveManagedTour, type ManagedTour} from '../../api/gen2ManagedTour'
import {draftScheduleCommand, isDraftPromotionState, lockPromotedDraft, verifyDraftSchedule,
  type ManagedDraftPromotion} from '../../api/gen2ManagedDraftPromotion'
import {SectionCard} from '../../components/RunScopedUi'
import {useLanguage} from '../../i18n/LanguageContext'
import {useManagedOperation} from './managedOperation'
import {
  DraftFindingDetails, ManagedDraftAttention, draftClassifications, draftOperations, type DraftFinding,
} from './ManagedDraftAttention'

type Geo = {main_entrants: number; qualification_entrants: number; qualifier_spots: number; main_seed_count: number | null}
type Draft = {
  edition_id: string; name: string; ranking_status: 'ranked' | 'unranked'; week: TourWeek | null
  announcement_week: TourWeek | null; geometry: Geo | null; seed: number | null
  qualification_slots: number[] | null; main_slots: number[] | null
  point_table: Record<string, number | null>; prize_money_currency: string | null
  prize_money_table: Record<string, number | null>; source_package_id: string | null
}
type DraftRow = {draft: Draft; findings: DraftFinding[]; blocked_operations: string[]; archived: boolean}
type Book = {snapshot: string; position: Record<string, unknown>; working: DraftRow[]; saved: DraftRow[];
  promotion: ManagedDraftPromotion<Draft> | null}
type DraftCommand = {command_id: string; position: Record<string, unknown>; draft: Draft}
type Review = {command: DraftCommand; preview_fingerprint: string; projection: DraftRow; snapshot: string}

const empty = (): Draft => ({
  edition_id:'synthetic-', name:'', ranking_status:'ranked', week:null, announcement_week:null,
  geometry:null, seed:null, qualification_slots:null, main_slots:null, point_table:{},
  prize_money_currency:null, prize_money_table:{}, source_package_id:null,
})
const ID = /^synthetic-[a-z0-9][a-z0-9-]{0,62}$/
const ops = new Set<string>(draftOperations)
const classes = new Set<string>(draftClassifications)
const string = (x: unknown): x is string => typeof x === 'string'
const integers = (x: unknown) => Array.isArray(x) && x.every(Number.isSafeInteger)
const nullableNumber = (x: unknown) => x === null || Number.isInteger(x)
const editable = (draft: Draft) => [
  draft.seed, ...Object.values(draft.point_table), ...Object.values(draft.prize_money_table),
].every(item => item === null || Number.isSafeInteger(item))
const numericMap = (x: unknown) => record(x) && Object.values(x).every(nullableNumber)

function decodeDraft(x: unknown): Draft {
  if (!record(x) || !string(x.edition_id) || !ID.test(x.edition_id) || !string(x.name)
    || !(x.ranking_status === 'ranked' || x.ranking_status === 'unranked')
    || !(x.geometry === null || record(x.geometry))
    || !(x.week === null || record(x.week)) || !(x.announcement_week === null || record(x.announcement_week))
    || !nullableNumber(x.seed) || !(x.qualification_slots === null || integers(x.qualification_slots))
    || !(x.main_slots === null || integers(x.main_slots)) || !numericMap(x.point_table) || !numericMap(x.prize_money_table)
    || !(x.prize_money_currency === null || string(x.prize_money_currency))
    || !(x.source_package_id === null || string(x.source_package_id))) throw Error('The Edition Draft projection is incomplete')
  return x as unknown as Draft
}

function decodeRow(x: unknown): DraftRow {
  if (!record(x) || x.lifecycle !== 'draft' || x.public_stage !== 'hidden' || !Array.isArray(x.findings)
    || !Array.isArray(x.blocked_operations) || !x.blocked_operations.every(y => string(y) && ops.has(y))
    || !(x.archived_review === undefined || x.archived_review === true)) {
    throw Error('The Edition Draft projection is incomplete')
  }
  const draft = decodeDraft(x.draft)
  for (const f of x.findings) {
    if (!record(f) || !string(f.code) || !string(f.field) || !string(f.classification) || !classes.has(f.classification)
      || !string(f.reason) || !string(f.repair) || !Array.isArray(f.blocks) || !f.blocks.every(y => string(y) && ops.has(y))
      || f.severity !== (f.blocks.length ? 'critical' : 'information')) {
      throw Error('The Edition Draft findings are invalid')
    }
  }
  const findings = x.findings as DraftFinding[]
  const projected = new Set(findings.flatMap(finding => finding.blocks))
  if (x.archived_review && findings.length) throw Error('A preserved Draft review cannot contain active findings')
  if (new Set(findings.map(finding => finding.code)).size !== findings.length
    || projected.size !== x.blocked_operations.length
    || new Set(x.blocked_operations).size !== projected.size
    || x.blocked_operations.some(operation => !projected.has(operation))) {
    throw Error('The Edition Draft operation scopes are inconsistent')
  }
  return {draft,findings,blocked_operations:x.blocked_operations,archived:x.archived_review === true}
}

function readPromotion(x: unknown): ManagedDraftPromotion<Draft> | null {
  if (x === null || x === undefined) return null
  if (!record(x) || !isDraftPromotionState(x.state) || !digest(x.source_fingerprint)
    || !(x.draft_digest === null || digest(x.draft_digest)) || typeof x.entry_count !== 'number'
    || !Number.isSafeInteger(x.entry_count) || x.entry_count < 2 || (x.adoption_schema !== 'native_qmain_adoption.v2' && x.adoption_schema !== 'native_qmain_adoption.v4')
    || ((x.state === 'ready_to_schedule' || lockPromotedDraft(x.state)) && x.draft_digest === null)) {
    throw Error('The reviewed Edition source or its position is invalid')
  }
  const draft = decodeDraft(x.draft)
  const {week,announcement_week,source_package_id} = draft
  if (!source_package_id || !draft.geometry || !week || !announcement_week
    || ![week.week,week.season_index,announcement_week.week,announcement_week.season_index].every(Number.isSafeInteger)
    || !record(week.calendar) || !record(announcement_week.calendar)
    || !editable(draft)) throw Error('The reviewed Edition source lacks exact playing and announcement dates')
  return {state:x.state,source_fingerprint:x.source_fingerprint, draft_digest:x.draft_digest, entry_count:x.entry_count,
    draft:{...draft,week,announcement_week,source_package_id}}
}

function canonical(x: unknown): string {
  if (Array.isArray(x)) return '[' + x.map(canonical).join(',') + ']'
  if (record(x)) return '{' + Object.keys(x).sort().map(key => JSON.stringify(key) + ':' + canonical(x[key])).join(',') + '}'
  return JSON.stringify(x)
}

const lane = (tour: ManagedTour) => managedBranchApi(tour.view.run_id, tour.view.branch_id) + '/calendar-tour/edition-drafts'

async function readBook(tour: ManagedTour, signal: AbortSignal): Promise<Book> {
  const {value, snapshot} = await managedRequestWithHeaders(lane(tour), undefined, signal)
  const {view} = tour
  if (snapshot !== tour.snapshot || !record(value) || !record(value.position)
    || value.position.run_id !== view.run_id || value.position.branch_id !== view.branch_id
    || value.position.expected_head !== view.saved_head_revision_id || !digest(value.position.expected_head_root)
    || !Number.isSafeInteger(value.position.expected_draft_count)
    || !(value.position.expected_drafts_digest === null || digest(value.position.expected_drafts_digest))
    || !Array.isArray(value.working) || !Array.isArray(value.saved)) {
    throw Error('Refresh the exact Run and Saved/Draft position first')
  }
  const working = value.working.map(decodeRow), saved = value.saved.map(decodeRow)
  if ([working,saved].some(rows => new Set(rows.map(row => row.draft.edition_id)).size !== rows.length)) {
    throw Error('The Edition Draft identifiers are ambiguous')
  }
  return {snapshot, position:value.position, working, saved, promotion:readPromotion(value.promotion)}
}

function Findings({row, cs}: {row: DraftRow; cs: boolean}) {
  return <ul>{row.findings.map(finding => <li key={finding.code}><DraftFindingDetails finding={finding} cs={cs} /></li>)}</ul>
}

const stages = ['champion','finalist','semifinal','quarterfinal','round_of_16','qualification_winner',
  'qualification_final','qualification_semifinal']
const prizeStages = ['qualification_semifinal','qualification_final','round_of_16','quarterfinal',
  'semifinal','finalist','champion']
function repairField(field: string): string | undefined {
  if (field === 'prize_money_table' || field === 'prize_money_currency') return 'prize_money_currency'
  if (field === 'qualification_slots/main_slots') return 'qualification_slots'
  if (field === 'point_table') return 'point_table.champion'
  if (stages.some(stage => field === 'point_table.' + stage)) return field
  if (['week','announcement_week','qualification_slots','main_slots','geometry','seed'].includes(field)) return field
}
const draftFields = {main_entrants:8, qualification_entrants:4, qualifier_spots:2, main_seed_count:null}
const getNumber = (s: string) => s === '' ? null : Number(s)
const validSlots = (s: string) => s.trim() === '' || /^\d+(?:\s*,\s*\d+)*$/.test(s.trim())
const slotList = (s: string) => s.trim() === '' ? null : s.split(',').map(p => Number(p.trim()))

export function ManagedEditionDrafts({tour, locked, onPosition}: {
  tour: ManagedTour; locked: boolean; onPosition: (tour: ManagedTour) => void
}) {
  const cs = useLanguage().language === 'cs'
  const operation = useManagedOperation()
  const [active, setActive] = useState(false)
  const [loaded, setBook] = useState<Book>()
  const book = loaded?.snapshot === tour.snapshot ? loaded : undefined
  const [focus, setFocus] = useState<string>()
  const editor = useId()
  const inputId = (field: string) => `${editor}-${field}`
  const [draft, setDraft] = useState<Draft>(empty)
  const [existing, setExisting] = useState(false)
  const [slots, setSlots] = useState({qualification:'', main:''})
  const [checked, setChecked] = useState<Review>()
  const [schedule, setSchedule] = useState<{review:TourPreview; snapshot:string}>()
  const promotion = book?.promotion
  const sealed = Boolean(promotion && lockPromotedDraft(promotion.state))
  const maySchedule = Boolean(promotion?.state === 'ready_to_schedule' && tour.view.saved)
  const [notice, setNotice] = useState('')
  const week = tour.view.state?.week
  const sportDirty = tour.view.sporting_saved === false || (!tour.view.saved && tour.view.sporting_saved !== true)
  const slotNumbersOk = validSlots(slots.qualification) && validSlots(slots.main)
    && [...slotList(slots.qualification) ?? [], ...slotList(slots.main) ?? []].every(Number.isSafeInteger)
  const formLocked = locked || sportDirty || operation.busy

  function refresh() {
    setBook(undefined); setChecked(undefined); setSchedule(undefined)
    void operation.run(signal => readBook(tour, signal), setBook)
  }
  useEffect(() => { if (active && !book) refresh() }, [active, tour.snapshot])
  useEffect(() => {
    if (!focus || !book || formLocked) return
    const input = document.getElementById(inputId(focus))
    const details = input?.closest('details')
    if (details) details.open = true
    input?.focus()
    setFocus(undefined)
  }, [focus, draft, book, formLocked, editor])
  function setValue<K extends keyof Draft>(key: K, value: Draft[K]) {
    setDraft(old => ({...old, [key]:value})); setChecked(undefined); setNotice('')
  }
  function loadDraft(value?: Draft) {
    setDraft(value ?? empty()); setExisting(Boolean(value)); setChecked(undefined); setNotice(''); setFocus(undefined)
    setSlots({qualification:value?.qualification_slots?.join(',') ?? '', main:value?.main_slots?.join(',') ?? ''})
  }
  function dateInput(value: string) {
    return week && value !== '' ? {calendar:week.calendar, season_index:week.season_index, week:Number(value)} : null
  }
  function review() {
    if (!book || formLocked || schedule || (sealed && draft.edition_id === promotion?.draft.edition_id) || !ID.test(draft.edition_id) || !draft.name.trim() || !slotNumbersOk || !editable(draft)) return
    const command: DraftCommand = {command_id:newCommandId(), position:book.position, draft:{
      ...draft, name:draft.name.trim(), qualification_slots:slotList(slots.qualification), main_slots:slotList(slots.main),
    }}
    void operation.run(async signal => {
      const {value, snapshot} = await managedRequestWithHeaders(lane(tour) + '/preview', command, signal, tour.snapshot)
      if (snapshot !== tour.snapshot || !record(value) || !digest(value.preview_fingerprint)
        || canonical(value.command) !== canonical(command)) throw Error('The server did not review the exact Edition Draft')
      const projection = decodeRow(value.projection)
      if (canonical(projection.draft) !== canonical(command.draft)) throw Error('Edition Draft preview changed')
      return {command, preview_fingerprint:value.preview_fingerprint, projection, snapshot}
    }, setChecked)
  }
  function execute() {
    if (formLocked || !checked || checked.snapshot !== tour.snapshot) return
    void operation.run(async signal => {
      const result = await managedRequestWithHeaders(lane(tour) + '/execute', {
        schema_version:'native_edition_draft_commit.v1', command:checked.command,
        expected_preview_fingerprint:checked.preview_fingerprint, explicit_confirmation:true,
      }, signal, checked.snapshot)
      if (!record(result.value) || result.value.command_id !== checked.command.command_id
        || result.value.edition_id !== checked.command.draft.edition_id || !digest(result.value.draft_digest)) {
        throw Error('The Edition Draft receipt does not match the reviewed command')
      }
      const latest = await inspectManagedTour(tour.view.run_id, tour.view.branch_id, signal)
      if (latest.snapshot !== result.snapshot || latest.view.saved_head_revision_id !== tour.view.saved_head_revision_id) {
        throw Error('The Edition Draft position moved; reload before any further command')
      }
      return {latest, next:await readBook(latest, signal)}
    }, ({latest,next}) => {
      setChecked(undefined); setBook(next); setExisting(true); onPosition(latest)
      setNotice(cs ? 'Interní koncept je v pracovní verzi. Ještě nebyl uložen.' : 'Internal draft added to the Working Draft. Not yet Saved.')
    }, () => {setChecked(undefined); setBook(undefined)})
  }
  const dirty = Boolean(book && canonical(book.working.map(r=>r.draft)) !== canonical(book.saved.map(r=>r.draft)))
  function save() {
    if (!dirty || checked || schedule || formLocked) return
    void operation.run(async signal => {
      const latest = await saveManagedTour(tour, signal)
      const next = await readBook(latest, signal)
      if (canonical(next.working.map(r=>r.draft)) !== canonical(next.saved.map(r=>r.draft))) throw Error('Edition Draft Save is unconfirmed')
      return {latest, next}
    }, ({latest,next}) => {
      setBook(next); onPosition(latest)
      setNotice(cs ? 'Interní koncept uložen.' : 'Internal Edition Draft saved.')
    }, () => setBook(undefined))
  }
  function loadReviewedSource() {
    if (!promotion || sealed || formLocked || checked || schedule) return
    const exists = Boolean(book?.working.some(row => row.draft.edition_id === promotion.draft.edition_id))
    loadDraft(promotion.draft)
    setExisting(exists)
  }

  function reviewSchedule() {
    if (!promotion || !maySchedule || formLocked || checked || schedule) return
    void operation.run(async signal => {
      const command = draftScheduleCommand(promotion,tour.view,newCommandId())
      const preview = await previewManagedTour(tour,command,signal)
      verifyDraftSchedule(preview,promotion)
      return {review:preview,snapshot:tour.snapshot}
    },setSchedule)
  }

  function confirmSchedule() {
    if (!promotion || !maySchedule || formLocked || !schedule || schedule.snapshot !== tour.snapshot) return
    void operation.run(async signal => {
      const latest = await executeManagedTour(tour,schedule.review,signal)
      const next = await readBook(latest,signal)
      if (next.promotion?.state !== 'schedule_pending_save'
        || next.promotion.source_fingerprint !== promotion.source_fingerprint
        || next.promotion.draft_digest !== promotion.draft_digest) {
        throw Error('The reviewed Edition schedule was not verified; reload before any further command')
      }
      return {latest,next}
    },({latest,next}) => {
      setSchedule(undefined); setBook(next); onPosition(latest); loadDraft()
      setNotice(cs ? 'Naplánování je v pracovní verzi. Uložte turnajovou kariéru.'
        : 'Schedule is in the Working Draft. Save the tournament career.')
    },() => {setSchedule(undefined);setBook(undefined)})
  }

  return <SectionCard title={cs ? 'Interní koncepty turnajů' : 'Internal Edition Drafts'}>
    <p>{cs ? 'Nastavit později: koncept můžete uložit i neúplný. Nikdy se sám nezveřejní a nelze ho odehrát.'
      : 'Set later: incomplete drafts can be Saved. They never publish or simulate themselves.'}</p>
    {!active ? <>
      <button type="button" disabled={formLocked} onClick={() => {setActive(true); setFocus('name')}}>
        {cs ? 'Nastavit turnaj později' : 'Set up an Edition later'}
      </button>{' '}<button type="button" disabled={locked} onClick={() => setActive(true)}>
      {cs ? 'Otevřít interní koncepty' : 'Open internal Edition Drafts'}
    </button></> : <>
      {!book && <button type="button" onClick={refresh} disabled={locked || operation.busy}>{cs ? 'Znovu načíst' : 'Reload Edition Drafts'}</button>}
      {operation.error && <p role="alert">{operation.error}</p>}
      {notice && <p role="status">{notice}</p>}
      {sportDirty && <p>{cs ? 'Nejdřív uložte sportovní změny v kariéře.' : 'Save sporting changes in the career before editing or saving Edition Drafts.'}</p>}
      {book && <>
        <p>{cs ? 'Uloženo' : 'Saved internal drafts'}: {book.saved.length}. {cs ? 'V pracovní verzi' : 'Working'}: {book.working.length}.</p>
        {promotion && <section aria-label={cs ? 'Ověřený syntetický zdroj' : 'Reviewed synthetic source'}>
          <h4>{cs ? 'Ověřený syntetický zdroj' : 'Reviewed synthetic source'}</h4>
          <p>{promotion.draft.name} · <code>{promotion.draft.source_package_id}</code></p>
          <p>{cs ? 'Oznámení' : 'Announcement'}: S{promotion.draft.announcement_week.season_index + 1} · W{promotion.draft.announcement_week.week}.
            {' '}{cs ? 'Hra' : 'Play'}: S{promotion.draft.week.season_index + 1} · W{promotion.draft.week.week}.</p>
          <p>{cs ? 'Otisk zdroje' : 'Source fingerprint'}: <code>{promotion.source_fingerprint}</code></p>
          {(promotion.state === 'source_available' || promotion.state === 'draft_needs_correction') && <>
            <p>{cs ? 'Ověřené údaje lze načíst do formuláře. Samotné načtení koncept neuloží ani turnaj nenaplánuje.'
              : 'Load the reviewed values into the form. This does not save the draft or schedule the Edition.'}</p>
            <button type="button" disabled={formLocked || Boolean(checked) || Boolean(schedule)} onClick={loadReviewedSource}>
              {cs ? 'Načíst ověřený zdroj do konceptu' : 'Load reviewed source into Draft'}
            </button>
          </>}
          {promotion.state === 'save_draft_before_review' && <p>{cs ? 'Nejprve uložte celý koncept.' : 'Save the complete Draft before reviewing the schedule.'}</p>}
          {maySchedule && <button type="button" disabled={formLocked || Boolean(checked) || Boolean(schedule)} onClick={reviewSchedule}>
            {cs ? 'Zkontrolovat naplánování' : 'Review Edition schedule'}
          </button>}
          {schedule && schedule.snapshot === tour.snapshot && <div>
            <p>{cs ? 'Naplánování neotevře přihlášky ani nevytvoří los.'
              : 'Scheduling does not open entries or create a draw.'}</p>
            <button type="button" disabled={formLocked} onClick={confirmSchedule}>
              {cs ? 'Potvrdit naplánování' : 'Confirm Edition schedule'}
            </button>
            <button type="button" disabled={operation.busy} onClick={() => setSchedule(undefined)}>
              {cs ? 'Zrušit kontrolu naplánování' : 'Cancel schedule review'}
            </button>
          </div>}
          {promotion.state === 'schedule_pending_save' && <p>{cs ? 'Naplánování čeká na uložení.' : 'Schedule is awaiting Save.'}</p>}
          {promotion.state === 'scheduled' && <p>{cs ? 'Naplánováno a uloženo. Čeká na týden oznámení.' : 'Scheduled and Saved. Waiting for the announcement week.'}</p>}
          {promotion.state === 'announced' && <p>{cs ? 'Oznámeno. Přihlášky čekají na uložený týden hry.' : 'Announced. Entries wait for the Saved play week.'}</p>}
          {promotion.state === 'ready_for_entry' && <p>{cs ? 'Přihlášky a los můžete zkontrolovat v akcích kariéry.' : 'Entries and draw are ready for review in the career actions.'}</p>}
          {promotion.state === 'entered' && <p>{cs ? 'Přihlášky a los jsou potvrzeny. Koncept zůstává jen jako záznam.' : 'Entries and draw were confirmed. The draft is retained as a record.'}</p>}
        </section>}
        <button type="button" onClick={() => loadDraft()} disabled={locked || operation.busy || Boolean(schedule)}>
          {cs ? 'Nový interní koncept' : 'New internal draft'}</button>
        <ManagedDraftAttention cs={cs} locked={formLocked || Boolean(checked) || Boolean(schedule)}
          drafts={book.working.filter(row => !row.archived && (!sealed || row.draft.edition_id !== promotion?.draft.edition_id)).map(row => ({
            id:row.draft.edition_id, name:row.draft.name, findings:row.findings, editable:editable(row.draft),
            saved:book.saved.some(saved => saved.draft.edition_id === row.draft.edition_id
              && canonical(saved.draft) === canonical(row.draft)),
          }))}
          repair={(item, field) => {
            const target = repairField(field)
            const selected = book.working.find(row => row.draft.edition_id === item.id)
            if (field === 'source_package_id' && item.id === promotion?.draft.edition_id && promotion.state === 'draft_needs_correction') {
              return loadReviewedSource
            }
            if (!target || !selected) return undefined
            return () => {
              if (formLocked || checked || schedule) return
              if (!existing || draft.edition_id !== selected.draft.edition_id) loadDraft(selected.draft)
              setFocus(target)
            }
          }} />
        {book.working.map(row => <article key={row.draft.edition_id}>
          <h4>{row.draft.name}</h4>
          {row.archived || (sealed && row.draft.edition_id === promotion?.draft.edition_id)
            ? <p>{cs ? 'Ověřený koncept je součástí neměnného naplánování.' : 'The reviewed draft is part of the immutable schedule.'}</p>
            : <button type="button" disabled={formLocked || Boolean(schedule) || !editable(row.draft)}
              onClick={() => loadDraft(row.draft)}>{cs ? 'Opravit' : 'Edit'} {row.draft.name}</button>}
          {!editable(row.draft) && <p>{cs ? 'Tento koncept obsahuje čísla mimo přesný rozsah prohlížeče; je jen pro čtení.'
            : 'This draft contains numbers outside the browser’s exact range; it is read-only here.'}</p>}
        </article>)}
        <form onSubmit={event => {event.preventDefault(); review()}}>
          <fieldset disabled={formLocked || Boolean(schedule) || (sealed && draft.edition_id === promotion?.draft.edition_id)}>
            <label>{cs ? 'Identifikátor konceptu' : 'Draft identifier'} <input value={draft.edition_id} disabled={existing}
              onChange={event => setValue('edition_id',event.target.value)} maxLength={73} required /></label>
            <label>{cs ? 'Název konceptu' : 'Draft name'} <input id={inputId('name')} value={draft.name} onChange={event => setValue('name',event.target.value)} maxLength={160} required /></label>
            <label>{cs ? 'Žebříček' : 'Ranking'} <select value={draft.ranking_status}
              onChange={event => setValue('ranking_status',event.target.value === 'unranked' ? 'unranked' : 'ranked')}>
              <option value="ranked">{cs ? 'Bodovaný' : 'Ranked'}</option><option value="unranked">{cs ? 'Nebodovaný' : 'Unranked'}</option>
            </select></label>
            <label>{cs ? 'Týden hry' : 'Play week'} <input id={inputId('week')} type="number" min={1} max={week?.calendar.weeks_per_year}
              value={draft.week?.week ?? ''} onChange={event => setValue('week',dateInput(event.target.value))} /></label>
            <label>{cs ? 'Týden oznámení' : 'Announcement week'} <input id={inputId('announcement_week')} type="number" min={1} max={week?.calendar.weeks_per_year}
              value={draft.announcement_week?.week ?? ''} onChange={event => setValue('announcement_week',dateInput(event.target.value))} /></label>
            <label>{cs ? 'Formát' : 'Geometry'} <select id={inputId('geometry')} value={draft.geometry?.main_entrants ?? ''}
              onChange={event => setValue('geometry',event.target.value === '' ? null : event.target.value === '4'
                ? {...draftFields, main_entrants:4, qualifier_spots:1} : event.target.value === '13'
                ? {main_entrants:13, qualification_entrants:12, qualifier_spots:4, main_seed_count:4} : draftFields)}>
              <option value="">{cs ? 'Nastavit později' : 'Set later'}</option><option value="4">4 Main / 4 Q / 1</option><option value="8">8 Main / 4 Q / 2</option>
              <option value="13">13 Main / 12 Q / 4 (BYEs)</option>
            </select></label>
            <label>Seed <input id={inputId('seed')} type="number" min={0} max={Number.MAX_SAFE_INTEGER} value={draft.seed ?? ''}
              onChange={event => setValue('seed',getNumber(event.target.value))} /></label>
            <label>{cs ? 'Sloty kvalifikace (čárkou)' : 'Qualification slots (comma separated)'} <input id={inputId('qualification_slots')}
              value={slots.qualification} onChange={event => {setSlots({...slots,qualification:event.target.value}); setChecked(undefined)}} /></label>
            <label>{cs ? 'Sloty hlavního losu (čárkou)' : 'Main slots (comma separated)'} <input id={inputId('main_slots')}
              value={slots.main} onChange={event => {setSlots({...slots,main:event.target.value}); setChecked(undefined)}} /></label>
            <details><summary>{cs ? 'Žebříčkové body' : 'Ranking points'}</summary>
              {stages.map(stage => <label key={stage}>{stage} <input id={inputId('point_table.' + stage)} type="number" min={0} value={draft.point_table[stage] ?? ''}
                onChange={event => {
                  const next = {...draft.point_table}
                  if (event.target.value === '') delete next[stage]
                  else next[stage] = Number(event.target.value)
                  setValue('point_table',next)
                }} /></label>)}
            </details>
            <details><summary>{cs ? 'Odměny (nepovinné)' : 'Prize money (optional)'}</summary>
              <p>{cs ? 'Prázdné znamená neznámé, ne nulu. Úprava konceptu nemění schválený balíček.'
                : 'Blank means unknown, not zero. Editing the draft does not change the reviewed Package.'}</p>
              <label>{cs ? 'Měna odměn' : 'Prize money currency'} <input id={inputId('prize_money_currency')}
                value={draft.prize_money_currency ?? ''} maxLength={3}
                onChange={event => setValue('prize_money_currency',event.target.value.trim().toUpperCase() || null)} /></label>
              {prizeStages.map(stage => <label key={stage}>{cs ? 'Odměna' : 'Payout'} · {stage}
                <input type="number" min={0} value={draft.prize_money_table[stage] ?? ''} onChange={event => {
                  const next = {...draft.prize_money_table}
                  if (event.target.value === '') delete next[stage]
                  else next[stage] = Number(event.target.value)
                  setValue('prize_money_table',next)
                }}/></label>)}
            </details>
            <button type="submit" disabled={!ID.test(draft.edition_id) || !draft.name.trim() || !slotNumbersOk}>
              {cs ? 'Zkontrolovat interní koncept' : 'Review internal draft'}
            </button>
          </fieldset>
        </form>
        {checked && <>
          <Findings row={checked.projection} cs={cs} />
          <button type="button" disabled={formLocked || checked.snapshot !== tour.snapshot} onClick={execute}>
            {cs ? 'Potvrdit interní koncept' : 'Confirm internal draft'}
          </button>
          <button type="button" disabled={operation.busy} onClick={() => setChecked(undefined)}>{cs ? 'Zrušit kontrolu' : 'Cancel draft review'}</button>
        </>}
        {dirty && <button type="button" disabled={formLocked || Boolean(checked) || Boolean(schedule)} onClick={save}>
          {cs ? 'Uložit interní koncept' : 'Save internal draft'}
        </button>}
      </>}
    </>}
  </SectionCard>
}
