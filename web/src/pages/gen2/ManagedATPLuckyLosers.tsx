import {useState} from 'react'

import type {ManagedTour} from '../../api/gen2ManagedTour'
import {
  confirmLLOffers, inspectLLOffers, previewLLOffers, type Answer, type LLField, type LLReview,
} from '../../api/gen2ATPLuckyLosers'
import type {useManagedOperation} from './managedOperation'

type Props = {
  current:ManagedTour;cs:boolean;names:Map<string,string>;locked:boolean
  operation:ReturnType<typeof useManagedOperation>
  setOpen:(value:boolean)=>void
  onDraft:(draft:ManagedTour)=>void
  onUncertain:()=>void
}

function Placements({review,cs,who}:{review:LLReview;cs:boolean;who:(id:string)=>string}) {
  const skipped = (id:string)=>{
    const row = review.offers.responses.find(r=>r.player_id===id)
    const reason = row?.status === 'declined' ? cs?'odmítl':'declined'
      : row?.status === 'unavailable' ? cs?'nedostupný':'unavailable'
      : cs?'již obsadil místo':'already assigned'
    return who(id)+' ('+reason+')'
  }
  return <section aria-label={cs?'Navržené změny losu':'Proposed replacements'}>
    <p>{cs?'Původní pozice zůstávají. Náhradníci nepřebírají nasazení.'
      :'Each replacement keeps the physical place without inheriting a seed.'}</p>
    <ol>{review.seats.map(s=><li key={s.placeholder_id}>
      <strong>{s.placeholder_id} · {cs?'pozice':'position'} {s.physical_slot_index}</strong>
      {' · '}{who(s.withdrawn_player_id)}
      {s.vacated_seed_number && ' (#'+s.vacated_seed_number+')'}
      {' → '}{who(s.replacement_player_id)} ({cs?'priorita':'priority'} {s.priority_ordinal})
      {s.skipped.length>0 && <p>{cs?'Přeskočení hráči':'Skipped players'} · {s.skipped.map(skipped).join(', ')}</p>}
    </li>)}</ol>
    <p>{cs?'Potvrzením uzavřete toto okno v pracovní verzi. Potom změny zkontrolujte a uložte.'
      :'Confirming closes this window in the Working Draft. Review and save the changes separately.'}</p>
  </section>
}

