import type {EditionEvidence} from '../../api/gen2ClosedSeasons'

type Props = {
  cs: boolean
  title: string
  matches: EditionEvidence['matches']
  who: (id:string) => string
}

function countRallies(matches:Props['matches']) {
  const seen = new Set<string>()
  let total = 0
  for (const match of matches) {
    if (!match || typeof match.match_id !== 'string' || !match.match_id || seen.has(match.match_id)
      || typeof match.player_a_id !== 'string' || !match.player_a_id
      || typeof match.player_b_id !== 'string' || !match.player_b_id
      || match.player_a_id === match.player_b_id
      || (match.winner_player_id !== match.player_a_id && match.winner_player_id !== match.player_b_id)
      || !Number.isSafeInteger(match.slot) || match.slot < 1
      || !Number.isSafeInteger(match.rally_count) || match.rally_count < 0) return null
    seen.add(match.match_id)
    total += match.rally_count
  }
  return Number.isSafeInteger(total) ? total : null
}

/** Use the exact same rows for the total and the detail in the current tour and a reopened season. */
export function ManagedPlayedMatches({cs,title,matches,who}:Props) {
  const total = countRallies(matches)
  if (total == null) return <p role="alert">{cs ? 'Neplatná historie zápasů' : 'Invalid match history'}</p>
  return <div data-played-matches>
    <p>
      <span data-played-count>{cs ? 'Odehrané zápasy' : 'Played matches'}: {matches.length}</span>
      {' · '}<span data-rallies>{cs ? 'Výměny' : 'Rallies'}: {total}</span>
    </p>
    <table>
      <caption>{title}</caption>
      <thead><tr><th scope="col">Slot</th><th scope="col">{cs ? 'Zápas' : 'Match'}</th>
        <th scope="col">{cs ? 'Vítěz' : 'Winner'}</th><th scope="col">{cs ? 'Výměny' : 'Rallies'}</th></tr></thead>
      <tbody>{matches.map(match => <tr key={match.match_id}>
        <td>{match.slot}</td><td>{who(match.player_a_id)} : {who(match.player_b_id)}</td>
        <td>{who(match.winner_player_id)}</td><td>{match.rally_count}</td>
      </tr>)}</tbody>
    </table>
  </div>
}
