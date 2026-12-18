import {useEffect, useState} from 'react'
import {Link} from 'react-router-dom'

import {managedBranchPage, type TourProfile} from '../../api/gen2Managed'
import {inspectManagedAction} from '../../api/gen2ManagedActionRead'
import {SectionCard} from '../../components/RunScopedUi'
import {useLanguage} from '../../i18n/LanguageContext'
import {useManagedOperation} from './managedOperation'

type Props = {run: string; branch: string; profile: TourProfile}

function selectDisplay(loaded: Awaited<ReturnType<typeof inspectManagedAction>>, profile: TourProfile) {
  const {inspection} = loaded
  if (!inspection.ready || !('editionEvidence' in loaded)) return null
  const editions = new Map<string, string>()
  const candidates = profile.entryPortfolio ?? profile.campaign?.flatMap(window => window.editions)
    ?? [{edition_id:profile.edition_id, label:profile.label}]
  for (const edition of candidates) editions.set(edition.edition_id, edition.label)
  for (const {edition} of inspection.authority.state.editions) {
    if (editions.has(edition.edition_id)) editions.set(edition.edition_id, edition.name)
  }
  const names = new Map(inspection.authority.players.map(player => [player.player_id, player.name]))
  const slot = loaded.nextSlot
  const matches = slot?.matches.filter(match => editions.has(match.edition_id)) ?? []
  const nextSlot = slot && matches.length ? {number:slot.number, matches,
    blocked:Boolean(slot.blockers?.length || slot.conflicts?.length)} : null
  const editionEvidence = [...editions].flatMap(([id, name]) => {
    const evidence = loaded.editionEvidence.get(id)
    return evidence && (evidence.matches.length || evidence.results.length) ? [{id, name, ...evidence}] : []
  })
  return {week:inspection.week, saved:inspection.saved, ranking:inspection.currentRanking, names, editions,
    nextSlot, editionEvidence}
}

export function ManagedTourInspectionReadOnly(props: Props): JSX.Element {
  const {run, branch, profile} = props
  return <ReadOnlyPosition key={JSON.stringify([run, branch, profile.id])} {...props} />
}

function ReadOnlyPosition({run, branch, profile}: Props): JSX.Element {
  const cs = useLanguage().language === 'cs'
  const {run: operate, busy, error} = useManagedOperation()
  const [display, setDisplay] = useState<ReturnType<typeof selectDisplay>>()
  function reload() {
    void operate(async signal => {
      setDisplay(undefined)
      return selectDisplay(await inspectManagedAction({run, branch}, signal), profile)
    }, setDisplay)
  }
  useEffect(reload, [run, branch, profile])
  const who = (id: string | null) => id === null ? '—' : display?.names.get(id) ?? id

  return <SectionCard title={cs ? 'Prohlídka stavu bez úprav' : 'Read-only inspection'}>
    <button type="button" onClick={reload} disabled={busy}>{cs ? 'Načíst znovu' : 'Reload read-only view'}</button>
    {' '}<Link to={managedBranchPage(run, branch)}>{cs ? 'Otevřít plné ovládání' : 'Open full controls'}</Link>
    {busy && <p role="status">{cs ? 'Načítám aktuální stav…' : 'Loading current position…'}</p>}
    {error && <p role="alert">{cs ? 'Aktuální stav se nepodařilo ověřit.' : 'Could not verify the current position.'}</p>}
    {display === null && <p>{cs ? 'Aktuální sportovní stav zatím není dostupný.' : 'The current sporting position is not available.'}</p>}
    {display && <>
      <p>S{display.week.season_index + 1} · W{display.week.week} · {display.saved
        ? (cs ? 'Uloženo' : 'Saved') : (cs ? 'Pracovní verze' : 'Working Draft')}</p>
      <h3>{cs ? 'Aktuální žebříček' : 'Current ranking'}</h3>
      <p>S{display.ranking.week.season_index + 1} · W{display.ranking.week.week} · Best {display.ranking.policy.best_n}</p>
      <table>
        <thead><tr><th scope="col">#</th><th scope="col">{cs ? 'Hráč' : 'Player'}</th>
          <th scope="col">{cs ? 'Body' : 'Points'}</th></tr></thead>
        <tbody>{display.ranking.rows.map(row => <tr key={row.player_id}>
          <td>{row.rank}</td><td>{who(row.player_id)}</td><td>{row.points}</td>
        </tr>)}</tbody>
      </table>
      {display.nextSlot && <>
        <h3>{cs ? 'Nejbližší slot' : 'Next slot'} {display.nextSlot.number}</h3>
        {display.nextSlot.blocked && <p role="status">{cs
          ? 'Slot má konflikt nebo nedořešenou podmínku. Zobrazení neznamená, že se dá odehrát.'
          : 'This slot has a conflict or an unresolved condition. This is not clearance to play.'}</p>}
        <ul>{display.nextSlot.matches.map(match => <li key={match.match_id}>
          {display.editions.get(match.edition_id)}: {who(match.player_a_id)} : {who(match.player_b_id)}
        </li>)}</ul>
      </>}
      {display.editionEvidence.map(edition => <section key={edition.id}>
        <h3>{edition.name}</h3>
        {!!edition.matches.length && <>
          <h4>{cs ? 'Odehrané zápasy' : 'Played matches'}</h4>
          <ul>{edition.matches.map(match => <li key={match.match_id}>
            {match.slot === null ? '' : `Slot ${match.slot} · `}{who(match.player_a_id)} : {who(match.player_b_id)}
            {' · '}{cs ? 'Vítěz' : 'Winner'}: {who(match.winner_player_id)}
            {' · '}{cs ? 'Výměny' : 'Rallies'}: {match.rally_count}
          </li>)}</ul>
        </>}
        {!!edition.results.length && <>
          <h4>{cs ? 'Body za turnaj' : 'Tournament points'}</h4>
          <ul>{edition.results.map(row => <li key={row.player_id}>
            {who(row.player_id)}: {row.main_points + row.qualification_points}
          </li>)}</ul>
        </>}
      </section>)}
    </>}
  </SectionCard>
}
