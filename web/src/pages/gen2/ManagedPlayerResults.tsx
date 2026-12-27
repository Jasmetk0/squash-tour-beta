import type {SportPage} from '../../api/gen2SavedSport'

type Props = {cs: boolean; busy: boolean; open: (editionId: string, name: string) => void}

const stageNames: Record<string,readonly [string,string]> = {
  champion: ['Vítěz','Champion'],
  finalist: ['Finalista','Finalist'],
  semifinal: ['Semifinále','Semifinal'],
  quarterfinal: ['Čtvrtfinále','Quarterfinal'],
  qualification_winner: ['Postup z kvalifikace','Qualification winner'],
  qualification_final: ['Finále kvalifikace','Qualification final'],
  qualification_semifinal: ['Semifinále kvalifikace','Qualification semifinal'],
  qualification_round: ['Kolo kvalifikace','Qualification round'],
  round_of_16: ['Osmifinále','Round of 16'],
  round_of_32: ['Kolo 32 hráčů','Round of 32'],
  round_of_64: ['Kolo 64 hráčů','Round of 64'],
  round_of_128: ['Kolo 128 hráčů','Round of 128'],
  main_draw_participant: ['Účast v hlavní soutěži','Main draw participant'],
}

function resultStage(row: Record<string,unknown>, cs: boolean) {
  if (row.stage === null) return cs ? 'Umístění nedoloženo' : 'Placement not recorded'
  const stage = String(row.stage)
  return stageNames[stage]?.[cs ? 0 : 1] ?? stage
}

function Award({row,cs}: {row: Record<string,unknown>; cs: boolean}) {
  if (!row.ranked) return <p>{cs ? 'Nebodovaný turnaj' : 'Unranked tournament'}</p>
  if (row.main_points === null) return <p>{cs ? 'Bodová odměna nedoložena' : 'Ranking award not recorded'}</p>
  return <p>{cs ? 'Přidělené body' : 'Awarded points'} · {cs ? 'Kvalifikace' : 'Qualifying'}: {String(row.qualification_points)}
    {' · '}{cs ? 'Hlavní soutěž' : 'Main draw'}: {String(row.main_points)}</p>
}

function PlayerResultRow({row,cs,busy,open}: Props & {row: Record<string,unknown>}) {
  const name = String(row.name)
  const count = Number(row.wins) + Number(row.losses)
  const copy = cs ? {none:'V losu · žádný evidovaný zápas',wins:'Výhry',losses:'Prohry',matches:'Zápasy hráče'}
    : {none:'In draw · no recorded match',wins:'Wins',losses:'Losses',matches:'Player matches'}
  return <li>
    <strong>{name}</strong> · S{Number(row.season_index)+1} · W{String(row.week)}
    <p>{resultStage(row,cs)}</p>
    <Award row={row} cs={cs}/>
    {count === 0 ? <p>{copy.none}</p> : <p>{copy.wins}: {String(row.wins)} · {copy.losses}: {String(row.losses)}{' '}
      <button type="button" disabled={busy} onClick={() => open(String(row.edition_id),name)}
        aria-label={copy.matches + ' · ' + name}>{copy.matches}</button></p>}
  </li>
}

export function ManagedPlayerResults({page,name,...props}: Props & {page: SportPage; name: string}) {
  return <section aria-label={props.cs ? 'Turnajová historie hráče' : 'Player tournament history'}>
    <h5>{name}</h5>
    <p>{props.cs
      ? 'Potvrzené uložené turnaje s hráčem v losu. Výhry a prohry vycházejí z evidovaných zápasů. Volné losy se nezapočítávají.'
      : 'Confirmed Saved tournaments with the player in the draw. Wins and losses use recorded matches. Byes are excluded.'}</p>
    <p>{props.cs
      ? 'Přidělené body se mohou lišit od započtených bodů žebříčku. Nezaznamenaná minulost a dosud nepotvrzené turnaje nejsou zahrnuty.'
      : 'Awarded points may differ from counted ranking points. Unrecorded history and unconfirmed tournaments are excluded.'}</p>
    <ul>{page.rows.map(row => <PlayerResultRow key={String(row.edition_id)} row={row} {...props}/>)}</ul>
  </section>
}
