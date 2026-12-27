import {useState} from 'react'

import type {RankingSelection, SportPage} from '../../api/gen2SavedSport'

type Controls = {cs: boolean; busy: boolean}
export type PlayerPublication = RankingSelection & {name: string}
export type Breakdown = {player: PlayerPublication; page: SportPage & {zeros: number}}

export function PlayerSearch({cs, busy, query, search}: Controls & {
  query?: string; search: (value?: string) => void
}) {
  const [text,setText] = useState(query ?? '')
  const copy = cs
    ? {title:'Uložení hráči', field:'Jméno nebo ID hráče', submit:'Vyhledat', clear:'Zrušit filtr', results:'Výsledky hledání pro'}
    : {title:'Saved players', field:'Player name or ID', submit:'Search players', clear:'Clear filter', results:'Results for'}
  return <form role="search" aria-label={copy.title}
    onSubmit={event => {
      event.preventDefault()
      if (!busy) search(text.trim() || undefined)
    }}>
    <label>{copy.field}{' '}
      <input type="search" maxLength={128} value={text} disabled={busy}
        onChange={event => setText(event.currentTarget.value)}/>
    </label>{' '}
    <button type="submit" disabled={busy}>{copy.submit}</button>
    {query && <>
      <button type="button" disabled={busy} onClick={() => search()}>
        {copy.clear}</button>
      <p>{copy.results} „{query}“</p>
    </>}
  </form>
}

type PlayerContext = Controls & {playerId: string; name: string; show: (player: PlayerPublication) => void}

function PublicationRow({cs,busy,playerId,name,show,row}: PlayerContext & {row: Record<string,unknown>}) {
  const season = Number(row.season_index)
  const week = Number(row.week)
  const stamp = 'S' + (season+1) + ' · W' + week
  return <tr>
    <th scope="row">{stamp}</th>
    {row.rank === null ? <td colSpan={2}>{cs ? 'V této publikaci není uveden' : 'Not listed in this publication'}</td>
      : <><td>#{String(row.rank)}</td><td>
        <button type="button" disabled={busy} aria-label={(cs ? 'Rozpis bodů' : 'Points breakdown') + ' ' + stamp}
          onClick={() => show({name, playerId, season, week, ordinal:Number(row.ordinal),
            fingerprint:String(row.fingerprint), rank:Number(row.rank), points:Number(row.points)})}>
          {String(row.points)}
        </button>
      </td></>}
  </tr>
}

export function PlayerHistory({page,...player}: PlayerContext & {page: SportPage}) {
  const {name,playerId,cs} = player
  return <>
    <p>{cs ? 'Pouze uložené publikace. Chybějící týdny se nedopočítávají.'
      : 'Only recorded publications are shown. Missing weeks are not filled in.'}</p>
    {page.rows.length > 0 && <table>
      <caption>{name}{name !== playerId && ' · ' + playerId}</caption>
      <thead><tr><th scope="col">{cs ? 'Týden' : 'Week'}</th><th scope="col">{cs ? 'Pořadí' : 'Rank'}</th>
        <th scope="col">{cs ? 'Započtené body' : 'Counted points'}</th></tr></thead>
      <tbody>{page.rows.map(row => <PublicationRow key={String(row.ordinal)} {...player} row={row}/>)}</tbody>
    </table>}
  </>
}

type ResultControls = Controls & {open: (editionId:string) => void}

function CountedResult({cs,busy,open,result}: ResultControls & {result: Record<string,unknown>}) {
  const week = result.completed_week as {season_index: number; week: number}
  const edition = String(result.edition_id)
  const label = cs ? 'Zápasy hráče' : 'Player matches'
  return <li>{edition} · S{week.season_index+1} · W{week.week}
    {' · '}{cs ? 'Kvalifikace' : 'Qualifying'}: {String(result.qualification_points)}
    {' · '}{cs ? 'Hlavní los' : 'Main draw'}: {String(result.main_points)}{' '}
    <button type="button" disabled={busy} onClick={() => open(edition)} aria-label={label + ' · ' + edition}>
      {label}
    </button>
  </li>
}

function ResultPaging({cs,busy,page,changePage}: Controls & {page: SportPage; changePage: (offset:number) => void}) {
  return <>
    {page.offset > 0 && <button type="button" disabled={busy} onClick={() => changePage(Math.max(0,page.offset-30))}>
      {cs ? 'Předchozí započtené turnaje' : 'Previous counted tournaments'}</button>}
    {page.next !== null && <button type="button" disabled={busy} onClick={() => changePage(page.next!)}>
      {cs ? 'Další započtené turnaje' : 'Next counted tournaments'}</button>}
  </>
}

export function CountedResults({cs,busy,details,changePage,open}: ResultControls & {
  details: Breakdown; changePage: (offset:number) => void
}) {
  const {player,page} = details
  return <section aria-label={cs ? 'Rozpis započtených bodů' : 'Counted points breakdown'}>
    <h5>{player.name} · #{player.rank} · {player.points} {cs ? 'bodů' : 'points'}</h5>
    <p>S{player.season+1} · W{player.week} · {cs ? 'Disciplinární nuly' : 'Disciplinary zeros'}: {page.zeros}</p>
    <p>{cs ? 'Jen výsledky započtené v této publikaci. Další zápasy najdete v uložených turnajích.'
      : 'Only results counted in this publication. See Saved tournaments for other matches.'}</p>
    {!page.total ? <p>{cs ? 'V této publikaci nebyly započteny žádné turnaje.' : 'No tournaments counted in this publication.'}</p>
      : <ul>{page.rows.map(result => <CountedResult key={String(result.edition_id)}
          cs={cs} busy={busy} open={open} result={result}/>)}</ul>}
    <ResultPaging page={page} cs={cs} busy={busy} changePage={changePage}/>
  </section>
}
