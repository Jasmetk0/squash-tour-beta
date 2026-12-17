import {useState} from 'react'

import type {TourView} from '../../api/calendarTour'
import type {ManagedSavedRow} from '../../api/gen2ManagedTour'
import {inspectPagedRanking, inspectSavedSport, type RankingPage, type SportKind, type SportPage} from '../../api/gen2SavedSport'
import {useLanguage} from '../../i18n/LanguageContext'
import {useManagedOperation} from './managedOperation'

type Mode = SportKind | 'ranking'
type Publication = {ordinal: number, fingerprint: string}
const labels: Record<Mode, readonly [string, string]> = {
  ranking: ['Načíst historický žebříček','Load Saved ranking'],
  publications: ['Historické publikace žebříčku','Saved ranking publications'],
  editions: ['Uložené turnaje','Saved tournaments'],
  players: ['Hráči v uloženém světě','Players in Saved world'],
  'player-rankings': ['Vývoj oficiálního žebříčku hráče','Player’s Official ranking history'],
  seasons: ['Dokončené uložené sezóny','Completed Saved seasons'],
  results: ['Potvrzené výsledky a body','Confirmed results and points'],
  matches: ['Potvrzené zápasy','Confirmed matches'],
}

export function ManagedSavedSport({view,row,locked}: {view: TourView; row: ManagedSavedRow; locked: boolean}): JSX.Element {
  const cs = useLanguage().language === 'cs'
  const operation = useManagedOperation()
  const [selected,setSelected] = useState<{mode: Mode; page: SportPage; item?: string; itemName?: string; publication?: Publication}>()
  const label = (mode: Mode) => labels[mode][cs ? 0 : 1]
  function load(mode: Mode, offset=0, item?: string, publication?: Publication, itemName?: string) {
    void operation.run(async signal => {
      if (mode === 'ranking') {
        const page = await inspectPagedRanking(view,row,offset,signal,publication)
        if (offset > 0 && selected?.mode === 'ranking' && page.fingerprint !== (selected.page as RankingPage).fingerprint) {
          throw new Error('Saved ranking publication changed')
        }
        return page
      }
      return inspectSavedSport(view,row,mode,offset,signal,item)
    }, page => setSelected({mode,page,item,publication,itemName}), () => setSelected(undefined))
  }
  const busy = locked || operation.busy
  const who = (row: Record<string,unknown>, key = 'display_name', id = 'player_id') => String(row[key] ?? row[id])
  return <section aria-label={cs ? 'Historie sportovního stavu' : 'Saved sporting history'}>
    {(['ranking','publications','editions','players','seasons'] as const).map(mode =>
      <button key={mode} type="button" disabled={busy} onClick={() => load(mode)}>{label(mode)}</button>)}
    {operation.error && <p role="alert">{operation.error}</p>}
    {selected && <>
      <h4>{selected.mode === 'ranking' ? (cs ? 'Historický oficiální žebříček' : 'Historical Official ranking') : label(selected.mode)}</h4>
      {selected.itemName && <p>{selected.itemName}</p>}
      {selected.mode === 'ranking' && <p>S{(selected.page as RankingPage).season + 1} · W{(selected.page as RankingPage).week}</p>}
      <p role="status">{selected.page.total ? selected.page.offset + 1 : 0}–{selected.page.offset + selected.page.rows.length} / {selected.page.total}</p>
      {!selected.page.rows.length && <p>{cs ? 'V této revizi zatím nejsou žádné záznamy.' : 'No records at this Saved revision.'}</p>}
      {selected.mode === 'ranking' ? <table>
        <thead><tr><th scope="col">#</th><th scope="col">{cs ? 'Hráč' : 'Player'}</th><th scope="col">{cs ? 'Body' : 'Points'}</th></tr></thead>
        <tbody>{selected.page.rows.map(r => <tr key={String(r.player_id)}><td>{String(r.rank)}</td><td>{who(r)}</td><td>{String(r.points)}</td></tr>)}</tbody>
      </table> : <ul>{selected.page.rows.map((r, i) => <li key={selected.page.offset+i}>
        {selected.mode === 'players' && <button type="button" disabled={busy} onClick={() =>
          load('player-rankings',0,String(r.player_id),undefined,who(r))}>{who(r)}</button>}
        {selected.mode === 'player-rankings' && <>S{Number(r.season_index) + 1} · W{String(r.week)} · {
          r.rank === null ? (cs ? 'Mimo žebříček' : 'Not ranked') : '#' + String(r.rank) + ' · ' + String(r.points)
        }</>}
        {selected.mode === 'seasons' && 'S' + (Number(r.season_index) + 1)}
        {selected.mode === 'publications' && <button type="button" disabled={busy} onClick={() =>
          load('ranking',0,undefined,{ordinal:Number(r.ordinal),fingerprint:String(r.fingerprint)})}>
          S{Number(r.season_index) + 1} · W{String(r.week)}
        </button>}
        {selected.mode === 'editions' && <>{String(r.name)} · S{Number(r.season_index)+1} · W{String(r.week)}{' '}
          {r.confirmed ? (['results','matches'] as const).map(mode => <button key={mode} type="button" disabled={busy}
            onClick={() => load(mode,0,String(r.edition_id))}>{label(mode)}</button>)
            : (cs ? 'Výsledek nepotvrzen' : 'Result unconfirmed')}</>}
        {selected.mode === 'results' && <>{who(r)} · {String(r.stage)} · {Number(r.main_points)+Number(r.qualification_points)}</>}
        {selected.mode === 'matches' && <>{who(r,'player_a_name','player_a_id')} : {who(r,'player_b_name','player_b_id')}
          {' · '}{cs ? 'Vítěz' : 'Winner'}: {who(r,'winner_player_name','winner_player_id')}
          {' · '}{cs ? 'Výměny' : 'Rallies'}: {String(r.rally_count)}</>}
      </li>)}</ul>}
      {selected.page.offset > 0 && <button type="button" disabled={busy} onClick={() =>
        load(selected.mode, Math.max(0,selected.page.offset - (selected.mode === 'player-rankings' ? 8 : 30)),selected.item,selected.publication,selected.itemName)}>
        {cs ? 'Předchozí strana' : 'Previous page'}</button>}
      {selected.page.next !== null && <button type="button" disabled={busy} onClick={() =>
        load(selected.mode, selected.page.next!, selected.item, selected.publication,selected.itemName)}>
        {cs ? 'Další strana' : 'Next page'}</button>}
    </>}
  </section>
}
