import {useState} from 'react'

import type {TourView} from '../../api/calendarTour'
import type {ManagedSavedRow} from '../../api/gen2ManagedTour'
import {
  inspectPagedRanking, inspectRankingContributions, inspectSavedMatchDetails, inspectSavedSport, MATCH_DETAILS_LIMIT, MATCH_RALLIES_LIMIT,
  type RankingPage, type SavedMatchDetail, type SportKind, type SportPage,
} from '../../api/gen2SavedSport'
import {useLanguage} from '../../i18n/LanguageContext'
import {useManagedOperation} from './managedOperation'

type Mode = SportKind | 'ranking'
type Publication = {ordinal: number, fingerprint: string}
const labels: Record<Mode, readonly [string, string]> = {
  ranking: ['Načíst historický žebříček','Load Saved ranking'],
  publications: ['Historické publikace žebříčku','Saved ranking publications'],
  editions: ['Uložené turnaje','Saved tournaments'],
  'entry-editions': ['Zveřejněné přihlášky','Published Entry lists'],
  'entry-applications': ['Zveřejněný seznam hráčů','Published applicants'],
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
  const [contributions,setContributions] = useState<{player: Record<string,unknown>; page: SportPage & {zeros: number}}>()
  const [picked,setPicked] = useState<string[]>([])
  const [details,setDetails] = useState<SavedMatchDetail[]>([])
  const label = (mode: Mode) => labels[mode][cs ? 0 : 1]
  function load(mode: Mode, offset=0, item?: string, publication?: Publication, itemName?: string) {
    setContributions(undefined)
    setPicked([])
    setDetails([])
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
  function loadContributions(player: Record<string,unknown>, offset=0) {
    if (selected?.mode !== 'ranking') return
    const publication = selected.page as RankingPage
    setContributions(undefined)
    void operation.run(signal => inspectRankingContributions(view,row,offset,signal,{
      playerId:String(player.player_id), rank:Number(player.rank), points:Number(player.points),
      fingerprint:publication.fingerprint, week:publication.week, season:publication.season,
      ordinal:selected.publication?.ordinal,
    }), page => setContributions({player,page}), () => setContributions(undefined))
  }
  function loadDetails(ids: string[], offset?: number) {
    if (selected?.mode !== 'matches') return
    const rows = selected.page.rows
    void operation.run(async signal => {
      const loaded = await inspectSavedMatchDetails(view,row,ids,signal,offset ?? 0)
      for (const match of loaded) {
        const summary = rows.find(r => r.match_id === match.match_id)
        if (!summary || summary.player_a_id !== match.player_a_id || summary.player_b_id !== match.player_b_id
          || summary.winner_player_id !== match.winner_player_id || summary.rally_count !== match.rally_count) {
          throw new Error('Saved match detail differs from the selected match')
        }
      }
      return loaded
    }, loaded => setDetails(current => offset !== undefined ? current.map(item => item.match_id === ids[0] ? loaded[0] : item) : loaded),
      () => setDetails([]))
  }
  const busy = locked || operation.busy
  const who = (row: Record<string,unknown>, key = 'display_name', id = 'player_id') => String(row[key] ?? row[id])
  return <section aria-label={cs ? 'Historie sportovního stavu' : 'Saved sporting history'}>
    {(['ranking','publications','editions','entry-editions','players','seasons'] as const).map(mode =>
      <button key={mode} type="button" disabled={busy} onClick={() => load(mode)}>{label(mode)}</button>)}
    {operation.error && <p role="alert">{operation.error}</p>}
    {selected && <>
      <h4>{selected.mode === 'ranking' ? (cs ? 'Historický oficiální žebříček' : 'Historical Official ranking') : label(selected.mode)}</h4>
      {selected.itemName && <p>{selected.itemName}</p>}
      {selected.page.entryPublication && <p>{cs ? 'Zveřejněno po dokončení slotu' : 'Published after slot'}
        {' '}{selected.page.entryPublication.slot} · S{selected.page.entryPublication.season_index + 1}
        {' · W'}{selected.page.entryPublication.week}
        {selected.page.entryPublication.draw_outcome === 'insufficient_applications'
          && (cs ? ' · Příliš málo přihlášek; bez losu.' : ' · Too few applications; no draw.')}</p>}
      {selected.mode === 'ranking' && <p>S{(selected.page as RankingPage).season + 1} · W{(selected.page as RankingPage).week}</p>}
      <p role="status">{selected.page.total ? selected.page.offset + 1 : 0}–{selected.page.offset + selected.page.rows.length} / {selected.page.total}</p>
      {!selected.page.rows.length && <p>{cs ? 'V této revizi zatím nejsou žádné záznamy.' : 'No records at this Saved revision.'}</p>}
      {selected.mode === 'matches' && <button type="button" disabled={busy || !picked.length} onClick={() => loadDetails(picked)}>
        {cs ? 'Načíst detaily vybraných zápasů' : 'Load selected match details'} ({picked.length}/{MATCH_DETAILS_LIMIT})
      </button>}
      {selected.mode === 'ranking' ? <table>
        <thead><tr><th scope="col">#</th><th scope="col">{cs ? 'Hráč' : 'Player'}</th><th scope="col">{cs ? 'Body' : 'Points'}</th></tr></thead>
        <tbody>{selected.page.rows.map(r => <tr key={String(r.player_id)}><td>{String(r.rank)}</td><td>{who(r)}</td><td><button type="button" disabled={busy} onClick={() => loadContributions(r)}
          aria-label={`${cs ? 'Rozpis bodů' : 'Points breakdown'}: ${who(r)}`}>{String(r.points)}</button></td></tr>)}</tbody>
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
        {selected.mode === 'entry-editions' && <>{String(r.name)} · S{Number(r.season_index)+1} · W{String(r.week)}
          {' · '}{cs ? 'Slot přihlášek' : 'Entry slot'} {String(r.slot)}{' '}
          <button type="button" disabled={busy} onClick={() =>
            load('entry-applications',0,String(r.edition_id),undefined,String(r.name))}
            aria-label={label('entry-applications') + ': ' + String(r.name)}>{label('entry-applications')}</button></>}
        {selected.mode === 'entry-applications' && <>{who(r)} · {r.origin === 'main'
          ? (cs ? 'Přihláška z hlavního okna' : 'Applied in Main Entry window')
          : (cs ? 'Přihláška z kvalifikačního okna' : 'Applied in Qualification Entry window')}
          {' · '}{r.status === 'confirmed' ? (cs ? 'Potvrzená přihláška' : 'Confirmed application')
            : (cs ? 'Předběžná přihláška' : 'Provisional application')}</>}
        {selected.mode === 'results' && <>{who(r)} · {String(r.stage)} · {Number(r.main_points)+Number(r.qualification_points)}</>}
        {selected.mode === 'matches' && <><label>
          <input type="checkbox" checked={picked.includes(String(r.match_id))}
            disabled={busy || (picked.length >= MATCH_DETAILS_LIMIT && !picked.includes(String(r.match_id)))}
            onChange={event => {
              const checked = event.currentTarget.checked
              const id = String(r.match_id)
              setPicked(previous => checked
                ? (previous.length < MATCH_DETAILS_LIMIT && !previous.includes(id) ? [...previous,id] : previous)
                : previous.filter(item => item !== id))
            }}/>
          {who(r,'player_a_name','player_a_id')} : {who(r,'player_b_name','player_b_id')}
          </label>
          {' · '}{cs ? 'Vítěz' : 'Winner'}: {who(r,'winner_player_name','winner_player_id')}
          {' · '}{cs ? 'Výměny' : 'Rallies'}: {String(r.rally_count)}</>}
      </li>)}</ul>}
      {selected.mode === 'ranking' && contributions && <section aria-label={cs ? 'Rozpis započtených bodů' : 'Counted points breakdown'}>
        <h5>{who(contributions.player)} · #{String(contributions.player.rank)} · {String(contributions.player.points)} {cs ? 'bodů' : 'points'}</h5>
        <p>{cs ? 'Disciplinární nuly' : 'Disciplinary zeros'}: {contributions.page.zeros}</p>
        {!contributions.page.total ? <p>{cs ? 'V této publikaci nebyly započteny žádné turnaje.' : 'No tournaments counted in this publication.'}</p>
          : <ul>{contributions.page.rows.map(result => {
              const week = result.completed_week as {season_index: number; week: number}
              return <li key={String(result.edition_id)}>{String(result.edition_id)} · S{week.season_index+1} · W{week.week}
                {' · '}{cs ? 'Kvalifikace' : 'Qualifying'}: {String(result.qualification_points)}
                {' · '}{cs ? 'Hlavní los' : 'Main draw'}: {String(result.main_points)}</li>
            })}</ul>}
        {contributions.page.offset > 0 && <button type="button" disabled={busy} onClick={() =>
          loadContributions(contributions.player,Math.max(0,contributions.page.offset-30))}>
          {cs ? 'Předchozí započtené turnaje' : 'Previous counted tournaments'}</button>}
        {contributions.page.next !== null && <button type="button" disabled={busy} onClick={() =>
          loadContributions(contributions.player,contributions.page.next!)}>
          {cs ? 'Další započtené turnaje' : 'Next counted tournaments'}</button>}
      </section>}
      {selected.mode === 'matches' && details.map(match => {
        const summary = selected.page.rows.find(r => r.match_id === match.match_id)
        const left = summary ? who(summary,'player_a_name','player_a_id') : match.player_a_id
        const right = summary ? who(summary,'player_b_name','player_b_id') : match.player_b_id
        const nextOffset = match.next_rally_offset
        return <article key={match.match_id}>
          <h5>{left} {match.sets_a} : {match.sets_b} {right}</h5>
          <p>S{match.season_index + 1} · W{match.week} · {match.rally_count} {cs ? 'výměn' : 'rallies'}</p>
          {match.games.length > 0 && <ul aria-label={cs ? 'Výsledky her' : 'Game scores'}>
            {match.games.map(game => <li key={game.number}>{cs ? 'Hra' : 'Game'} {game.number}: {game.points_a} : {game.points_b}{game.ended_by_retirement && (cs ? ' (skreč)' : ' (retirement)')}</li>)}
          </ul>}
          <table>
            <caption>{cs ? 'Uložené výměny zápasu' : 'Saved match rallies'}: {left} : {right}</caption>
            <thead><tr><th scope="col">#</th><th scope="col">{cs ? 'Set' : 'Game'}</th>
              <th scope="col">{cs ? 'Vítěz výměny' : 'Rally winner'}</th>
              <th scope="col">{cs ? 'Skóre' : 'Score'}</th>
              <th scope="col">{cs ? 'Rozhodnutí' : 'Call'}</th></tr></thead>
            <tbody>{match.rallies.map(rally => <tr key={rally.event_hash}>
              <td>{rally.index}</td><td>{rally.set}</td>
              <td>{rally.winner_player_id === match.player_a_id ? left : rally.winner_player_id === match.player_b_id ? right : '—'}</td>
              <td>{rally.points_a} : {rally.points_b}</td><td>{rally.call}</td>
            </tr>)}</tbody>
          </table>
          {match.rally_offset > 0 && <button type="button" disabled={busy}
            onClick={() => loadDetails([match.match_id],Math.max(0,match.rally_offset - MATCH_RALLIES_LIMIT))}>
            {cs ? 'Předchozí výměny' : 'Previous rallies'}</button>}
          {nextOffset !== null && <button type="button" disabled={busy}
            onClick={() => loadDetails([match.match_id],nextOffset)}>
            {cs ? 'Další výměny' : 'Next rallies'}</button>}
        </article>
      })}
      {selected.page.offset > 0 && <button type="button" disabled={busy} onClick={() =>
        load(selected.mode, Math.max(0,selected.page.offset - (selected.mode === 'player-rankings' ? 8 : 30)),selected.item,selected.publication,selected.itemName)}>
        {cs ? 'Předchozí strana' : 'Previous page'}</button>}
      {selected.page.next !== null && <button type="button" disabled={busy} onClick={() =>
        load(selected.mode, selected.page.next!, selected.item, selected.publication,selected.itemName)}>
        {cs ? 'Další strana' : 'Next page'}</button>}
    </>}
  </section>
}
