import type {SportPage} from '../../api/gen2SavedSport'
import type {PlayerPublication} from './ManagedPlayerHistory'

type Props = {cs:boolean; busy:boolean; page:SportPage; playerId:string; name:string;
  show:(player:PlayerPublication) => void}

const stamp = (position:{season_index:number; week:number}) =>
  'S' + (position.season_index+1) + ' · W' + position.week

function milestoneLabel(cs:boolean,row:Record<string,unknown>,threshold:number) {
  const best = row.event === 'first_recorded_rank'
    ? (cs ? 'První evidované pořadí' : 'First recorded rank')
    : (cs ? 'Nové evidované maximum' : 'New recorded career best')
  return row.first_top_rank ? best + (cs ? ' · První evidovaný vstup do Top ' : ' · First recorded Top ') + threshold : best
}

export function ManagedRankingMilestones({cs,busy,page,playerId,name,show}:Props) {
  const coverage = page.rankingCoverage!
  return <section aria-label={cs ? 'Evidované rankingové milníky' : 'Recorded ranking milestones'}>
    <p>{cs ? 'Neznámá minulost před první uloženou publikací se nedopočítává.'
      : 'History before the first recorded publication is unknown.'}</p>
    {coverage.first_publication && coverage.last_publication && <p>
      {stamp(coverage.first_publication)} – {stamp(coverage.last_publication)}
      {' · '}{coverage.publication_count} {cs ? 'publikací' : 'publications'}</p>}
    {page.rows.length > 0 && <ul>{page.rows.map(row => {
      const selection = {playerId,name,rank:Number(row.rank),points:Number(row.points),
        season:Number(row.season_index),week:Number(row.week),ordinal:Number(row.ordinal),fingerprint:String(row.fingerprint)}
      return <li key={selection.ordinal}>
        {stamp({season_index:selection.season,week:selection.week})} · {milestoneLabel(cs,row,coverage.top_rank_threshold)}
        {' · #'}{selection.rank}{' '}
        <button type="button" disabled={busy} onClick={() => show(selection)}
          aria-label={(cs ? 'Rozpis bodů' : 'Points breakdown') + ' ' + stamp({season_index:selection.season,week:selection.week})}>
          {selection.points} {cs ? 'bodů' : 'points'}
        </button>
      </li>
    })}</ul>}
  </section>
}
