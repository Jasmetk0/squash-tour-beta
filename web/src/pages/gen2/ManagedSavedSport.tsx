import {memo, useState} from 'react'

import type {TourView} from '../../api/calendarTour'
import {
  inspectPagedRanking, inspectRankingContributions, inspectSavedMatchDetails, inspectSavedSport, MATCH_DETAILS_LIMIT, MATCH_RALLIES_LIMIT,
  isMatches, sportPageSize, type ContributionPage, type RankingPage, type RankingPublication, type SavedMatchDetail, type SavedSportRevision, type SportFilter, type SportKind, type SportPage,
} from '../../api/gen2SavedSport'
import {useLanguage} from '../../i18n/LanguageContext'
import {useManagedOperation} from './managedOperation'
import {CountedResults, PlayerHistory, PlayerSearch, type PlayerPublication} from './ManagedPlayerHistory'
import {ManagedPlayerResults} from './ManagedPlayerResults'
import {ManagedPlayerLifecycle} from './ManagedPlayerLifecycle'
import {ManagedRankingMilestones} from './ManagedRankingMilestones'

type Breakdown = {player: PlayerPublication; page: ContributionPage}
type Mode = Exclude<SportKind,'player-rankings'> | 'ranking'
type Selection = {
  mode: Mode; item?: string; itemName?: string; publication?: RankingPublication
  entry?: Record<string,unknown>
  filter?: SportFilter; back?: {selected: SelectedPage; contributions?: Breakdown}
}
type SelectedPage = Selection & {page: SportPage}
const labels: Record<Mode, readonly [string, string]> = {
  ranking: ['Načíst historický žebříček','Load Saved ranking'],
  publications: ['Historické publikace žebříčku','Saved ranking publications'],
  editions: ['Uložené turnaje','Saved tournaments'],
  'entry-editions': ['Zveřejněné přihlášky','Published Entry lists'],
  'entry-applications': ['Zveřejněný seznam hráčů','Published applicants'],
  players: ['Hráči v uloženém světě','Players in Saved world'],
  'player-publications': ['Vývoj oficiálního žebříčku hráče','Player’s Official ranking history'],
  'player-matches': ['Zápasy hráče v turnaji','Player matches in tournament'],
  'player-results': ['Potvrzená turnajová historie','Confirmed tournament history'],
  'player-open-matches': ['Zápasy v dosud nepotvrzených turnajích','Matches in unconfirmed tournaments'],
  'player-lifecycle': ['Kariérní události hráče','Player career events'],
  'player-ranking-milestones': ['Rankingové milníky','Ranking milestones'],
  seasons: ['Dokončené uložené sezóny','Completed Saved seasons'],
  results: ['Potvrzené výsledky a body','Confirmed results and points'],
  matches: ['Potvrzené zápasy','Confirmed matches'],
}

function sameSavedScore(previous: SavedMatchDetail, next: SavedMatchDetail) {
  return previous.season_index === next.season_index && previous.week === next.week
    && previous.termination_reason === next.termination_reason
    && previous.sets_a === next.sets_a && previous.sets_b === next.sets_b
    && previous.games.length === next.games.length && previous.games.every((game, i) => {
      const other = next.games[i]
      return other && game.number === other.number && game.points_a === other.points_a
        && game.points_b === other.points_b && game.ended_by_retirement === other.ended_by_retirement
    })
}

// A page change replaces only the selected match. Keep the other rally
// tables stable while their paging controls follow the current busy state.
const SavedRallies = memo(function SavedRallies({match,left,right,cs}: {
  match:SavedMatchDetail; left:string; right:string; cs:boolean
}) {
  return <table>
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
})