export function ManagedATPLuckyLosers({current,cs,names,locked,operation,setOpen,onDraft,onUncertain}:Props) {
  const [field,setField] = useState<LLField>()
  const [withdrawals,setWithdrawals] = useState<string[]>([])
  const [answers,setAnswers] = useState<Record<string,Answer|undefined>>({})
  const [review,setReview] = useState<LLReview>()
  const who = (id:string) => names.get(id) ?? id
  function begin() {
    void operation.run(signal=>inspectLLOffers(current,signal),next=>{setField(next);setOpen(true)})
  }
  function cancel() {
    setOpen(false)
    setField(undefined)
    setReview(undefined)
    setWithdrawals([])
    setAnswers({})
    operation.clearError()
  }
  if (!field) return <button type="button" disabled={locked} onClick={begin}>
    {cs?'Zkontrolovat nabídky Lucky Losers':'Review Lucky Loser offers'} · M28 / Q16
  </button>

  const replies = field.candidates.flatMap(({player_id})=>{
    const status = answers[player_id]
    return status ? [{player_id,status}] : []
  })
  const complete = replies.length === field.candidates.length
  const sufficient = replies.filter(r=>r.status==='available').length >= withdrawals.length
  const actionable = complete && sufficient && withdrawals.length > 0
  const label = (player:string)=>{
    const occupant = field.occupants.find(p=>p.player_id === player)!
    const seed = occupant.seed_number ? ' · #'+occupant.seed_number : ''
    return (cs?'Pozice ':'Position ')+occupant.physical_slot_index+' · '+who(player)+seed+
      (occupant.section_id?' · '+occupant.section_id:'')
  }
  const preview = () => {
    if (!actionable || review || locked) return
    void operation.run(signal=>previewLLOffers(current,field,withdrawals,replies,signal),setReview,onUncertain)
  }
  const confirm = () => {
    if (!review || locked) return
    void operation.run(signal=>confirmLLOffers(current,field,review,signal),onDraft,onUncertain)
  }
  return <fieldset disabled={locked} aria-label={cs?'Nabídky Lucky Losers':'Lucky Loser offers'}>
    <legend>Lucky Losers · S1 W1 · M28 / Q16</legend>
    <p>{cs?'Syntetický test. Po dvou kvalifikačních oknech je los ve třetím okně hlavní soutěže uzavřený. Zadejte odhlášení v pořadí, v jakém přišla.'
      :'Synthetic test. After two Q windows this is the third, frozen Main window. Enter withdrawals in chronological order.'}</p>
    <fieldset disabled={!!review}>
      <legend>{cs?'Odhlášení z hlavní soutěže':'Main withdrawals'}</legend>
      <label>{cs?'Přidat odhlášení':'Add withdrawal'}{' '}
        <select value="" disabled={withdrawals.length>=field.candidates.length} onChange={event=>{
          const id = event.target.value
          if(id && !withdrawals.includes(id))setWithdrawals([...withdrawals,id])
        }}>
          <option value="">{cs?'Vyberte hráče':'Choose player'}</option>
          {field.occupants.filter(p=>!withdrawals.includes(p.player_id)).map(p=>
            <option key={p.player_id} value={p.player_id}>{label(p.player_id)}</option>)}
        </select>
      </label>
      <ol>{withdrawals.map(id=><li key={id}>{label(id)}{' '}
        <button type="button" onClick={()=>setWithdrawals(withdrawals.filter(p=>p!==id))}>
          {cs?'Odebrat':'Remove'} {who(id)}
        </button>
      </li>)}</ol>
      <table>
        <caption>{cs?'Pořadí podle kola a turnajového žebříčku':'Priority by round reached and tournament ranking'}</caption>
        <thead><tr>
          <th scope="col">#</th><th scope="col">{cs?'Hráč':'Player'}</th><th scope="col">Q</th>
          <th scope="col">{cs?'Pořadí na žebříčku':'Rank'}</th><th scope="col">{cs?'Odpověď':'Response'}</th>
        </tr></thead>
        <tbody>{field.candidates.map(p=><tr key={p.player_id}>
          <td>{p.priority_ordinal}</td><th scope="row">{who(p.player_id)}</th>
          <td>{p.qualification_round_reached}</td><td>{p.tournament_ranking}</td>
          <td><select aria-label={(cs?'Odpověď ':'Response ')+p.priority_ordinal+' · '+who(p.player_id)}
            value={answers[p.player_id]??''}
            onChange={event=>setAnswers({...answers,[p.player_id]:event.target.value as Answer || undefined})}>
            <option value="">{cs?'Vyberte odpověď':'Choose response'}</option>
            <option value="available">{cs?'K dispozici':'Available'}</option>
            <option value="declined">{cs?'Odmítl':'Declined'}</option>
            <option value="unavailable">{cs?'Nedostupný':'Unavailable'}</option>
          </select></td>
        </tr>)}</tbody>
      </table>
    </fieldset>
    {complete && !sufficient && <p role="status">{cs
      ? 'Počet dostupných náhradníků nestačí. Externí náhradníci nejsou součástí tohoto testu.'
      : 'Too few available candidates. External reserves are outside this test.'}</p>}
    {review ? <>
      <Placements review={review} cs={cs} who={who}/>
      <button type="button" onClick={confirm}>{cs?'Potvrdit místa Lucky Losers':'Confirm Lucky Loser places'}</button>{' '}
      <button type="button" onClick={()=>setReview(undefined)}>{cs?'Upravit odpovědi':'Edit offers'}</button>
    </> : <button type="button" disabled={!actionable} onClick={preview}>
      {cs?'Náhled míst Lucky Losers':'Preview Lucky Loser places'}
    </button>}{' '}
    <button type="button" onClick={cancel}>{cs?'Zavřít bez změn':'Close without changes'}</button>
  </fieldset>
}
