import {useState} from 'react'

import type {GroupProgress, TourPreview, TourView} from '../../api/calendarTour'

export type GroupTieCase = NonNullable<GroupProgress['tie_case']>
export type GroupTie = {editionId:string; name:string; tie:GroupTieCase}

/** Every group that waits for the explicit order of its tied players (Master 15.14). */
export function groupTies(view: TourView | undefined): GroupTie[] {
  return Object.entries(view?.groups ?? {}).flatMap(([editionId, progress]) => progress.tie_case ? [{
    editionId, tie:progress.tie_case,
    name:view?.state?.editions.find(item => item.edition.edition_id === editionId)?.edition.name ?? editionId,
  }] : [])
}

export function groupTieOrder(review: TourPreview): string[] {
  const {ordered_player_ids:order} = review.command.data
  return Array.isArray(order) ? order.map(String) : []
}

/** The order starts empty. No list order, ranking or draw is offered as a default decision. */
export function ManagedGroupTie({item, names, cs, locked, saved, onReview}: {
  item:GroupTie; names:Map<string,string>; cs:boolean; locked:boolean; saved:boolean
  onReview:(item:GroupTie, order:string[], reason:string) => void
}): JSX.Element {
  const {tie, name} = item
  const [order, setOrder] = useState<string[]>(() => tie.player_ids.map(() => ''))
  const [reason, setReason] = useState('')
  const complete = order.every(Boolean) && new Set(order).size === tie.player_ids.length
  const ready = complete && Boolean(reason.trim()) && saved
  return <form onSubmit={event => {
    event.preventDefault()
    if (!locked && ready) onReview(item, order, reason.trim())
  }}>
    <fieldset disabled={locked}>
      <legend>{cs ? 'Úplná shoda' : 'Complete tie'}: {name}, {cs ? 'skupina' : 'group'} {tie.group_index}</legend>
      <p role="alert">{cs
        ? 'O pořadí těchto hráčů nerozhodly výhry, body, vzájemné zápasy ani poměry her a míčků. Turnaj čeká na vaše rozhodnutí.'
        : 'Wins, points, head-to-head and the game and ball ratios did not order these players. The tournament waits for your decision.'}</p>
      <p>{tie.player_ids.map(id => names.get(id) ?? id).join(', ')}</p>
      {!saved && <p role="status">{cs ? 'Před rozhodnutím uložte odehrané zápasy.' : 'Save the played matches before deciding.'}</p>}
      <ol>{order.map((picked, index) => <li key={index}><label>
        {cs ? `${index + 1}. ze shodných hráčů` : `Tied player ${index + 1}`}{' '}
        <select required value={picked} onChange={event => setOrder(order.map((id, i) => i === index ? event.target.value : id))}>
          <option value="">{cs ? 'Vyberte hráče' : 'Select a player'}</option>
          {tie.player_ids.map(id => <option key={id} value={id} disabled={id !== picked && order.includes(id)}>
            {names.get(id) ?? id}
          </option>)}
        </select>
      </label></li>)}</ol>
      <label>{cs ? 'Důvod rozhodnutí' : 'Reason for the decision'}{' '}
        <textarea required rows={2} maxLength={1000} value={reason} onChange={event => setReason(event.target.value)}/>
      </label>{' '}
      <button type="submit" disabled={!ready}>{cs ? 'Zkontrolovat rozhodnutí o shodě' : 'Review the tie decision'}</button>
    </fieldset>
  </form>
}

export function ManagedGroupTieReview({review, names, cs}: {
  review:TourPreview; names:Map<string,string>; cs:boolean
}): JSX.Element {
  return <>
    <p>{cs ? 'Rozhodnout úplnou shodu ve skupině' : 'Decide the complete tie in the group'}</p>
    <ol aria-label={cs ? 'Rozhodnuté pořadí' : 'Decided order'}>
      {groupTieOrder(review).map(id => <li key={id}>{names.get(id) ?? id}</li>)}
    </ol>
    <p>{cs ? 'Důvod' : 'Reason'}: {review.command.audit_reason}</p>
    <p>{cs ? 'Po provedení a uložení zůstane rozhodnutí v historii kariéry. Vrátit se lze jen obnovou starší revize.'
      : 'Once executed and saved, the decision stays in the career history. Only a Restore of an earlier revision goes back.'}</p>
  </>
}

/** The recorded decisions of the Editions that are still shown in the overview. */
export function ManagedGroupTieRecords({view, names, cs}: {
  view:TourView; names:Map<string,string>; cs:boolean
}): JSX.Element | null {
  const rows = Object.entries(view.groups ?? {}).flatMap(([editionId, progress]) =>
    (progress.standings?.admin_tie_resolutions ?? []).map(decision => ({editionId, decision})))
  if (!rows.length) return null
  return <ul aria-label={cs ? 'Rozhodnuté shody ve skupinách' : 'Decided group ties'}>
    {rows.map(({editionId, decision}) => <li key={editionId + decision.case.group_index + decision.case.player_ids.join()}>
      {view.state?.editions.find(item => item.edition.edition_id === editionId)?.edition.name ?? editionId}
      {', '}{cs ? 'skupina' : 'group'} {decision.case.group_index}{': '}
      {decision.ordered_player_ids.map(id => names.get(id) ?? id).join(', ')}.
      {' '}{cs ? 'Důvod' : 'Reason'}: {decision.admin_reason}
    </li>)}
  </ul>
}
