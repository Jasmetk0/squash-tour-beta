import { useEffect, useRef, useState } from 'react'
import { getSavedATPW52Reference } from '../../api/client'
import {
  ALL_WINDOWS, compareW52Reference, readPrivateSlamWindows, SLAM_WINDOWS,
  type ComparisonTarget,
} from '../../api/atpEarthW52Reference'
import { useLanguage } from '../../i18n/LanguageContext'
import {ATP_DATES,SLAM_DATES} from '../../api/atpEarthSourceDates'

type Summary=Awaited<ReturnType<typeof compareW52Reference>>
type Review={status:'idle'|'reading'|'checking'|'file-error'|'revision-error'}|{status:'checked';rows:Summary}

const series=(id:string)=>id.replace(/^atp_\d{4}_(grand_slam_)?/,'').replace(/_/g,' ')
  .replace(/\b[a-z]/g,letter=>letter.toUpperCase()).replace(/^Us /,'US ')
const week=(n:number)=>'W'+String(n).padStart(2,'0')

/** Mount one independent comparison per immutable Run, Branch and Saved head. */
export function ATPEarthW52Reference(target:ComparisonTarget): JSX.Element {
  const cs=useLanguage().language==='cs'
  const canVerify=typeof globalThis.crypto?.subtle?.digest==='function'
  const [review,setReview]=useState<Review>({status:'idle'})
  const request=useRef(0)
  useEffect(()=>()=>{request.current++},[])

  async function check(file:File){
    const active=++request.current
    let local=true
    setReview({status:'reading'})
    try {
      const windows=await readPrivateSlamWindows(file)
      if(active!==request.current)return
      local=false
      setReview({status:'checking'})
      const atp=await getSavedATPW52Reference(target.runId,target.branchId,target.revisionId)
      const rows=await compareW52Reference(atp,target,windows)
      if(active===request.current)setReview({status:'checked',rows})
    }catch{
      if(active===request.current)setReview({status:local?'file-error':'revision-error'})
    }
  }
  return <section data-run-navigation-readonly className="package-apply-step">
    <details>
      <summary>{cs?'Porovnání týdnů ATP a Grand Slamů pro W52 · 2000–2001':
        'Compare ATP and Grand Slam weeks for W52 · 2000–2001'}</summary>
      <p>{cs?'Vyberte uložený ATP Calendar Setup v7 v Runu se začátkem v prvním týdnu roku 2000 a alespoň třemi sezónami.':
        'Use Saved ATP Calendar Setup v7 in a Run starting in the first week of 2000 with at least three seasons.'}</p>
      <p>{cs?'Soubor GS zůstane v prohlížeči. Server ověří uložený kalendář ATP a vrátí týdny pro obě sezóny.':
        'The Grand Slam file stays in this browser. The server verifies the Saved ATP calendar and returns weeks for both seasons.'}</p>
      <label>{cs?'Týdny osmi hlavních soutěží GS':'Eight Grand Slam Main windows'} · <code>slam-w52.json</code>
        <input type="file" disabled={!canVerify} accept=".json,application/json" aria-label="slam-w52.json" onChange={event=>{
          const file=event.target.files?.[0]
          event.target.value=''
          if(file)void check(file)
        }}/>
      </label>
      {!canVerify&&<p role="note">{cs
        ?'Pro ověření souboru je potřeba Web Crypto. Otevřete Admin přes HTTPS nebo na localhostu.'
        :'File verification needs Web Crypto. Open Admin over HTTPS or on localhost.'}</p>}
      {review.status!=='idle'&&<button type="button" onClick={()=>{request.current++;setReview({status:'idle'})}}>
        {cs?'Vymazat porovnání':'Clear comparison'}
      </button>}
      {review.status==='reading'&&<p role="status">{cs?'Ověřuji místní soubor…':'Checking local file…'}</p>}
      {review.status==='checking'&&<p role="status">{cs?'Porovnávám obě sezóny…':'Comparing both seasons…'}</p>}
      {review.status==='file-error'&&<p role="alert" className="error">{cs
        ?'Soubor GS neodpovídá ověřenému výstupu pro roky 2000–2001. Použijte původní soubor slam-w52.json.'
        :'Grand Slam input does not match the pinned 2000–2001 projection. Use the original slam-w52.json.'}</p>}
      {review.status==='revision-error'&&<p role="alert" className="error">{cs
        ?'Nelze ověřit týdny obou sezón. Zkontrolujte kalendář W52, uloženou verzi ATP a aktuální revizi.'
        :'Unable to verify both seasons. Check the W52 calendar, the Saved ATP version and the current revision.'}</p>}
      {review.status==='checked'&&<div data-w52-comparison>
        <h4>{cs?'Shoda týdnů pro 138 edic':'Matching week windows for 138 editions'}</h4>
        <p role="status">{cs?'Herní akceptace čeká na schválení pravidel a odehrání obou sezón.':
          'Sporting acceptance requires approved rules and two completed seasons.'} <strong>0 / 138</strong></p>
        <div className="table-scroll"><table>
          <thead><tr>
            <th>{cs?'Sezóna':'Season'}</th><th>ATP</th><th>GS</th>
            <th>{cs?'Obsazené týdny':'Occupied weeks'}</th>
            <th>{cs?'Týdny se souběhem':'Weeks with overlap'}</th>
            <th>{cs?'Nejvíce souběžných edic':'Peak concurrent events'}</th>
          </tr></thead>
          <tbody>{review.rows.map((row,i)=><tr key={row.year}>
            <th scope="row">{row.year} · S{i+1}</th>
            <td>{row.atp}</td><td>{row.majors.length}</td><td>{row.occupied}</td>
            <td>{row.parallel}</td><td>{row.peak}</td>
          </tr>)}</tbody>
        </table></div>
        {review.rows.map(row=><p key={row.year}><strong>{row.year}</strong> · {row.majors.map(item=>
          series(item.id)+' '+item.weeks.map(week).join('–')).join(' · ')}</p>)}
        {review.rows.flatMap(row=>row.changes.map(({first,second,original,commonWeeks})=>
          <aside key={first.id+'/'+second.id} data-w52-boundary className="notice">
            <h4>{cs?'Překryv se po převodu do W52 liší':'Overlap changes in W52'}</h4>
            <p>{original
              ? <>{cs?'Společný termín ve zdrojích':'Shared source dates'}{' · '}
                <time dateTime={original.start}>{original.start}</time>
                {original.start!==original.end && <> – <time dateTime={original.end}>{original.end}</time></>}
                {cs?'. Promítnuté týdny se nepřekrývají.':'. The projected weeks do not overlap.'}</>
              : <>{cs?'Zdrojová data se nepřekrývají. Společné týdny po převodu':
                'The original dates do not overlap. Shared weeks after projection'} · {commonWeeks.map(week).join(', ')}</>}</p>
            <ul>{[first,second].map(e=><li key={e.id}>
              <strong>{series(e.id)}</strong>{' · '}{e.category==='grand_slam'?
                (cs?'Hlavní soutěž GS':'Grand Slam Main'):(cs?'Termín turnaje ATP':'ATP event dates')}
              {' · '}<time dateTime={e.start}>{e.start}</time> – <time dateTime={e.end}>{e.end}</time>
              {' → '}{e.weeks.map(week).join('–')}
              {e.flags.includes('compressed_boundary_iso_week')&&
                (cs?' · započítán pouze týden s většinou dnů':' · only the majority week was counted')}
            </li>)}</ul>
            <p>{cs?'Před schválením rozpisu zkontrolujte termíny kvalifikace a zápasů. Ze zdrojových oken nelze určit kolizi konkrétního hráče.':
              'Check qualification and match dates before approving the schedule. These source windows alone cannot establish a player conflict.'}</p>
          </aside>))}
        <p role="note">{cs
          ?'Zdroj GS vychází z indexovaného textu archivu. Přímá kontrola stránek není potvrzená. Chybí termíny kvalifikací i schválené sportovní vazby. Kontrola nemění Run a neřeší práva k distribuci.'
          :'The Grand Slam source uses indexed archive text. Direct page checks remain unconfirmed. Qualification dates and approved sporting bindings are missing. This check leaves the Run unchanged and grants no distribution rights.'}</p>
        <details>
          <summary>{cs?'Revize a kontrolní součty':'Revision and checksums'}</summary>
          <p>Saved <code>{target.revisionId}</code></p>
          <p>GS SHA-256 <code>{SLAM_WINDOWS}</code></p>
          <p>ATP + GS SHA-256 <code>{ALL_WINDOWS}</code></p>
          <p>{cs?'Původní data ATP a příznaky':'Original ATP dates and flags'} · SHA-256 <code>{ATP_DATES}</code></p>
          <p>{cs?'Původní data hlavních soutěží GS':'Original Grand Slam Main dates'} · SHA-256 <code>{SLAM_DATES}</code></p>
        </details>
      </div>}
    </details>
  </section>
}
