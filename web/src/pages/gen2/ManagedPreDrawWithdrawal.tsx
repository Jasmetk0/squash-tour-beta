import {useState} from 'react'

import {
  withdrawalReasons, type WithdrawalOptions, type WithdrawalReason, type WithdrawalReview,
} from '../../api/gen2ManagedWithdrawal'

const reasons:Record<WithdrawalReason,readonly[string,string]> = {
  injury:['zranění','Injury'], illness:['nemoc','Illness'], personal:['osobní důvod','Personal'],
  travel:['přesun','Travel'], ineligible:['ztráta způsobilosti','Ineligible'], other:['jiný důvod','Other'],
}
const lanes = {
  main:['Hlavní los','Main'], qualification:['Kvalifikace','Qualification'], reserve:['Rezerva','Reserve'],
} as const

export function ManagedPreDrawWithdrawal({options, names, cs, locked, onReview}:{
  options:WithdrawalOptions; names:Map<string,string>; cs:boolean; locked:boolean
  onReview:(ids:string[],reason:WithdrawalReason)=>void
}) {
  const [picked,setPicked] = useState<string[]>([])
  const [reason,setReason] = useState<WithdrawalReason|''>('')
  const lang = cs ? 0 : 1
  return <details>
    <summary>{cs ? 'Zaznamenat odhlášení před losem' : 'Record a withdrawal before the draw'}</summary>
    <form onSubmit={event => {
      event.preventDefault()
      if (!locked && picked.length && reason) onReview([...picked].sort(),reason)
    }}>
      <fieldset disabled={locked}>
        <legend>{cs ? 'Způsobilí hráči z aktuálního uloženého pole' : 'Eligible players from the current Saved field'}</legend>
        <p>{cs ? 'Označte pouze doložená odhlášení. Náhrady určí zmrazený žebříček, ne Admin.'
          : 'Select only documented withdrawals. The frozen ranking, not Admin, decides any replacements.'}</p>
        <ul>{options.candidates.map(row => <li key={row.id}><label>
          <input type="checkbox" checked={picked.includes(row.id)} disabled={picked.length >= 64 && !picked.includes(row.id)}
            onChange={event => setPicked(event.target.checked ? [...picked,row.id] : picked.filter(id => id !== row.id))}/>
          {names.get(row.id) ?? row.id} · {lanes[row.lane][lang]}
        </label></li>)}</ul>
        <label>{cs ? 'Důvod odhlášení pro všechny označené hráče' : 'Withdrawal reason for all selected players'}
          <select value={reason} required onChange={event => {
            const next = withdrawalReasons.find(value => value === event.target.value)
            setReason(next ?? '')
          }}>
            <option value="">{cs ? 'Vyberte důvod' : 'Select a reason'}</option>
            {withdrawalReasons.map(value => <option value={value} key={value}>{reasons[value][lang]}</option>)}
          </select>
        </label>
        <button type="submit" disabled={!picked.length || !reason}>{cs ? 'Zkontrolovat odhlášení' : 'Review withdrawal'}</button>
      </fieldset>
    </form>
  </details>
}

export function ManagedPreDrawWithdrawalReview({review,names,cs}:{
  review:WithdrawalReview; names:Map<string,string>; cs:boolean
}) {
  const lang = cs ? 0 : 1
  const who = (ids:string[]) => ids.map(id => names.get(id) ?? id).join(', ') || '—'
  return <>
    <p>{cs ? 'Odhlášení před losem' : 'Withdrawal before the draw'}: {who(review.removed)} · {reasons[review.reason][lang]}</p>
    <table>
      <thead><tr><th scope="col">{cs ? 'Pole' : 'Field'}</th><th scope="col">{cs ? 'Před' : 'Before'}</th>
        <th scope="col">{cs ? 'Po' : 'After'}</th></tr></thead>
      <tbody>{(Object.keys(lanes) as (keyof typeof lanes)[]).map(lane => <tr key={lane}>
        <th scope="row">{lanes[lane][lang]}</th><td>{who(review.before[lane])}</td><td>{who(review.after[lane])}</td>
      </tr>)}</tbody>
    </table>
    <p>{cs ? 'Potvrzení odhlášení neuloží kariéru ani nevytvoří los.'
      : 'Confirming the withdrawal does not save the career or make the draw.'}</p>
  </>
}
