import {useState} from 'react'

import type {RankingSelection, SportPage} from '../../api/gen2SavedSport'

type Controls = {cs: boolean; busy: boolean}
export type PlayerPublication = RankingSelection & {name: string}
export type Breakdown = {player: PlayerPublication; page: SportPage & {zeros: number}}

export function PlayerSearch({cs, busy, query, search}: Controls & {
  query?: string; search: (value?: string) => void
}) {
  const [text,setText] = useState(query ?? '')
  return <form role="search" aria-label={cs ? 'Uložení hráči' : 'Saved players'}
    onSubmit={event => {
      event.preventDefault()
      if (!busy) search(text.trim() || undefined)
    }}>
    <label>{cs ? 'Jméno nebo ID hráče' : 'Player name or ID'}{' '}
      <input type="search" maxLength={128} value={text} disabled={busy}
        onChange={event => setText(event.currentTarget.value)}/>
    </label>{' '}
    <button type="submit" disabled={busy}>{cs ? 'Vyhledat' : 'Search players'}</button>
    {query && <button type="button" disabled={busy} onClick={() => search()}>
      {cs ? 'Zrušit filtr' : 'Clear filter'}</button>}
    {query && <p>{cs ? 'Výsledky hledání pro' : 'Results for'} „{query}“</p>}
  </form>
}

export function PlayerHistory({cs,busy,page,playerId,name,show}: Controls & {
  page: SportPage; playerId: string; name: string; show: (player: PlayerPublication) => void
}) {
  return <>
    <p>{cs ? 'Pouze uložené publikace. Chybějící týdny se nedopočítávají.'
      : 'Only recorded publications are shown. Missing weeks are not filled in.'}</p>
    {page.rows.length > 0 && <table>
      <caption>{name}{name !== playerId && ' · ' + playerId}</caption>
      <thead><tr><th scope="col">{cs ? 'Týden' : 'Week'}</th><th scope="col">{cs ? 'Pořadí' : 'Rank'}</th>
        <th scope="col">{cs ? 'Započtené body' : 'Counted points'}</th></tr></thead>
      <tbody>{page.rows.map(r => {
        const season = Number(r.season_index)
        const week = Number(r.week)
        const stamp = 'S' + (season+1) + ' · W' + week
        return <tr key={String(r.ordinal)}>
          <th scope="row">{stamp}</th>
          {r.rank === null ? <td colSpan={2}>{cs ? 'V této publikaci není uveden' : 'Not listed in this publication'}</td>
            : <><td>#{String(r.rank)}</td><td>
              <button type="button" disabled={busy} aria-label={(cs ? 'Rozpis bodů' : 'Points breakdown') + ' ' + stamp}
                onClick={() => show({name, playerId, season, week, ordinal:Number(r.ordinal),
                  fingerprint:String(r.fingerprint), rank:Number(r.rank), points:Number(r.points)})}>
                {String(r.points)}
              </button>
            </td></>}
        </tr>
      })}</tbody>
    </table>}
  </>
}

export function CountedResults({cs,busy,details,changePage,open}: Controls & {
  details: Breakdown; changePage: (offset:number) => void; open: (editionId:string) => void
}) {
  const {player,page} = details
  return <section aria-label={cs ? 'Rozpis započtených bodů' : 'Counted points breakdown'}>
    <h5>{player.name} · #{player.rank} · {player.points} {cs ? 'bodů' : 'points'}</h5>
    <p>S{player.season+1} · W{player.week} · {cs ? 'Disciplinární nuly' : 'Disciplinary zeros'}: {page.zeros}</p>
    <p>{cs ? 'Jen výsledky započtené v této publikaci. Další zápasy najdete v uložených turnajích.'
      : 'Only results counted in this publication. See Saved tournaments for other matches.'}</p>
    {!page.total ? <p>{cs ? 'V této publikaci nebyly započteny žádné turnaje.' : 'No tournaments counted in this publication.'}</p>
      : <ul>{page.rows.map(result => {
        const week = result.completed_week as {season_index: number; week: number}
        const edition = String(result.edition_id)
        return <li key={edition}>{edition} · S{week.season_index+1} · W{week.week}
          {' · '}{cs ? 'Kvalifikace' : 'Qualifying'}: {String(result.qualification_points)}
          {' · '}{cs ? 'Hlavní los' : 'Main draw'}: {String(result.main_points)}{' '}
          <button type="button" disabled={busy} onClick={() => open(edition)}
            aria-label={(cs ? 'Zápasy hráče' : 'Player matches') + ' · ' + edition}>
            {cs ? 'Zápasy hráče' : 'Player matches'}
          </button>
        </li>
      })}</ul>}
    {page.offset > 0 && <button type="button" disabled={busy} onClick={() => changePage(Math.max(0,page.offset-30))}>
      {cs ? 'Předchozí započtené turnaje' : 'Previous counted tournaments'}</button>}
    {page.next !== null && <button type="button" disabled={busy} onClick={() => changePage(page.next!)}>
      {cs ? 'Další započtené turnaje' : 'Next counted tournaments'}</button>}
  </section>
}
