import {useEffect, useState} from 'react'

import type {TourView} from '../../api/calendarTour'
import {
  ENTRY_APPLICANTS_LIMIT, inspectEntryApplicants, inspectPastEntryLists,
  type EntryApplicantPage, type EntryListPage, type EntryListRow,
} from '../../api/gen2EntryLists'
import {useLanguage} from '../../i18n/LanguageContext'
import {useManagedOperation} from './managedOperation'

/** Read-only and loaded on demand: opening a career never waits for lists of finished tournaments. */
export function ManagedPastEntries({view,count,locked}:{view:TourView; count:number; locked:boolean}):JSX.Element {
  const cs = useLanguage().language === 'cs'
  const operation = useManagedOperation()
  const seasons = view.state ? view.state.week.season_index + 1 : 1
  const [expanded,setExpanded] = useState(false)
  const [season,setSeason] = useState<number|null>(null)  // null: all seasons, newest first.
  // Cursors of the pages before the shown one; null is the newest page.
  const [trail,setTrail] = useState<(string|null)[]>([])
  const [page,setPage] = useState<EntryListPage>()
  const [list,setList] = useState<EntryApplicantPage>()
  const busy = locked || operation.busy

  function load(next:number|null, cursors:(string|null)[]) {
    setList(undefined)
    void operation.run(signal => inspectPastEntryLists(view,next,cursors[cursors.length - 1],signal),
      result => {setPage(result); setTrail(cursors)}, () => setPage(undefined))
  }
  function open(row:EntryListRow, offset = 0) {
    void operation.run(signal => inspectEntryApplicants(view,row,offset,signal), setList, () => setList(undefined))
  }

  // Also when it was opened during another operation, as soon as that one ends.
  const due = expanded && !page && !busy && !operation.error
  useEffect(() => {if (due) load(season,[null])}, [due])

  return <details onToggle={event => {
    setExpanded(event.currentTarget.open)
    if (event.currentTarget.open) operation.clearError()  // Opening it again retries a failed read.
  }}>
    <summary>{cs ? 'Přihlášky na odehrané turnaje' : 'Entries of finished tournaments'} ({count})</summary>
    <label>{cs ? 'Sezóna' : 'Season'}{' '}
      <select value={season ?? ''} disabled={busy} onChange={event => {
        setSeason(event.target.value === '' ? null : Number(event.target.value))
        operation.clearError(); setPage(undefined); setList(undefined)
      }}>
        <option value="">{cs ? 'Všechny' : 'All'}</option>
        {Array.from({length:seasons},(_,i) => <option key={i} value={i}>S{i + 1}</option>)}
      </select>
    </label>
    {operation.busy && <p role="status">{cs ? 'Načítám uložené přihlášky…' : 'Loading Saved Entries…'}</p>}
    {operation.error && <p role="alert">{operation.error}</p>}
    {page && !page.total && <p>{cs ? 'V této sezóně zatím není odehraný žádný turnaj.' : 'No finished tournament in this season yet.'}</p>}
    {page && page.total > 0 && <>
      <p>{page.offset + 1}–{page.offset + page.editions.length} / {page.total}</p>
      <ul>{page.editions.map(row => <li key={row.edition_id}>
        {row.name} · S{row.season_index + 1} · W{row.week} · {cs ? 'Hlavní los' : 'Main'}: {row.main}
        {' · '}{cs ? 'Kvalifikace' : 'Qualification'}: {row.qualification}
        {row.draw_outcome === 'insufficient_applications' && (cs ? ' · Příliš málo přihlášek; bez losu.' : ' · Too few applications; no draw.')}
        {' '}<button type="button" disabled={busy} aria-label={(cs ? 'Zobrazit přihlášené' : 'Show applicants') + ': ' + row.name}
          onClick={() => open(row)}>{cs ? 'Zobrazit přihlášené' : 'Show applicants'}</button>
      </li>)}</ul>
      {trail.length > 1 && <button type="button" disabled={busy} onClick={() => load(season,trail.slice(0,-1))}>
        {cs ? 'Novější turnaje' : 'Newer tournaments'}</button>}
      {page.next !== null && <button type="button" disabled={busy} onClick={() => load(season,[...trail,page.next])}>
        {cs ? 'Starší turnaje' : 'Older tournaments'}</button>}
    </>}
    {list && <section aria-label={(cs ? 'Přihlášení' : 'Applicants') + ': ' + list.edition.name}>
      <h5>{list.edition.name} · S{list.edition.season_index + 1} · W{list.edition.week}</h5>
      <p>{list.total ? list.offset + 1 : 0}–{list.offset + list.applications.length} / {list.total}</p>
      <ul>{list.applications.map(row => <li key={row.player_id}>{row.display_name ?? row.player_id}
        {' · '}{row.origin === 'main' ? (cs ? 'Hlavní přihláška' : 'Main Entry') : (cs ? 'Kvalifikační přihláška' : 'Qualification Entry')}
        {row.status === 'provisional' && (cs ? ' · Předběžná' : ' · Provisional')}
      </li>)}</ul>
      {list.offset > 0 && <button type="button" disabled={busy} onClick={() =>
        open(list.edition,Math.max(0,list.offset - ENTRY_APPLICANTS_LIMIT))}>{cs ? 'Předchozí hráči' : 'Previous players'}</button>}
      {list.next !== null && <button type="button" disabled={busy} onClick={() => open(list.edition,list.next!)}>
        {cs ? 'Další hráči' : 'Next players'}</button>}
    </section>}
  </details>
}
