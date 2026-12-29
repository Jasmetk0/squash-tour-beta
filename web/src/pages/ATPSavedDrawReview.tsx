import {useState} from 'react'
import {reviewATPSavedDraw} from '../api/client'
import {verifyATPSavedDraw,type VerifiedATPDraw} from '../api/atpSavedDraw'
import type {KnockoutCheck,ScheduleRequest} from '../api/atpKnockoutSchedule'
import type {ATPSourcedEditionCatalog} from '../api/atpSourcedEditions'
import {useLanguage} from '../i18n/LanguageContext'
import {formatApiError} from '../utils/apiErrors'

type Props={catalog:ATPSourcedEditionCatalog;check:KnockoutCheck;request:ScheduleRequest;preview:string;invalidate:()=>void}

function explanation(error:unknown,cs:boolean){
  const message=formatApiError(error)
  if(message==='Manual Save of canonical ATP Draw Input and Draw is required')
    return cs?'V této verzi chybí uložený vstup do losu nebo samotný los. Balíček ATP je nevytváří.':
      'This revision lacks a Saved Draw Input or Draw. The ATP package does not create them.'
  if(message==='Revised ATP Draw requires a versioned replacement consumer')
    return cs?'Los už byl změněn. Zde lze ověřit jen původní uložený los.':
      'This Draw has been revised. Only an initial Saved Draw can be checked here.'
  return message
}

export function ATPSavedDrawReview({catalog,check,request,preview,invalidate}:Props){
  const cs=useLanguage().language==='cs'
  const [verified,setVerified]=useState<VerifiedATPDraw>()
  const [busy,setBusy]=useState(false),[error,setError]=useState('')
  async function inspect(){
    if(busy)return
    setBusy(true);setError('');setVerified(undefined)
    try{
      const data=await reviewATPSavedDraw(catalog.run_id,catalog.branch_id,check.id,request,preview)
      setVerified(await verifyATPSavedDraw(data,catalog,check,request,preview))
    }catch(cause){
      const message=formatApiError(cause)
      if(message==='Saved ATP source changed; refresh the Tour'||message==='Saved ATP sporting profile fingerprint changed'||
        message==='Check the same dated ATP round proposal before reviewing the Saved Draw')invalidate()
      else setError(explanation(cause,cs))
    }
    finally{setBusy(false)}
  }
  return <section>
    <p>{cs?'Pokud tato verze obsahuje i původní los, můžete zkontrolovat dvojice v kvalifikaci.':
      'If this revision also contains the original Draw, you can check the opening Qualification pairs.'}</p>
    <button type="button" disabled={busy} onClick={()=>void inspect()}>
      {cs?'Ověřit uložený los':'Check Saved Draw'}
    </button>
    {busy&&<p role="status">{cs?'Ověřuji los…':'Checking the Draw…'}</p>}
    {error&&<p role="alert" data-atp-draw-error>{error}</p>}
    {verified&&<div data-atp-saved-draw={check.id}>
      <p role="status">{cs?'Los odpovídá návrhu. V tomto plánu může hlavní soutěž začít po dokončení kvalifikace. Kontrola nespouští hru.':
        'The Draw matches this proposal. The plan requires Qualification to finish before Main starts. This check starts no matches.'}</p>
      <p data-atp-draw-seeds>{cs
        ?`Uložený los má ${verified.mainSeeds} nasazených v hlavní soutěži a ${verified.qSeeds} v kvalifikaci. Divoké karty v kvalifikaci – ${verified.qWildCards}.`
        :`The Saved Draw has ${verified.mainSeeds} Main seeds and ${verified.qSeeds} Qualification seeds. Qualification Wild Cards – ${verified.qWildCards}.`}</p>
      <div className="table-scroll"><table>
        <caption>{cs?'První kolo kvalifikace':'First Qualification round'} · S{check.qualification.season_index+1}
          {' '}W{check.qualification.week} · slot {request.schedule.qualification[0].slot}</caption>
        <thead><tr><th>{cs?'Zápas':'Match'}</th><th>{cs?'Hráč A':'Player A'}</th><th>{cs?'Hráč B':'Player B'}</th></tr></thead>
        <tbody>{verified.pairs.map(({id,left,right})=>
          <tr key={id}><th scope="row">{id}</th><td>{left}</td><td>{right}</td></tr>)}</tbody>
      </table></div>
      <details>
        <summary>{cs?'Ověřený los a volné postupy':'Verified Draw and byes'} ({verified.byes.length})</summary>
        {!!verified.byes.length&&<ul>{verified.byes.map(id=><li key={id}>BYE · {id}</li>)}</ul>}
        <p>{cs?'Los':'Draw'} <code>{verified.draw}</code></p>
        <p>{cs?'Šablona uloženého losu':'Saved Draw template'} <code>{verified.template}</code></p>
        <p>{cs?'Plán zápasů':'Match plan'} <code>{verified.plan}</code></p>
        <p>{cs?'Kontrola':'Review'} <code>{verified.receipt}</code></p>
      </details>
    </div>}
  </section>
}
