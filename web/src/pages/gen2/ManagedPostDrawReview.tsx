import {useState} from 'react'

import type {TourView} from '../../api/calendarTour'
import {inspectPostDrawReview, type PostDrawReview, type PostDrawSelector} from '../../api/gen2ManagedPostDrawReview'
import {useManagedOperation} from './managedOperation'

const dispositions: Record<PostDrawReview['disposition'], [string,string]> = {
  slot_not_occupied:['Pozice zatím nemá hráče.', 'This slot has no confirmed player.'],
  edition_complete:['Turnaj je dokončen.', 'The Edition is complete.'],
  walkover_required:['Hráč už v hlavním losu hrál a postoupil. Náhradníka nelze dosadit.',
    'The player already played and advanced in Main. A replacement cannot be inserted.'],
  already_eliminated:['Hráč už z hlavního losu vypadl.', 'The player has already been eliminated from Main.'],
  availability_and_policy_required:['Pořadí poražených je ověřené; před náhradou je nutné ověřit dostupnost a pravidla.',
    'Qualification loser order is verified; availability and policy must be checked before any replacement.'],
  replacement_review_blocked:['Pořadí pro případnou náhradu není ověřeno.', 'Replacement order is not verified.'],
}

const qualification: Record<PostDrawReview['qualification'], [string,string]> = {
  qualification_not_started:['Kvalifikace ještě nezačala.', 'Qualification has not started.'],
  qualification_in_progress:['Kvalifikace ještě neskončila.', 'Qualification is still in progress.'],
  qualification_loss_evidence_unsupported:['Z této kvalifikace nelze ověřit úplné pořadí poražených.', 'This Qualification has unsupported evidence for a complete loser order.'],
  qualification_loser_not_ranked:['Některý poražený chybí v ověřeném žebříčku.', 'A Qualification loser is missing from the verified ranking.'],
  qualification_order_bound:['Ověřené pořadí poražených z kvalifikace', 'Verified Qualification loser order'],
  not_requested_for_closed_or_unoccupied_slot:['', ''],
}

type Props = {view: TourView; snapshot: string; selector: PostDrawSelector; cs: boolean}

export function ManagedPostDrawReview(props: Props): JSX.Element {
  // Remount even when only the sporting snapshot, Saved revision, or Draw changes.
  const {view,snapshot,selector} = props
  const key = JSON.stringify([view.run_id,view.branch_id,view.saved_head_revision_id,snapshot,
    selector.editionId,selector.savedRoot,selector.draw,selector.slots])
  return <PositionPanel key={key} {...props} />
}

function PositionPanel({view, snapshot, selector, cs}: Props): JSX.Element {
  const [picked, setPicked] = useState('')
  const who = (id: string) => view.players.find(item => item.player_id === id)?.name ?? id
  const draw = view.state?.editions.find(row => row.edition.edition_id === selector.editionId)?.draw?.main?.slots
  return <fieldset>
    <legend>{cs ? 'Odhlášení po losu: kontrola bez změn' : 'Post-draw withdrawal review (read only)'}</legend>
    <p>{cs ? 'Dostupnost ani způsobilost náhradníků a uzavření losu nejsou ověřeny. Tato kontrola nemění kariéru.'
      : 'Replacement eligibility, availability, and Draw freeze are not verified. This review does not change the career.'}</p>
    <label>{cs ? 'Pozice v hlavním losu' : 'Main Draw slot'}
      <select value={picked} onChange={event => setPicked(event.target.value)}>
        <option value="">{cs ? 'Vyberte pozici' : 'Select a slot'}</option>
        {selector.slots.map(slot => {
          const player = draw?.find(row => row.slot_index === slot)?.player_id
          return <option key={slot} value={slot}>{player ? `${slot} · ${who(player)}` : slot}</option>
        })}
      </select>
    </label>
    {picked && <SlotReview key={picked} view={view} snapshot={snapshot} selector={selector} cs={cs} slot={Number(picked)} />}
  </fieldset>
}

function SlotReview({view,snapshot,selector,cs,slot}: Props & {slot:number}): JSX.Element {
  const operation = useManagedOperation()
  const [review,setReview] = useState<PostDrawReview>()
  const lang = cs ? 0 : 1
  const who = (id: string) => view.players.find(item => item.player_id === id)?.name ?? id
  return <>
    <button type="button" disabled={operation.busy} onClick={() => {
      setReview(undefined)
      void operation.run(signal => inspectPostDrawReview(view,snapshot,selector,slot,signal),setReview)
    }}>{cs ? 'Načíst ověřený stav pozice' : 'Read verified slot status'}</button>
    {operation.busy && <p role="status">{cs ? 'Probíhá ověření…' : 'Checking the Saved slot…'}</p>}
    {operation.error && <p role="alert">{cs ? 'Kontrolu se nepodařilo ověřit. Načtěte znovu stav turnaje.'
      : 'Could not verify this review. Reload the tournament state.'}</p>}
    {review && <div aria-live="polite">
      {review.playerId && <p>{cs ? 'Hráč na pozici' : 'Player in slot'}: {who(review.playerId)}</p>}
      <p>{dispositions[review.disposition][lang]}</p>
      {qualification[review.qualification][lang] && <p>{qualification[review.qualification][lang]}</p>}
      {!!review.candidates.length && <ol>{review.candidates.map(item => <li key={item.id}>
        {who(item.id)} · {cs ? 'kolo kvalifikace' : 'Qualification round'} {item.round} · {cs ? 'pořadí v žebříčku' : 'ranking'} {item.rank}
      </li>)}</ol>}
    </div>}
  </>
}
