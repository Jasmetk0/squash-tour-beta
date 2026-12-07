import {useQuery} from '@tanstack/react-query'
import type {KeyboardEvent} from 'react'
import {Link,useParams,useSearchParams} from 'react-router-dom'
import {getSavedTourEdition} from '../api/client'
import {validSavedTourEdition} from '../api/savedTour'
import {useAdminBranch} from '../admin/AdminBranchContext'
import {useAdminTime} from '../admin/AdminTimeContext'
import {useLanguage} from '../i18n/LanguageContext'
import {formatApiError} from '../utils/apiErrors'
import type {SavedTourDrawBracket,SavedTourScheduledMatch} from '../api/savedTour'
import {verifiedCountryReturn} from './runWorldCountryTournaments'
import {filterSavedEditionMatches} from './savedEditionResultDiscovery'
import {SavedFinalLookupLink,SavedPlayerProfileLink} from './savedTourPlayerLinks'
import {SavedEditionShortcuts} from '../components/SavedEditionShortcuts'
import {SavedDrawNativeReadiness} from '../components/SavedDrawNativeReadiness'

type Tab='overview'|'entries'|'draw'|'schedule'|'results'|'settings'
const tabs:Tab[]=['overview','entries','draw','schedule','results','settings']
export function SavedTourEditionPage():JSX.Element {
  const {runId='',eventId=''}=useParams()
  const [params,setParams]=useSearchParams()
  const {selectedBranch,isLoading,error:branchError}=useAdminBranch()
  const time=useAdminTime(),{language}=useLanguage(),cs=language==='cs'
  const branch=selectedBranch?.run_id===runId?selectedBranch.branch_id:null
  const explicitBranch=params.get('branch'),revision=params.get('revision')
  const raw=params.get('season')
  const season=raw!==null&&/^(0|[1-9]\d*)$/.test(raw)?Number(raw):null
  const goodSeason=season!==null&&season<50
  const eligible=Boolean(runId&&eventId&&branch&&revision&&revision.trim()===revision
    &&explicitBranch===branch&&goodSeason&&time.mode==='present'
    &&!isLoading&&!branchError&&!time.isLoading&&!time.error)
  const query=useQuery({queryKey:['saved-tour-edition',runId,branch,revision,season,eventId],
    queryFn:()=>getSavedTourEdition(runId,branch!,revision!,season!,eventId),
    enabled:eligible,retry:false})
  const model=eligible&&query.isSuccess&&!query.isFetching&&query.data&&validSavedTourEdition(query.data,runId,branch!,revision!,season!,eventId)
    ?query.data:null
  const tab=tabs.includes(params.get('tab') as Tab)?params.get('tab') as Tab:'overview'
  // Preserve the actual Draw view when returning from a historical Match.
  const selectedPhase=params.get('drawPhase')==='qualification'?'qualification':'main'
  const visualDraw=params.get('drawView')==='visual'
  const setPhase=(next:'main'|'qualification')=>{
    const p=new URLSearchParams(params)
    if(next==='qualification')p.set('drawPhase',next)
    else p.delete('drawPhase')
    setParams(p)
  }
  const setVisualDraw=(next:boolean)=>{
    const p=new URLSearchParams(params)
    if(next)p.set('drawView','visual')
    else p.delete('drawView')
    setParams(p)
  }
  const changeTab=(next:Tab)=>{
    const p=new URLSearchParams(params);p.set('tab',next)
    if(next!=='draw'){p.delete('drawPhase');p.delete('drawView')}
    setParams(p)
  }
  const onTabKeyDown=(event:KeyboardEvent<HTMLButtonElement>,current:Tab)=>{
    const at=tabs.indexOf(current)
    const next=event.key==='ArrowRight'?tabs[(at+1)%tabs.length]:
      event.key==='ArrowLeft'?tabs[(at+tabs.length-1)%tabs.length]:
      event.key==='Home'?tabs[0]:event.key==='End'?tabs[tabs.length-1]:null
    if(next){
      event.preventDefault()
      changeTab(next)
      const buttons=event.currentTarget.parentElement?.querySelectorAll('button')
      buttons?.[tabs.indexOf(next)]?.focus()
    }
  }
  const presentPhase=(value:string)=>value==='main'?(cs?'hlavní část':'main'):
    value==='qualification'?(cs?'kvalifikace':'qualification'):
    value==='group'?(cs?'skupina':'group'):value
  const presentEntry=(value:string)=>value==='initial'?(cs?'prvotní přihlášky':'initial entries'):
    value==='pre_draw_repair'?(cs?'úprava přihlášek před losem':'pre-draw entry repair'):
    value==='qualifier_placeholder'?(cs?'místo kvalifikanta':'qualifier slot'):
    value==='lucky_loser_placeholder'?(cs?'místo lucky losera':'lucky-loser slot'):
    value==='knockout'?(cs?'vyřazovací část':'knockout'):
    value==='wild_card'?(cs?'divoká karta':'wild card'):
    value==='lucky_loser'?(cs?'šťastný poražený':'lucky loser'):
    value==='direct'?(cs?'přímý vstup':'direct entry'):
    value==='champion'?(cs?'vítěz':'champion'):
    value==='finalist'||value==='runner_up'?(cs?'finalista':'finalist'):
    value==='bye'?(cs?'volný los':'bye'):value
  const back=new URLSearchParams(params);back.delete('tab');back.delete('drawPhase');back.delete('drawView')
  const returnTo='/admin/runs/'+encodeURIComponent(runId)+'/tour/calendar?'+back.toString()
  const returnCountry=verifiedCountryReturn(params.get('fromCountry'),runId,revision)
  const labels=cs?['Přehled','Přihlášky a účastníci','Pavouk / skupiny','Program a zápasy','Výsledky','Nastavení']:
    ['Overview','Entries & participants','Draw / groups','Schedule & matches','Results','Settings']
  const e=model?.edition,result=model?.published_result
  const entry=model?.entry_field,draw=model?.draw
  const schedule=model?.match_schedule
  const groupSchedule=model?.group_schedule
  const groupStandings=model?.group_standings
  const pendingTieDecisions=model?.pending_group_tie_decisions??[]
  const plannedMain=schedule?.slots.filter(slot=>slot.draw_phase!=='qualification')??[]
  const plannedQualification=schedule?.slots.filter(slot=>slot.draw_phase==='qualification')??[]
  const matches=result?.matches??[]
  // Historical Saved Editions must not link to a *current* player profile.
  const sameHead=Boolean(revision&&selectedBranch?.saved_head_revision_id===revision
    &&selectedBranch?.run_id===runId)
  const playerRef=(id:string)=><SavedPlayerProfileLink runId={runId} playerId={id}
    showCurrent={sameHead}/>
  const main=matches.filter(m=>m.draw_type!=='qualification')
  const qualification=matches.filter(m=>m.draw_type==='qualification')
  // A configured qualification is not proof of a draw or a played match.
  // Keep recorded evidence visible even if the configuration is incomplete.
  const hasQualification=Boolean(e&&(e.qualification_draw_size>0||e.qualifier_spots>0
    ||entry?.qualification_player_ids.length||draw?.qualification_sections.length
    ||plannedQualification.length||qualification.length||result?.qualification_winner_ids.length))
  const phase=hasQualification?selectedPhase:'main'
  const phaseLabel=cs?'Hlavní část':'Main'
  const qualificationLabel=cs?'Kvalifikace':'Qualification'
  const phaseLinks=(section:string)=>hasQualification&&<nav
    aria-label={cs?'Přejít na část soutěže':'Jump to competition phase'}
    style={{position:'sticky',top:0,zIndex:1,background:'var(--panel, #fff)',padding:'0.35rem 0'}}>
    <a href={'#saved-'+section+'-main'}>{phaseLabel}</a>
    <a href={'#saved-'+section+'-qualification'}>{qualificationLabel}</a>
  </nav>
  const matchSearch=params.get('matchSearch')??''
  const filteredResults=filterSavedEditionMatches(matches,matchSearch)
  const resultMain=filteredResults.filter(m=>m.draw_type!=='qualification')
  const resultQualification=filteredResults.filter(m=>m.draw_type==='qualification')
  const setMatchSearch=(value:string)=>{
    const copy=new URLSearchParams(params)
    if(value)copy.set('matchSearch',value)
    else copy.delete('matchSearch')
    setParams(copy)
  }
  const matchHref=(matchId:string,sourceTab:Tab)=>{
    const q=new URLSearchParams(params)
    q.set('tab',sourceTab)
    return '/admin/runs/'+encodeURIComponent(runId)+'/tour/calendar/'
      +encodeURIComponent(eventId)+'/matches/'+encodeURIComponent(matchId)+'?'+q.toString()
  }
  const matchRow=(m:typeof matches[number])=><tr key={m.match_id}><td>{m.round_number}</td>
    <td>{playerRef(m.winner_player_id)}</td><td>{m.loser_player_id?playerRef(m.loser_player_id):'—'}</td>
    <td><span>{m.scoreline}</span>{m.loser_player_id&&<>
      {' · '}<Link to={matchHref(m.match_id,tab)}>
        {cs?'Detail zápasu':'Match detail'}</Link>
    </>}</td></tr>
  const matchTable=(group:typeof matches)=>group.length?
    <div className="table-responsive"><table><thead><tr>
      <th>{cs?'Kolo':'Round'}</th><th>{cs?'Vítěz':'Winner'}</th>
      <th>{cs?'Poražený':'Loser'}</th><th>{cs?'Skóre':'Score'}</th>
    </tr></thead><tbody>{group.map(matchRow)}</tbody></table></div>:
    <p>{cs?'Nejsou dostupné doložené zápasy.':'No evidenced matches available.'}</p>
  const scheduledTable=(slots:SavedTourScheduledMatch[])=>slots.length?
    <div className="table-responsive"><table aria-label={cs?"Pořadí zápasového dne":"Saved Match Day order"}>
      <thead><tr><th>{cs?'Den':'Match Day'}</th><th>{cs?'Pořadí':'Order'}</th>
        <th>{cs?'Globální slot':'Global slot'}</th><th>{cs?'Fáze':'Phase'}</th>
        <th>{cs?'Kolo':'Round'}</th><th>{cs?'Zápas':'Match ID'}</th>
        <th>{cs?'Doložený výsledek':'Published result'}</th></tr></thead>
      <tbody>{slots.map(slot=>{
        const published=slot.match_id?matches.find(m=>m.match_id===slot.match_id):undefined
        return <tr key={slot.global_slot_ordinal}>
          <td>{slot.match_day_ordinal}</td><td>{slot.match_order}</td>
          <td>{slot.global_slot_ordinal}</td><td>{presentPhase(slot.draw_phase)}</td><td>{slot.round_number}</td>
          <td>{slot.match_id&&published?.loser_player_id?
            <Link to={matchHref(slot.match_id,'schedule')}>{slot.match_id}</Link>:
            (slot.match_id??(cs?'Plán zápasu není uložen':'No saved match plan'))}</td>
          <td>{published?published.winner_player_id+' · '+published.scoreline:'—'}</td>
        </tr>
      })}</tbody></table></div>:
    <p>{cs?'Pro tuto část nejsou uložené zápasové sloty.':
      'No saved Match Day slots for this phase.'}</p>
  const groupStandingsTables=groupStandings&&<section aria-label={cs?"Uložené pořadí skupin":"Saved group standings"}>
    <h4>{cs?'Konečné tabulky skupin':'Final group standings'}</h4>
    <p role="status">{cs?'Uložené výsledkové tabulky — pořadí a statistiky z kanonické autority.':
      'Saved final tables — ranks and statistics from canonical authority.'}
      {' · '}{cs?'Auditovaná rozhodnutí':'Audited decisions'}: {groupStandings.tie_decisions.length}</p>
    <div className="grid">
      {groupStandings.groups.map(group=><section className="section-subtle" key={group.group_index}>
        <h5>{cs?'Skupina':'Group'} {group.group_index}</h5>
        <div className="table-responsive"><table aria-label={'Saved group '+group.group_index+' standings'}>
          <thead><tr><th>#</th><th>{cs?'Hráč':'Player'}</th>
            <th>W</th><th>L</th><th>{cs?'Body':'Points'}</th>
            <th>{cs?'Odehráno':'Played'}</th><th>W/O +</th><th>W/O −</th>
            <th>{cs?'Sety +/−':'Games +/−'}</th><th>{cs?'Míče +/−':'Ball points +/−'}</th>
          </tr></thead>
          <tbody>{group.rows.map(r=><tr key={r.player_id}>
            <td>{r.position}</td><td>{r.player_id}</td>
            <td>{r.wins}</td><td>{r.losses}</td><td><strong>{r.group_points}</strong></td>
            <td>{r.played_matches}</td><td>{r.walkovers_received}</td><td>{r.walkovers_conceded}</td>
            <td>{r.games_won}/{r.games_lost}</td><td>{r.points_won}/{r.points_lost}</td>
          </tr>)}</tbody>
        </table></div>
      </section>)}
    </div>
    {groupStandings.tie_decisions.length>0&&<section aria-label={cs?"Uložená rozhodnutí o shodách":"Saved group tie decisions"}>
      <h5>{cs?'Auditovaná rozhodnutí při rovnosti':'Audited tie decisions'}</h5>
      {groupStandings.tie_decisions.map(d=><p key={d.case_fingerprint}>
        {cs?'Skupina':'Group'} {d.group_index}: {d.ordered_player_ids.join(' → ')}
        {' · '}{cs?'Důvod Admina':'Admin reason'}: {d.admin_reason}
        {' · '}<code>{d.case_fingerprint.slice(0,12)}</code>
      </p>)}
    </section>}
  </section>
  const pendingTiePanel=!groupStandings&&pendingTieDecisions.length>0&&
    <section aria-label={cs?"Čekající rozhodnutí o shodách":"Saved pending group tie decisions"}>
      <h4>{cs?'Uložená rozhodnutí shod — čeká na konečnou tabulku':
        'Saved tie decisions — final standings pending'}</h4>
      <p role="status">{cs?'Tato historická revize obsahuje auditované rozhodnutí pořadí, ale konečné skupinové tabulky dosud nebyly vytvořeny. Pořadí níže není publikovaná výsledková tabulka.':
        'This historical revision records an audited player ordering, but canonical final group standings have not yet been generated. The reviewed order below is not a published group table.'}</p>
      <ol>{pendingTieDecisions.map(d=><li key={d.case_fingerprint}>
        {cs?'Skupina':'Group'} {d.group_index}: {d.ordered_player_ids.join(' → ')}
        {' · '}{cs?'Důvod Admina':'Admin reason'}: {d.admin_reason}
        {' · '}<code>{d.case_fingerprint.slice(0,12)}</code>
      </li>)}</ol>
    </section>
  const groupScheduleTable=groupSchedule&&<section aria-label={cs?"Uložený skupinový rozpis":"Saved group Match Day schedule"}>
    <h5>{cs?'Autentický skupinový rozpis':'Authentic group Match Day schedule'}</h5>
    <p role="status">{cs?'Uložené skupiny':'Saved groups'}: {groupSchedule.group_count}
      {' · '}{cs?'Velikost skupiny':'Group size'}: {groupSchedule.group_size}
      {' · '}{cs?'Zápasové dny':'Match Days'}: {groupSchedule.match_day_count}
      {' · '}{cs?'Toto jsou pořadová čísla, nikoliv kalendářní datum nebo hodina.':
        'Days are ordinal, not calendar dates or clock times.'}</p>
    <div className="table-responsive">
      <table aria-label={cs?"Zápasy skupin":"Saved group matches"}>
        <thead><tr><th>{cs?'Skupina':'Group'}</th><th>{cs?'Zápasový den':'Match Day'}</th>
          <th>{cs?'Pořadí':'Order'}</th><th>{cs?'Hráči':'Players'}</th>
          <th>{cs?'Formát':'Format'}</th><th>{cs?'Výsledek / detail':'Result / detail'}</th>
        </tr></thead>
        <tbody>{groupSchedule.matches.map(g=>{
          const published=matches.find(m=>m.match_id===g.match_id&&m.draw_type==='group')
          return <tr key={g.match_id}><td>{g.group_index}</td>
            <td>{g.match_day_ordinal}</td><td>{g.match_order}</td>
            <td>{g.top_player_id} – {g.bottom_player_id}</td>
            <td>BO{g.best_of}</td>
            <td>{published?<>{published.scoreline}{' · '}
              {published.loser_player_id&&<Link to={matchHref(g.match_id,'schedule')}>
                {cs?'Detail zápasu':'Match detail'}</Link>}</>:
              <span>{cs?'Bez kanonického výsledku':'Not canonically published'}</span>}</td>
          </tr>
        })}</tbody>
      </table>
    </div>
  </section>
  // Group cards join only the frozen schedule and completed standings.
  // Group points are not Official Ranking points; the DTO contains no
  // configured crossing/advancement mapping.
  const groupVisual=tab==='draw'&&phase==='main'&&visualDraw&&groupSchedule&&<section aria-label={cs?'Grafický přehled skupin':'Visual group overview'}>
    <h4>{cs?'Uložené skupiny':'Saved groups'}</h4>
    <p className="status">{cs?'Skupinové body nejsou body Official Rankingu. Postupové vazby tento historický zdroj neposkytuje.':
      'Group points are not Official Ranking points. This historical source does not expose advancement mappings.'}</p>
    <div className="grid">
      {Array.from({length:groupSchedule.group_count},(_,i)=>i+1).map(groupIndex=>{
        const fixtures=groupSchedule.matches.filter(m=>m.group_index===groupIndex)
          .sort((a,b)=>a.match_day_ordinal-b.match_day_ordinal||a.match_order-b.match_order)
        const members=[...new Set(fixtures.flatMap(m=>[m.top_player_id,m.bottom_player_id]))]
          .sort((a,b)=>a.localeCompare(b))
        const rows=groupStandings?.groups.find(g=>g.group_index===groupIndex)?.rows
        const finalRows=rows&&rows.length===members.length&&rows.every(r=>members.includes(r.player_id))?rows:null
        const publishedCount=fixtures.filter(m=>matches.some(r=>r.match_id===m.match_id&&r.draw_type==='group')).length
        return <section key={groupIndex} className="section-subtle"
          aria-label={(cs?'Skupina ':'Group ')+groupIndex}>
          <h5>{cs?'Skupina':'Group'} {groupIndex}</h5>
          <p className="status">{cs?'Publikované zápasy':'Published matches'}: {publishedCount}/{fixtures.length}</p>
          {finalRows?<><p>{cs?'Uložené konečné pořadí':'Saved final standings'}</p>
            <div className="table-responsive"><table aria-label={(cs?'Konečné pořadí skupiny ':'Final standings for group ')+groupIndex}>
              <thead><tr><th>#</th><th>{cs?'Hráč':'Player'}</th><th>W–L</th>
                <th>{cs?'Skupinové body':'Group points'}</th><th>W/O +/−</th></tr></thead>
              <tbody>{finalRows.map(r=><tr key={r.player_id}>
                <td>{r.position}</td><td>{playerRef(r.player_id)}</td>
                <td>{r.wins}–{r.losses}</td><td><strong>{r.group_points}</strong></td>
                <td>{r.walkovers_received}/{r.walkovers_conceded}</td>
              </tr>)}</tbody>
            </table></div>
          </>:<><p role="status">{cs?'Ověřené konečné pořadí není dostupné.':
            'Verified final standings are unavailable.'}</p>
            <p>{cs?'Účastníci podle uloženého rozpisu (bez pořadí)':
              'Participants from saved schedule (unranked)'}</p>
            <ul>{members.map(id=><li key={id}>{playerRef(id)}</li>)}</ul>
          </>}
          <details>
            <summary>{cs?'Uložený program skupiny':'Saved group fixtures'} ({fixtures.length})</summary>
            {fixtures.map(g=>{
              const published=matches.find(m=>m.match_id===g.match_id&&m.draw_type==='group')
              return <div key={g.match_id} style={{borderTop:'1px solid currentColor',padding:'0.5rem 0'}}>
                <small>{cs?'Zápasový den':'Match Day'} {g.match_day_ordinal} · #{g.match_order} · BO{g.best_of}</small>
                <p>{playerRef(g.top_player_id)} – {playerRef(g.bottom_player_id)}</p>
                {published?<p>{cs?'Vítěz':'Winner'}: {playerRef(published.winner_player_id)} · {published.scoreline}
                  {published.loser_player_id&&<>
                    {' · '}<Link to={matchHref(g.match_id,'draw')}>{cs?'Detail zápasu':'Match detail'}</Link>
                  </>}</p>:<p className="status">{cs?'Bez kanonického výsledku':'Not canonically published'}</p>}
              </div>
            })}
          </details>
        </section>
      })}
    </div>
    <p className="status">{cs?'Zápasové dny jsou pořadová čísla, ne datum nebo hodina.':
      'Match Days are ordinals, not dates or clock times.'}</p>
    {pendingTiePanel}
    {groupStandings&&groupStandings.tie_decisions.length>0&&<p className="status">
      {cs?'Úplný audit rozhodnutí při shodách je v záložce Výsledky.':
        'The full audited tie decisions are in Results.'}</p>}
  </section>
  const statusMissing=cs?'Tento zdroj neobsahuje úplnou historickou autoritu pro tento oddíl.':
    'A complete historical authority for this section is unavailable in this source.'
  const fieldList=(label:string,ids:string[])=><section key={label} className="section-subtle">
    <h4>{label} ({ids.length})</h4>
    {ids.length?<ol>{ids.map(id=><li key={id}>{id}</li>)}</ol>:<p role="status">{cs?'Žádní uložení účastníci v této části.':'No saved participants in this section.'}</p>}
  </section>
  const visualSlots=(bracket:SavedTourDrawBracket)=>{
    const slots=[...bracket.slots].sort((a,b)=>a.slot_index-b.slot_index)
    const pairable=slots.length>=2&&slots.length<=128
      &&(slots.length&(slots.length-1))===0
      &&slots.every((slot,i)=>slot.slot_index===i+1)
    // Canonical draw builder pairs slots 1/2, 3/4, etc. The projected
    // response does not include feeder nodes: do not invent later edges.
    if(!pairable)return <p role="status">{cs?'Dvojice prvního kola nelze bezpečně zobrazit.':
      'First-round pairings cannot be displayed safely.'}</p>
    return <section aria-label={cs?'Dvojice prvního kola':'First-round pairings'}>
      <div className="grid">
        {slots.filter((_,i)=>i%2===0).map((top,i)=><section key={top.slot_index} className="section-subtle"
          aria-label={(cs?'Dvojice ':'Pair ')+(i+1)}>
          <h5>{cs?'Pozice':'Slots'} {top.slot_index} / {slots[i*2+1].slot_index}</h5>
          {[top,slots[i*2+1]].map(slot=><div key={slot.slot_index}
            style={{border:'1px solid currentColor',borderRadius:6,padding:'0.45rem',margin:'0.3rem 0',overflowWrap:'anywhere'}}>
            <small>#{slot.slot_index}{slot.seed_number!==null?' · '+(cs?'Nasazení':'Seed')+' '+slot.seed_number:''}</small>
            <div><strong>{slot.player_id?playerRef(slot.player_id):slot.placeholder_id??
              (slot.entrant_kind==='bye'?'BYE':'—')}</strong></div>
            <small>{presentEntry(slot.entry_status??(slot.entrant_kind==='player'?'direct':slot.entrant_kind))}</small>
          </div>)}
        </section>)}
      </div>
      <p className="status">{cs?'Dvojice vychází z uložených pozic losu, nikoli z odhadovaných výsledků.':
        'Pairings follow saved draw slots, not inferred outcomes.'}</p>
    </section>
  }
  const visualResults=(records:typeof matches)=>{
    const kinds=[...new Set(records.map(m=>m.draw_type))]
    return records.length?<section aria-label={cs?'Výsledky podle kol':'Published results by round'}>
      <p className="status">{cs?'Sloupce zobrazují pouze publikované zápasy. Vazby postupu ani chybějící zápasy nejsou dopočítávány.':
        'Columns show published matches only. Feeder links and missing matches are not reconstructed.'}</p>
      {kinds.map(kind=>{
        const rows=records.filter(m=>m.draw_type===kind)
        const rounds=[...new Set(rows.map(m=>m.round_number))].sort((a,b)=>a-b)
        return <section key={kind}><h5>{presentPhase(kind)}</h5>
          <div style={{display:'flex',gap:'0.75rem',overflowX:'auto',paddingBottom:'0.5rem'}}>
            {rounds.map(round=><section key={round} style={{flex:'0 0 14rem',minWidth:0}}
              aria-label={(cs?'Kolo ':'Round ')+round}>
              <h5>{cs?'Kolo':'Round'} {round}</h5>
              {rows.filter(m=>m.round_number===round)
                .sort((a,b)=>a.bracket_position-b.bracket_position||a.match_id.localeCompare(b.match_id))
                .map(m=><div key={m.match_id} className="section-subtle"
                  style={{marginBottom:'0.5rem',overflowWrap:'anywhere'}}>
                  <small>{cs?'Pozice':'Position'} {m.bracket_position}</small>
                  <p><strong>{playerRef(m.winner_player_id)}</strong> <small>· {cs?'vítěz':'winner'}</small></p>
                  <p>{m.loser_player_id?playerRef(m.loser_player_id):'—'}</p>
                  <p>{m.scoreline}{m.loser_player_id&&<>
                    {' · '}<Link to={matchHref(m.match_id,'draw')}>{cs?'Detail zápasu':'Match detail'}</Link>
                  </>}</p>
                </div>)}
            </section>)}
          </div>
        </section>
      })}
    </section>:<p>{cs?'Nejsou dostupné doložené zápasy.':'No evidenced matches available.'}</p>
  }
  const bracketView=(bracket:SavedTourDrawBracket)=><section key={bracket.section_id??bracket.draw_type}>
    <h4>{bracket.section_id??(cs?'Hlavní pavouk':'Main draw')} · {bracket.bracket_size}
      {' '}{cs?'pozic':'slots'}</h4>
    {visualDraw?visualSlots(bracket):<div className="table-responsive"><table aria-label={'Saved draw '+(bracket.section_id??bracket.draw_type)}>
      <thead><tr><th>{cs?'Pozice':'Slot'}</th><th>{cs?'Účastník / pozice':'Entrant / placeholder'}</th>
        <th>{cs?'Nasazení':'Seed'}</th><th>{cs?'Vstup':'Entry'}</th></tr></thead>
      <tbody>{[...bracket.slots].sort((a,b)=>a.slot_index-b.slot_index).map(slot=><tr key={slot.slot_index}>
        <td>{slot.slot_index}</td><td>{slot.player_id??slot.placeholder_id??(slot.entrant_kind==='bye'?'BYE':'—')}</td>
        <td>{slot.seed_number??'—'}</td>
        <td>{presentEntry(slot.entry_status??(slot.entrant_kind==='player'?'direct':slot.entrant_kind))}</td>
      </tr>)}</tbody></table></div>}
  </section>
  return <section className="panel">
    {returnCountry&&<p><Link to={returnCountry}>
      ← {new URL(returnCountry,'https://squash-engine.invalid').searchParams.get('tab')==='records'?
        (cs?'Zpět na rekordy země':'Back to country records'):
        (cs?'Zpět na turnaje země':'Back to country tournaments')}</Link></p>}
    <Link to={returnTo}>← {cs?'Zpět na kalendář':'Back to calendar'}</Link>
    <div className="page-intro"><p className="eyebrow">RUN → TOUR → EDITION</p>
      <h2>{e?.event_name??(cs?'Detail edice':'Edition detail')}</h2>
      <p className="status">Run: <code>{runId}</code> · Branch: <code>{branch??'—'}</code>
        {' · '}Saved Revision: <code>{revision??'—'}</code></p>
    </div>
    {!eligible&&!isLoading&&!time.isLoading&&<p role="alert">{branchError||time.error||
      (time.mode==='checkpoint'?(cs?'Checkpoint nemá ověřenou vazbu na Saved Revision.':
        'Checkpoint is not mapped to a Saved Revision.'):
        (cs?'Chybí přesná Run/Branch/revize/sezona v odkazu.':
        'The link must name the exact Run/Branch/revision/season.'))}</p>}
    {(query.isPending||query.isFetching)&&eligible&&<p role="status">{cs?'Načítám uloženou edici…':'Loading saved Edition…'}</p>}
    {eligible&&query.error&&<p role="alert">{formatApiError(query.error)}</p>}
    <button type="button" disabled={!eligible||query.isFetching}
      onClick={()=>{void query.refetch()}}>{cs?'Obnovit edici':'Retry Edition read'}</button>
    {eligible&&query.isSuccess&&!query.isFetching&&query.data&&!model&&<p role="alert">{cs?'Neplatná nebo zastaralá identita Edition.':
      'Invalid or stale Edition identity.'}</p>}
    {e&&<><p className="status">{e.season} · {cs?'Týden':'Week'} {e.season_week} · {e.host_country}
      {' · '}{cs?'Kanonicky publikovaný výsledek':'Canonical published result'}: {e.result_published?'✓':'—'}</p>
      <SavedEditionShortcuts
        key={[runId,branch,revision,season,eventId].join('|')}
        runId={runId} branchId={branch!} revisionId={revision!}
        seasonIndex={season!} eventId={eventId} eventName={e.event_name||eventId}
        tab={tab} matchSearch={matchSearch} cs={cs}/>
      <nav className="saved-tour-edition-tabs" aria-label={cs?"Oddíly edice":"Edition sections"}>
        {tabs.map((name,i)=><button key={name} type="button" aria-current={tab===name?'page':undefined}
          className={tab===name?'active':''} onKeyDown={event=>onTabKeyDown(event,name)}
           onClick={()=>changeTab(name)}>{labels[i]}</button>)}
      </nav>
      {tab==='overview'&&<section><h3>{labels[0]}</h3>
        <p>{presentEntry(e.category)} · {e.tour_level??'—'} · {e.host_city??'—'} ({e.host_country})</p>
        <p>{cs?'Stav autoritativního lifecycle: není dostupný. Stav kalendáře není důkaz výsledku.':
          'Authoritative lifecycle status: unavailable. A calendar label is not proof of results.'}</p>
        {result&&<p>{cs?'Vítěz':'Champion'}: {playerRef(result.champion_player_id)}
          {' · '}{cs?'Finalista':'Finalist'}: {playerRef(result.finalist_player_id)}</p>}
        {result&&<p>{cs?'Finálová umístění v této Saved sezoně':'Final finishes in this Saved season'}:
          {' '}<SavedFinalLookupLink runId={runId} branch={branch!} revision={revision!}
            season={season!} playerId={result.champion_player_id} params={params} cs={cs}/>
          {' · '}<SavedFinalLookupLink runId={runId} branch={branch!} revision={revision!}
            season={season!} playerId={result.finalist_player_id} params={params} cs={cs}/></p>}
        {!result&&<p>{cs?'V této revizi není publikován kanonický výsledek.':
          'No canonical result was published in this revision.'}</p>}
      </section>}
      {tab==='entries'&&<section><h3>{labels[1]}</h3>
        {entry?<><p role="status">{cs?'Skutečné uložené Entry Field, pořadí / revize:':
          'Authentic saved Entry Field, version:'} {entry.field_sequence} · {presentEntry(entry.mode)}
          {' · '}{cs?'Kapacita hlavního pavouku':'Main capacity'}: {entry.main_draw_capacity}
          {' · '}BYE: {entry.effective_main_bye_count}</p>
          </>:null}
        {(entry||result)&&<>
          {phaseLinks('entries')}
          <section id="saved-entries-main" style={{scrollMarginTop:'4rem'}}>
            <h4>{phaseLabel}</h4>
            {entry?fieldList(cs?'Hlavní účastníci':'Direct Main entrants',entry.direct_main_player_ids):
              <p>{statusMissing}</p>}
            {result&&result.qualification_winner_ids.length>0&&
              fieldList(cs?'Doložení postupující z kvalifikace':'Published qualification winners',
                result.qualification_winner_ids)}
          </section>
          {hasQualification&&<section id="saved-entries-qualification" style={{scrollMarginTop:'4rem'}}>
            <h4>{qualificationLabel}</h4>
            {entry?fieldList(cs?'Účastníci kvalifikace':'Qualification entrants',
              entry.qualification_player_ids):<p>{statusMissing}</p>}
          </section>}
          {entry&&<section>
            <h4>{cs?'Společná evidence přihlášek':'Shared entry evidence'}</h4>
            <div className="grid">
              {fieldList(cs?'Náhradníci':'Alternates',entry.alternate_player_ids)}
              {fieldList(cs?'Odstoupení':'Withdrawn',entry.withdrawn_player_ids)}
            </div>
          </section>}</>}
        {!entry&&<p role="status">{cs?'Historický Entry Field pro tuto uloženou revizi není dostupný.':
            'No saved Entry Field exists in this revision.'}</p>}
        {result&&<><h4>{cs?'Doložení hráči z výsledkové autority':'Players evidenced by published results'}</h4>
          <p>{cs?'Výsledková evidence není náhradou za seznam přihlášek.':
            'Published result evidence does not substitute for the Entry Field.'}</p>
          <ul>{result.players.map(p=><li key={p.player_id}>{p.player_id} · {presentEntry(p.reached_stage)}</li>)}</ul></>}
      </section>}
      {tab==='draw'&&<section><h3>{labels[2]}</h3>
        <p>{cs?'První kolo je z uložené Draw authority. Výsledky zápasů jsou oddělená evidence.':
          'First-round slots come from saved Draw authority. Match results are separate evidence.'}</p>
        {hasQualification&&<div className="grid"><button type="button" aria-pressed={phase==='main'}
          onClick={()=>setPhase('main')}>{cs?'Hlavní část':'Main'}</button>
          <button type="button" aria-pressed={phase==='qualification'}
          onClick={()=>setPhase('qualification')}>{qualificationLabel}</button></div>}
        <div className="grid" aria-label={cs?'Zobrazení pavouku':'Draw presentation'}>
          <button type="button" aria-pressed={!visualDraw} onClick={()=>setVisualDraw(false)}>
            {cs?'Tabulka':'Table view'}</button>
          <button type="button" aria-pressed={visualDraw} onClick={()=>setVisualDraw(true)}>
            {cs?'Grafický přehled':'Visual overview'}</button>
        </div>
        {phase==='main'&&groupSchedule&&(visualDraw?groupVisual:<>
          {groupStandingsTables}{pendingTiePanel}{groupScheduleTable}
        </>)}
        {draw?(phase==='main'?bracketView(draw.main):draw.qualification_sections.length?
          draw.qualification_sections.map(bracketView):<p>{cs?'Uložený kvalifikační pavouk není dostupný.':
            'No saved qualification bracket is available.'}</p>):
          <p role="status">{phase==='main'&&groupSchedule?
            (cs?'Samostatný vyřazovací pavouk není v této revizi doložen.':
              'No separate knockout draw is evidenced in this revision.'):
            (cs?'V této revizi není uložená Draw authority.':
              'No saved Draw authority exists in this revision.')}</p>}
        {result&&<><h4>{cs?'Publikované výsledky zápasů':'Published match results'}</h4>
          {visualDraw?visualResults(phase==='main'?main:qualification):
            matchTable(phase==='main'?main:qualification)}</>}
        {draw&&sameHead&&<SavedDrawNativeReadiness key={[runId,branch,revision,eventId].join('|')}
          runId={runId} branchId={branch!} revisionId={revision!} eventId={eventId}
          season={e!.season} cs={cs} renderPlayer={playerRef}/>}
      </section>}
      {tab==='schedule'&&<section><h3>{labels[3]}</h3>
        <p>{cs?'Časy zápasů se z výsledků neodvozují. Den zápasu je pořadové číslo, nikoli datum.':
          'Match start times are never inferred from results. Match Day is an ordinal, not a date.'}</p>
        {schedule?<p role="status">{cs?'Skutečný uložený rozpis Week Simulation Schedule v2.':
          'Authentic Saved Week Simulation Schedule v2.'} · {cs?'Sloty':'Slots'}: {schedule.slots.length}
          {' · '}{cs?'Zdroj':'Source'}: {schedule.source}</p>:
          !groupSchedule?<p role="status">{cs?'Uložený rozpis Match Day pro tuto edici není dostupný.':
            'An event-bound Saved Match Day schedule is unavailable for this Edition.'}</p>:null}
        {(schedule||result||groupSchedule)&&<>{phaseLinks('schedule')}
          <section id="saved-schedule-main" style={{scrollMarginTop:'4rem'}}><h4>{cs?'Hlavní část':'Main'}</h4>
            {groupScheduleTable}
            {schedule?scheduledTable(plannedMain):result?<><p>{cs?'Publikovaná výsledková evidence, nezávislá na rozpisu.':
              'Published results are independent of a scheduled Match Day.'}</p>
              {matchTable(main)}</>:!groupSchedule?<p>{statusMissing}</p>:null}</section>
          {hasQualification&&<section id="saved-schedule-qualification" style={{scrollMarginTop:'4rem'}}><h4>{cs?'Kvalifikace':'Qualification'}</h4>
            {schedule?scheduledTable(plannedQualification):<><p>{cs?'Pouze výsledková evidence, nikoli rozpis.':
              'Published result evidence only, not a schedule.'}</p>{matchTable(qualification)}</>}</section>}</>}
      </section>}
      {tab==='results'&&<section><h3>{labels[4]}</h3>
        {groupStandingsTables}
        {pendingTiePanel}
        {!result?<p>{cs?'Kanonické výsledky nejsou v této revizi publikovány.':
          'Canonical results are not published in this revision.'}</p>:<>
          <label>{cs?'Vyhledat publikovaný zápas':'Find published match'}{' '}
            <input type="search" aria-label={cs?'Hledat publikované zápasy':'Search published matches'}
              placeholder={cs?'ID zápasu, hráče nebo skóre':'Match ID, player ID or score'}
              value={matchSearch} onChange={event=>setMatchSearch(event.target.value)}/></label>
          <button type="button" disabled={!matchSearch} onClick={()=>setMatchSearch('')}>
            {cs?'Vymazat hledání zápasů':'Clear match search'}</button>
          <p className="status">{cs?'Zobrazeno publikovaných zápasů':'Published matches shown'}:
            {' '}<strong>{filteredResults.length}/{matches.length}</strong></p>
          {matches.length>0&&filteredResults.length===0&&<p role="status">{cs?
            'Žádný publikovaný zápas neodpovídá hledání.':'No published matches match the search.'}</p>}
          {phaseLinks('results')}
          <section id="saved-results-main" style={{scrollMarginTop:'4rem'}}><h4>{phaseLabel}</h4>{matchTable(resultMain)}</section>
          {hasQualification&&<section id="saved-results-qualification" style={{scrollMarginTop:'4rem'}}><h4>{qualificationLabel}</h4>{matchTable(resultQualification)}</section>}
        </>}
      </section>}
      {tab==='settings'&&<section><h3>{labels[5]}</h3>
        <p>{cs?'Uložené parametry edice (nikoli neuložený editor):':
          'Saved Edition parameters (not the live settings editor):'}</p>
        {phaseLinks('settings')}
        <section id="saved-settings-main" style={{scrollMarginTop:'4rem'}}>
          <h4>{phaseLabel}</h4>
          <dl><dt>{cs?'Hlavní pavouk':'Main draw size'}</dt><dd>{e.main_draw_size}</dd>
            <dt>{cs?'Místa kvalifikantů':'Qualifier slots'}</dt><dd>{e.qualifier_spots}</dd>
          </dl>
        </section>
        {hasQualification&&<section id="saved-settings-qualification" style={{scrollMarginTop:'4rem'}}>
          <h4>{qualificationLabel}</h4>
          <dl><dt>{cs?'Velikost kvalifikačního pavouku':'Qualification draw size'}</dt>
            <dd>{e.qualification_draw_size}</dd></dl>
        </section>}
        <section><h4>{cs?'Další uložené parametry edice':'Other saved Edition parameters'}</h4>
          <dl><dt>{cs?'Nasazení':'Seeds'}</dt><dd>{e.seeds_count}</dd>
            <dt>Wild cards</dt><dd>{e.wild_cards}</dd><dt>BYE</dt><dd>{e.byes}</dd>
          </dl>
        </section></section>}
    </>}
  </section>
}
