import {useState} from 'react'

import {readClosedEdition, readDeferredSeasons, type ClosedEdition, type EditionEvidence} from '../../api/gen2ClosedSeasons'
import type {ManagedTour} from '../../api/gen2ManagedTour'
import {SectionCard} from '../../components/RunScopedUi'
import {GroupTieDecisions} from './ManagedGroupTie'
import {useManagedOperation} from './managedOperation'

/** Matches of finished tournaments are read only after an Edition is opened. */
export function ManagedClosedSeasons({current, names, cs}: {
  current:ManagedTour; names:Map<string,string>; cs:boolean
}): JSX.Element | null {
  const seasons = readDeferredSeasons(current.view)
  const operation = useManagedOperation()
  const [picked, setPicked] = useState<number>()
  const [opened, setOpened] = useState<{edition:ClosedEdition; evidence:EditionEvidence}>()
  if (!seasons.length) return null
  const season = seasons.find(row => row.season_index === picked) ?? seasons[seasons.length - 1]
  const who = (id:string) => names.get(id) ?? id
  function open(edition:ClosedEdition) {
    setOpened(undefined)
    void operation.run(signal => readClosedEdition(current, edition.edition_id, signal),
      evidence => setOpened({edition, evidence}))
  }
  return <SectionCard title={cs ? 'Dokončené turnaje' : 'Finished tournaments'}>
    <p>{cs ? 'Zápasy dokončených turnajů se načtou a ověří až po otevření turnaje.'
      : 'Matches of finished tournaments are loaded and verified when you open a tournament.'}</p>
    <label>{cs ? 'Sezóna' : 'Season'}{' '}
      <select value={season.season_index} disabled={operation.busy} onChange={event => {
        setPicked(Number(event.target.value)); setOpened(undefined); operation.clearError()
      }}>
        {[...seasons].reverse().map(row => <option key={row.season_index} value={row.season_index}>
          S{row.season_index + 1} · {cs ? 'turnaje' : 'tournaments'}: {row.editions.length}</option>)}
      </select>
    </label>
    <ul aria-label={cs ? 'Turnaje sezóny' : 'Tournaments of the season'}>
      {season.editions.map(edition => <li key={edition.edition_id}>
        <button type="button" disabled={operation.busy} onClick={() => open(edition)}>W{edition.week} · {edition.name}</button>
      </li>)}
    </ul>
    {operation.busy && <p role="status">{cs ? 'Načítám a ověřuji zápasy…' : 'Loading and verifying matches…'}</p>}
    {operation.error && <p role="alert">{operation.error}</p>}
    {opened && <section aria-label={opened.edition.name}>
      <table>
        <caption>{opened.edition.name}</caption>
        <thead><tr><th scope="col">Slot</th><th scope="col">{cs ? 'Zápas' : 'Match'}</th>
          <th scope="col">{cs ? 'Vítěz' : 'Winner'}</th><th scope="col">{cs ? 'Výměny' : 'Rallies'}</th></tr></thead>
        <tbody>{opened.evidence.matches.map(match => <tr key={match.match_id}>
          <td>{match.slot}</td><td>{who(match.player_a_id)} : {who(match.player_b_id)}</td>
          <td>{who(match.winner_player_id)}</td><td>{match.rally_count}</td>
        </tr>)}</tbody>
      </table>
      <GroupTieDecisions decisions={opened.evidence.group_tie_decisions} edition={opened.edition.name} names={names} cs={cs}/>
      <ul aria-label={cs ? 'Body za turnaj' : 'Tournament points'}>{opened.evidence.results.map(result => <li key={result.player_id}>
        {who(result.player_id)}: {result.main_points + result.qualification_points}
      </li>)}</ul>
    </section>}
  </SectionCard>
}
