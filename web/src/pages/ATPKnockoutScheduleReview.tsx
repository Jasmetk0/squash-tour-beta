import {useEffect, useRef, useState} from 'react'
import {inspectATPSourcedEditions, previewATPKnockoutSchedule} from '../api/client'
import {validateATPSourcedEditionCatalog, type ATPSourcedEditionCatalog, type SavedATPEntry} from '../api/atpSourcedEditions'
import {
  proposeSchedule, reviewKnockout, verifyScheduleReceipt, type KnockoutCheck, type ReviewIssue,
} from '../api/atpKnockoutSchedule'
import {useLanguage} from '../i18n/LanguageContext'
import {formatApiError} from '../utils/apiErrors'
import {ATPSavedDrawReview} from './ATPSavedDrawReview'

type Target={runId:string;branchId:string;revisionId:string;enabled:boolean;refreshing?:boolean;refresh?:()=>void}
const issues:Record<ReviewIssue,[string,string]>={
  dates:['Obě fáze vyžadují po jednom úplném ověřeném týdnu.','Each phase needs one complete verified week.'],
  outside:['Termín kvalifikace nebo hlavní soutěže leží mimo kalendář Runu.',
    'Qualification or Main lies outside the Run calendar.'],
  split:['Kvalifikace a hlavní soutěž jsou v různých sezónách. Rozpis nemůže překročit hranici sezóny.',
    'Qualification and Main are in different seasons. The schedule cannot cross a season boundary.'],
  clock:['Týdny neodpovídají ověřenému kalendáři W52.','The weeks do not match a verified W52 calendar.'],
  awards:['Bodovou tabulku nelze ověřit proti uloženému profilu.','The point table could not be verified against the Saved profile.'],
  shape:['Nelze ověřit strukturu pavouku a postupových míst.','Could not verify the bracket and qualifying places.'],
}

export function ATPKnockoutScheduleReview(target:Target){
  const cs=useLanguage().language==='cs'
  const canVerify=typeof globalThis.crypto?.subtle?.digest==='function'
  return <section data-run-navigation-readonly className="package-apply-step">
    <h3>{cs?'Rozpis kvalifikace a hlavní soutěže':'Qualification and Main schedules'}</h3>
    <p>{cs?'Pouze kontrola uložených profilů ATP. Návrh slotů nezakládá turnaj a nemění Run.':
      'Check Saved ATP profiles only. Proposing slots creates no tournament and leaves the Run unchanged.'}</p>
    {!canVerify?<p>{cs?'Pro kontrolu slotů je potřeba Web Crypto. Otevřete Admin přes HTTPS nebo na localhostu.':
      'Slot checks require Web Crypto. Open Admin over HTTPS or on localhost.'}</p>:
    target.enabled?<fieldset disabled={target.refreshing} aria-busy={target.refreshing}>
      <legend>{cs?'Uložené turnaje':'Saved tournaments'}</legend>
      <Catalog key={JSON.stringify([target.runId,target.branchId,target.revisionId])} {...target}/>
    </fieldset>:
      <p>{cs?'Počkejte na ověření čisté uložené verze.':'A verified, clean Saved revision is required.'}</p>}
  </section>
}