export function ManagedSavedSport({view,row,locked}: {view: TourView; row: SavedSportRevision; locked: boolean}): JSX.Element {
  const cs = useLanguage().language === 'cs'
  const operation = useManagedOperation()
  const [selected,setSelected] = useState<SelectedPage>()
  const [contributions,setContributions] = useState<Breakdown>()
  const [picked,setPicked] = useState<string[]>([])
  const [details,setDetails] = useState<SavedMatchDetail[]>([])
  const label = (mode: Mode) => labels[mode][cs ? 0 : 1]
  function load(selection: Selection, offset=0) {
    const {mode,item,publication,filter} = selection
    setContributions(undefined)
    setPicked([])
    setDetails([])
    void operation.run(async signal => {
      if (mode === 'ranking') {
        // Paging reuses the current selection even on the way back to offset zero.
        // A fresh click on the ranking button starts an independent read.
        const previous = selected?.mode === 'ranking' && selection === selected ? selected.page as RankingPage : undefined
        return inspectPagedRanking(view,row,offset,signal,publication,previous)
      }
      const previous = selection === selected ? selected.page : undefined
      const page = await inspectSavedSport(view,row,mode,offset,signal,item,filter,previous)
      if (mode === 'entry-applications') {
        const expected = selection.entry
        const actual = page.entryPublication
        if (!expected || !actual || expected.season_index !== actual.season_index || expected.week !== actual.week
          || expected.slot !== actual.slot || expected.draw_outcome !== actual.draw_outcome) {
          throw new Error('Saved Entry publication changed')
        }
      }
      return page
    }, page => setSelected({...selection,page}), () => setSelected(undefined))
  }
  function loadContributions(player: PlayerPublication, offset=0, previous?: ContributionPage) {
    setContributions(undefined)
    void operation.run(signal => inspectRankingContributions(view,row,offset,signal,player,previous),
      page => setContributions({player,page}), () => setContributions(undefined))
  }
  function fromRanking(player: Record<string,unknown>) {
    if (selected?.mode !== 'ranking') return
    const publication = selected.page as RankingPage
    loadContributions({name:who(player), playerId:String(player.player_id), rank:Number(player.rank),
      points:Number(player.points), fingerprint:publication.fingerprint, week:publication.week, season:publication.season,
      ordinal:selected.publication?.ordinal})
  }
  function goBack() {
    if (!selected?.back) return
    setPicked([])
    setDetails([])
    operation.clearError()
    setContributions(selected.back.contributions)
    setSelected(selected.back.selected)
  }
  function loadDetails(ids: string[], offset?: number) {
    if (!selected || !isMatches(selected.mode)) return
    const rows = selected.page.rows
    void operation.run(async signal => {
      const loaded = await inspectSavedMatchDetails(view,row,ids,signal,offset ?? 0)
      for (const match of loaded) {
        const previous = details.find(item => item.match_id === match.match_id)
        if ((offset !== undefined && !previous) || (previous && !sameSavedScore(previous, match))) {
          throw new Error('Saved match score or week changed between requests')
        }
        const summary = rows.find(r => r.match_id === match.match_id)
        if (!summary || summary.player_a_id !== match.player_a_id || summary.player_b_id !== match.player_b_id
          || summary.winner_player_id !== match.winner_player_id || summary.rally_count !== match.rally_count
          || (selected.mode === 'player-open-matches' && (summary.season_index !== match.season_index || summary.week !== match.week))) {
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
      <button key={mode} type="button" disabled={busy} onClick={() => load({mode})}>{label(mode)}</button>)}
    {operation.error && <p role="alert">{operation.error}</p>}
    {selected && <>
      <h4>{selected.mode === 'ranking' ? (cs ? 'Historický oficiální žebříček' : 'Historical Official ranking') : label(selected.mode)}</h4>
      {selected.back && <button type="button" disabled={busy} onClick={goBack}>
        {cs ? 'Zpět' : 'Back'} · {label(selected.back.selected.mode)}</button>}
      {selected.mode === 'players' && <PlayerSearch key={selected.filter?.query ?? ''} cs={cs} busy={busy}
        query={selected.filter?.query} search={query => load({mode:'players',filter:{query}})}/>}
      {selected.itemName && selected.mode !== 'player-publications' && selected.mode !== 'player-results' && <p>{selected.itemName}</p>}
      {selected.page.entryPublication && <p>{cs ? 'Zveřejněno po dokončení slotu' : 'Published after slot'}
        {' '}{selected.page.entryPublication.slot} · S{selected.page.entryPublication.season_index + 1}
        {' · W'}{selected.page.entryPublication.week}
        {selected.page.entryPublication.draw_outcome === 'insufficient_applications'
          && (cs ? ' · Příliš málo přihlášek; bez losu.' : ' · Too few applications; no draw.')}</p>}
      {selected.mode === 'ranking' && <p>S{(selected.page as RankingPage).season + 1} · W{(selected.page as RankingPage).week}</p>}
      <p role="status">{selected.page.total ? selected.page.offset + 1 : 0}–{selected.page.offset + selected.page.rows.length} / {selected.page.total}</p>
      {!selected.page.rows.length && <p>{selected.filter?.query
        ? (cs ? 'V této revizi hledání neodpovídá žádný hráč.' : 'No players match this search in this revision.')
        : (cs ? 'Pro tento výběr nejsou v revizi žádné záznamy.' : 'No records for this selection at this Saved revision.')}</p>}
      {selected.mode === 'player-open-matches' && <p>{cs
        ? 'Pouze skutečně odehrané zápasy uložené v globálních slotech; výsledek turnaje ještě nebyl potvrzen.'
        : 'Only played matches Saved in global slots; the tournament result is not yet confirmed.'}</p>}
      {isMatches(selected.mode) && <button type="button" disabled={busy || !picked.length} onClick={() => loadDetails(picked)}>
        {cs ? 'Načíst detaily vybraných zápasů' : 'Load selected match details'} ({picked.length}/{MATCH_DETAILS_LIMIT})
      </button>}
      {selected.mode === 'player-publications' ? <>
        <button type="button" disabled={busy} onClick={() => load({mode:'player-results',
          item:selected.item,itemName:selected.itemName,back:{selected,contributions}})}>{label('player-results')}</button>
        <button type="button" disabled={busy} onClick={() => load({mode:'player-open-matches',
          item:selected.item,itemName:selected.itemName,back:{selected,contributions}})}>{label('player-open-matches')}</button>
        <button type="button" disabled={busy} onClick={() => load({mode:'player-lifecycle',
          item:selected.item,itemName:selected.itemName,back:{selected,contributions}})}>{label('player-lifecycle')}</button>
        <button type="button" disabled={busy} onClick={() => load({mode:'player-ranking-milestones',
          item:selected.item,itemName:selected.itemName,back:{selected,contributions}})}>{label('player-ranking-milestones')}</button>
        <PlayerHistory cs={cs} busy={busy} page={selected.page}
          playerId={selected.item!} name={selected.itemName!} show={loadContributions}/>
      </> : selected.mode === 'player-results' ? <ManagedPlayerResults cs={cs} busy={busy} page={selected.page}
        name={selected.itemName!} open={(edition,name) => load({mode:'player-matches',item:edition,
          itemName:selected.itemName + ' · ' + name,filter:{playerId:selected.item},back:{selected}})}/>
        : selected.mode === 'player-lifecycle' ? <ManagedPlayerLifecycle cs={cs} page={selected.page}/>
        : selected.mode === 'player-ranking-milestones' ? <ManagedRankingMilestones cs={cs} busy={busy}
          page={selected.page} playerId={selected.item!} name={selected.itemName!} show={loadContributions}/>
        : selected.mode === 'ranking' ? <table>
        <thead><tr><th scope="col">#</th><th scope="col">{cs ? 'Hráč' : 'Player'}</th><th scope="col">{cs ? 'Body' : 'Points'}</th></tr></thead>
        <tbody>{selected.page.rows.map(r => <tr key={String(r.player_id)}><td>{String(r.rank)}</td><td>{who(r)}</td><td><button type="button" disabled={busy} onClick={() => fromRanking(r)}
          aria-label={`${cs ? 'Rozpis bodů' : 'Points breakdown'}: ${who(r)}`}>{String(r.points)}</button></td></tr>)}</tbody>
      </table> : <ul>{selected.page.rows.map((r, i) => <li key={selected.page.offset+i}>
        {selected.mode === 'players' && <button type="button" disabled={busy} onClick={() =>
          load({mode:'player-publications', item:String(r.player_id), itemName:who(r), back:{selected}})}>
          {who(r)}{r.display_name != null && ' · ' + String(r.player_id)}</button>}
        {selected.mode === 'seasons' && 'S' + (Number(r.season_index) + 1)}
        {selected.mode === 'publications' && <button type="button" disabled={busy} onClick={() =>
          load({mode:'ranking',publication:{ordinal:Number(r.ordinal),fingerprint:String(r.fingerprint),
            season_index:Number(r.season_index),week:Number(r.week)}})}>
          S{Number(r.season_index) + 1} · W{String(r.week)}
        </button>}
        {selected.mode === 'editions' && <>{String(r.name)} · S{Number(r.season_index)+1} · W{String(r.week)}{' '}
          {r.confirmed ? (['results','matches'] as const).map(mode => <button key={mode} type="button" disabled={busy}
            onClick={() => load({mode,item:String(r.edition_id),itemName:String(r.name)})}>{label(mode)}</button>)
            : (cs ? 'Výsledek nepotvrzen' : 'Result unconfirmed')}</>}
        {selected.mode === 'entry-editions' && <>{String(r.name)} · S{Number(r.season_index)+1} · W{String(r.week)}
          {' · '}{cs ? 'Slot přihlášek' : 'Entry slot'} {String(r.slot)}{' '}
          <button type="button" disabled={busy} onClick={() =>
            load({mode:'entry-applications',item:String(r.edition_id),itemName:String(r.name),entry:r})}
            aria-label={label('entry-applications') + ': ' + String(r.name)}>{label('entry-applications')}</button></>}
        {selected.mode === 'entry-applications' && <>{who(r)} · {r.origin === 'main'
          ? (cs ? 'Přihláška z hlavního okna' : 'Applied in Main Entry window')
          : (cs ? 'Přihláška z kvalifikačního okna' : 'Applied in Qualification Entry window')}
          {' · '}{r.status === 'confirmed' ? (cs ? 'Potvrzená přihláška' : 'Confirmed application')
            : (cs ? 'Předběžná přihláška' : 'Provisional application')}</>}
        {selected.mode === 'results' && <>{who(r)} · {String(r.stage)} · {Number(r.main_points)+Number(r.qualification_points)}{' '}
          <button type="button" disabled={busy} onClick={() => load({mode:'player-matches',item:selected.item,
            itemName:who(r) + ' · ' + selected.itemName,filter:{playerId:String(r.player_id)},back:{selected}})}>
            {cs ? 'Zápasy hráče' : 'Player matches'} · {who(r)}</button></>}
        {selected.mode === 'player-open-matches' && <p>{String(r.edition_name)} · S{Number(r.season_index)+1} · W{String(r.week)}
          {' · '}Slot {String(r.slot)}</p>}
        {isMatches(selected.mode) && <><label>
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
      {contributions && <CountedResults cs={cs} busy={busy} details={contributions}
        changePage={offset => loadContributions(contributions.player,offset,contributions.page)}
        open={edition => load({mode:'player-matches',item:edition,itemName:contributions.player.name + ' · ' + edition,
          filter:{playerId:contributions.player.playerId},back:{selected,contributions}})}/>}
      {isMatches(selected.mode) && details.map(match => {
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
          <SavedRallies match={match} left={left} right={right} cs={cs}/>
          {match.rally_offset > 0 && <button type="button" disabled={busy}
            onClick={() => loadDetails([match.match_id],Math.max(0,match.rally_offset - MATCH_RALLIES_LIMIT))}>
            {cs ? 'Předchozí výměny' : 'Previous rallies'}</button>}
          {nextOffset !== null && <button type="button" disabled={busy}
            onClick={() => loadDetails([match.match_id],nextOffset)}>
            {cs ? 'Další výměny' : 'Next rallies'}</button>}
        </article>
      })}
      {selected.page.offset > 0 && <button type="button" disabled={busy} onClick={() =>
        load(selected,Math.max(0,selected.page.offset - sportPageSize(selected.mode)))}>
        {cs ? 'Předchozí strana' : 'Previous page'}</button>}
      {selected.page.next !== null && <button type="button" disabled={busy} onClick={() =>
        load(selected,selected.page.next!)}>
        {cs ? 'Další strana' : 'Next page'}</button>}
    </>}
  </section>
}