function Catalog({runId,branchId,revisionId,refresh}:Target){
  const cs=useLanguage().language==='cs'
  const [catalog,setCatalog]=useState<ATPSourcedEditionCatalog>()
  const [busy,setBusy]=useState(false),[error,setError]=useState('')
  const [id,setId]=useState('')
  function invalidate(){
    setCatalog(undefined);setId('')
    setError(cs?'Uložená data ATP se změnila. Po aktualizaci načtěte profily znovu.':
      'Saved ATP source changed. Reload the profiles after refreshing the revision.')
    refresh?.()
  }
  async function load(){
    setBusy(true);setError('');setId('');setCatalog(undefined)
    try{
      const data=await inspectATPSourcedEditions(runId,branchId)
      if(data?.run_id===runId&&data.branch_id===branchId&&typeof data.saved_head_revision_id==='string'&&
        data.saved_head_revision_id.trim()&&data.saved_head_revision_id!==revisionId){
        invalidate()
        return
      }
      setCatalog(validateATPSourcedEditionCatalog(data,runId,branchId,revisionId))
    }catch(e){setError(formatApiError(e))}
    finally{setBusy(false)}
  }
  const entries=catalog?.entries.filter(e=>e.profile.schema_version?.startsWith('atp_squash_knockout_profile.'))??[]
  const selected=entries.find(e=>e.profile.occurrence_id===id)
  return <>
    <button type="button" disabled={busy} onClick={()=>void load()}>
      {cs?'Načíst uložené pavouky ATP':'Load Saved ATP knockouts'}
    </button>
    {busy&&<p role="status">{cs?'Načítám profily…':'Loading profiles…'}</p>}
    {error&&<p role="alert">{error}</p>}
    {catalog&&(entries.length?<p><label>{cs?'Uložený profil ATP':'Saved ATP knockout'}{' '}
      <select value={id} onChange={event=>setId(event.target.value)} aria-label="Saved ATP knockout">
        <option value="">{cs?'Vyberte turnaj':'Select an event'} ({entries.length})</option>
        {entries.map(({profile:p})=><option key={p.occurrence_id} value={p.occurrence_id}>{p.source_start_date} · {p.name}</option>)}
      </select>
    </label></p>:<p>{cs?'V této verzi nejsou žádné profily pavouků ATP.':'This revision contains no ATP knockout profiles.'}</p>)}
    {catalog&&selected&&<Examine key={id} catalog={catalog} entry={selected} invalidate={invalidate}/>}
  </>
}

type Selection={catalog:ATPSourcedEditionCatalog;entry:SavedATPEntry;invalidate:()=>void}

function Examine({catalog,entry,invalidate}:Selection){
  const cs=useLanguage().language==='cs'
  const [check,setCheck]=useState<KnockoutCheck|ReviewIssue>()
  useEffect(()=>{
    let current=true
    reviewKnockout(catalog.run_calendar,entry).then(
      result=>{if(current)setCheck(result)},()=>{if(current)setCheck('awards')})
    return ()=>{current=false}
  },[catalog,entry])
  const p=entry.profile,e=p.qualification_date_evidence
  return <>
    <p>{e&&<>{cs?'Kvalifikace':'Qualification'} {e.start_date} – {e.end_date} · </>}
      {cs?'Hlavní soutěž':'Main'} {p.source_start_date} – {p.source_end_date}</p>
    {!check?<p role="status">{cs?'Ověřuji profil…':'Checking profile…'}</p>:
      typeof check==='string'?<p role="status">{issues[check][cs?0:1]}</p>:
      <Propose entry={entry} catalog={catalog} check={check} invalidate={invalidate}/>}
  </>
}

function Propose({catalog,entry,check,invalidate}:Selection&{check:KnockoutCheck}){
  const cs=useLanguage().language==='cs',p=entry.profile
  const [values,setValues]=useState<string[]>(()=>Array(check.qAwards.length+check.mainAwards.length-2).fill(''))
  const [receipt,setReceipt]=useState(''),[error,setError]=useState('')
  const [busy,setBusy]=useState(false)
  const epoch=useRef(0)
  const request=proposeSchedule(catalog,entry,check,values)
  function change(index:number,value:string){
    epoch.current++
    setReceipt('');setError('');setBusy(false)
    setValues(current=>current.map((v,i)=>i===index?value:v))
  }
  async function review(){
    if(!request||busy)return
    const index=++epoch.current
    setBusy(true);setReceipt('');setError('')
    try{
      const raw=await previewATPKnockoutSchedule(catalog.run_id,catalog.branch_id,p.occurrence_id,request)
      const verified=await verifyScheduleReceipt(raw,catalog,entry,request,check)
      if(index===epoch.current)setReceipt(verified)
    }catch(e){
      if(index!==epoch.current)return
      const message=formatApiError(e)
      if(message==='Saved ATP source changed; refresh the Tour'||message==='Saved ATP sporting profile fingerprint changed')invalidate()
      else setError(message)
    }
    finally{if(index===epoch.current)setBusy(false)}
  }
  const label=cs?'Kolo':'Round'
  const phases=[
    {name:cs?'Kvalifikace':'Qualification',week:check.qualification,awards:check.qAwards,counts:check.rounds.qualification,start:0},
    {name:cs?'Hlavní soutěž':'Main',week:check.main,awards:check.mainAwards,counts:check.rounds.main,start:check.qAwards.length-1},
  ]
  return <>
    <p>Q {p.qualification_entrants} → {p.qualifier_spots} · Main {p.main_entrants} · {cs?'Nasazení':'Seeds'} {p.seeds_count}
      {' · '}WC {p.wild_cards} · BYE {check.byes} · {check.matches} {cs?'zápasů při plném odehrání':'matches if fully played'}</p>
    <p>{cs?'Bodová tabulka odpovídá uloženému profilu. V každém týdnu navrhněte pro kola rostoucí čísla slotů od 1 výše.':
      'The point table matches the Saved profile. Propose increasing positive slot numbers within each week.'}</p>
    <div className="table-scroll" data-atp-slot-fields={check.id} data-atp-match-count={check.matches}><table>
      <thead><tr><th>{cs?'Fáze a týden':'Phase and week'}</th><th>{label}</th>
        <th>{cs?'Zápasy bez BYE':'Matches excluding byes'}</th>
        <th>{cs?'Tabulkové body za prohru':'Nominal loss points'}</th><th>{cs?'Navržený slot':'Proposed slot'}</th></tr></thead>
      <tbody>{phases.flatMap(({name,week,awards,counts,start})=>awards.slice(1).reverse().map(({stage,points},i)=>
        <tr key={name+stage}>
          <td>{name} · S{week.season_index+1} W{week.week}</td><th scope="row">{i+1}</th>
          <td data-atp-round-matches={counts[i]}>{counts[i]}</td><td>{points}</td>
          <td><input aria-label={name+' · '+label+' '+(i+1)} inputMode="numeric" size={7}
            value={values[start+i]} onChange={event=>change(start+i,event.target.value)}/></td>
        </tr>))}</tbody>
    </table></div>
    {!!check.byes&&<p data-atp-bye-rule>{cs?
      'Volný postup sám nezvyšuje body. Při prohře nebo skreči v prvním hraném zápase po BYE bez postupu přes W/O platí body prvního kola dané části.':
      'A bye alone adds no points. A first played loss or retirement after a bye without a walkover advance pays the first-round value in that draw.'}
      {' '}Q {check.qAwards[check.qAwards.length-1].points} · Main {check.mainAwards[check.mainAwards.length-1].points}</p>}
    <p>{cs?'Úspěšný kvalifikant':'Qualifier'} +{check.qAwards[0].points} · {cs?'Vítěz':'Champion'} {check.mainAwards[0].points}</p>
    <p>{cs?'Přidělení míst, nasazení a divoké karty v Q, náhradníci, uzávěrky a platnost bodů vyžadují samostatnou kontrolu.':
      'Entry, Q seeds and Wild Cards, replacements, deadlines and point validity require separate review.'}</p>
    <button disabled={!request||busy} type="button" onClick={()=>void review()}>
      {cs?'Ověřit navržené sloty':'Check proposed slots'}
    </button>
    {busy&&<p role="status">{cs?'Kontroluji rozpis…':'Checking schedule…'}</p>}
    {!request&&values.some(Boolean)&&<p role="status">{cs?'Vyplňte každé kolo. Sloty v jednom týdnu musí růst.':
      'Complete every round. Slots within one week must increase.'}</p>}
    {error&&<p role="alert">{error}</p>}
    {receipt&&<div data-atp-slot-review>
      <p role="status">{cs?'Sloty odpovídají uloženým týdnům. Pořadí dnů zbývá ověřit. Turnaj nevznikl.':
        'Slots fit the Saved weeks. The day order still needs review. No event was created.'}</p>
      <details><summary>{cs?'Podklady kontroly':'Review details'}</summary>
        <p>{cs?'Uložená verze':'Saved revision'} <code>{catalog.saved_head_revision_id}</code></p>
        <p>{cs?'Bodová tabulka':'Point table'} <code>{check.table}</code></p>
        <p>{cs?'Náhled':'Preview'} <code>{receipt}</code></p>
      </details>
      {request&&<ATPSavedDrawReview key={receipt} catalog={catalog} check={check} request={request} preview={receipt}
        invalidate={invalidate}/>}
    </div>}
  </>
}
