import { useState } from 'react'
import { BestNReview, reviewBestN, type ReviewedPolicy } from './BestNReview'
import { useLanguage } from '../../i18n/LanguageContext'
import { newCommandId } from '../../admin/branchSimulation'
import { adoption, execute, preview, save, selection, type Action, type Active, type Preview, type Scope } from './api'

type Props = {
  scope: Scope
  current: Active
  locked: boolean
  submit: (work: (signal: AbortSignal) => Promise<Active | void>, writing?: boolean) => void
}

function Impact({ review, current }: { review: Preview; current: Active }) {
  const cs = useLanguage().language === 'cs'
  const { command, impact } = review
  const field = selection(review)
  const names = new Map(current.data.players.map(p => [p.player_id, p.name]))
  const [detail, showDetail] = useState(false)
  return <article data-testid="review" data-action={command.action}>
    <h3>Preview · {command.action} {command.edition_id}</h3>
    <p>{command.audit_reason} · Seed {command.seed}</p>
    {field && <table data-testid="finals-field">
      <caption>{field.finals_event_id} · {field.participant_capacity}</caption>
      <thead><tr><th>Race</th><th>{cs ? 'Hráč' : 'Player'}</th><th>{cs ? 'Body' : 'Points'}</th>
        <th>{cs ? 'Postup' : 'Qualified via'}</th></tr></thead>
      <tbody>{field.participants.map(p => <tr key={p.player_id}>
        <td>{p.race_rank}</td><td>{names.get(p.player_id) ?? p.player_id}</td>
        <td>{p.race_points}</td><td>{p.qualification_source === 'race' ? 'Race' :
          (cs ? 'Přímý postup · ' : 'Direct · ') + p.direct_entry_event_ids.join(', ')}</td>
      </tr>)}</tbody>
    </table>}
    {command.action === 'adopt-saved-draw' && <p>{String(command.data.event_id)} · {JSON.stringify(command.data.schedule)}</p>}
    {impact.selected_match_ids && <p>Slot {impact.slot} · {impact.selected_match_ids.join(', ')}</p>}
    {impact.target_week && <p>→ S{impact.target_week.season_index + 1} W{impact.target_week.week}</p>}
    {impact.results?.map(row => <p key={row.player_id}>
      {names.get(row.player_id) ?? row.player_id} · {row.main_points + row.qualification_points}
    </p>)}
    <details onToggle={e => showDetail(e.currentTarget.open)}><summary>{cs ? 'Vstupy a dopady operace' : 'Inputs and impact'}</summary>
      {detail && <pre style={{maxHeight: '22rem', overflow: 'auto'}}>{JSON.stringify(review, null, 2)}</pre>}
    </details>
  </article>
}

export function TourActions({ scope, current, locked, submit }: Props) {
  const cs = useLanguage().language === 'cs'
  const { saved, next_slot: slot, live_editions, transition_blockers: week,
    season_transition_blockers: season, pending_opening_entry: entry } = current.data
  const [reason, setReason] = useState('')
  const [seed, setSeed] = useState('231')
  const [match, setMatch] = useState('')
  const [review, setReview] = useState<Preview>()
  const [policy, setPolicy] = useState<ReviewedPolicy>()
  const [best, setBest] = useState('')
  const changeAvailable = current.data.current_best_n !== undefined && review?.impact.target_week &&
    (review.command.action === 'transition' || review.command.action === 'season-transition')
  const [approved, approve] = useState(false)
  const [confirmed, confirm] = useState(false)
  const ready = !!reason.trim() && /^-?\d+$/.test(seed) && Number.isSafeInteger(Number(seed))
  const draws = Array.from(new Set([...week, ...season].filter(b => b.startsWith('saved_draw_required:'))
    .map(b => b.slice('saved_draw_required:'.length))))

  function clear() {
    setBest('')
    setPolicy(undefined)
    setReview(undefined)
    approve(false)
    confirm(false)
  }
  function prepare(action: Action, id?: string) {
    clear()
    submit(async signal => {
      const resolving = action === 'resolve-live-entry'
      const data = action === 'adopt-saved-draw' ? await adoption(scope, current, id!, signal)
        : resolving ? entry!.command_data! : action === 'next-match' && match ? {match_id: match} : {}
      const proposed = await preview(scope, current, {
        action, data, command_id: resolving ? entry!.command_id : newCommandId(),
        edition_id: action === 'confirm-result' ? id! : null,
        seed: Number(seed), operator_label: 'Admin', audit_reason: reason.trim(),
        expected_saved_head: current.saved_head_revision_id,
        expected_checkpoint_fingerprint: current.checkpoint_fingerprint,
        expected_tour_fingerprint: current.tour_fingerprint
      }, signal)
      if (!signal.aborted) setReview(proposed)
    })
  }
  function propose(transition: Preview) {
    approve(false)
    submit(async signal => {
      const result = await reviewBestN(scope, current, transition, Number(best), signal)
      if (signal.aborted) return
      setBest('')
      setPolicy(result)
      setReview(result.preview)
    })
  }
  function button(action: Action, label: string, id?: string) {
    return <button key={action + id} data-action={action} disabled={!ready} onClick={() => prepare(action, id)}>
      Preview · {label} {id}
    </button>
  }
  return <fieldset disabled={locked}>
    <legend>{cs ? 'Herní operace' : 'Tour operations'}</legend>
    <label>{cs ? 'Důvod operace' : 'Audit reason'}
      <input data-testid="reason" maxLength={1000} value={reason} onChange={e => {clear(); setReason(e.target.value)}}/>
    </label>
    <label>Seed <input value={seed} onChange={e => {clear(); setSeed(e.target.value)}}/></label>
    {entry && <details open><summary>FAX · {entry.command_id}</summary>
      {Object.entries(entry.operations ?? {}).map(([kind, ids]) =>
        <p key={kind}>{kind} · {Array.isArray(ids) ? ids.join(', ') : String(ids)}</p>)}
    </details>}
    {!scope.rankingOnly && slot && <section>
      <h3>Slot {slot.number} · {slot.completed} / {slot.completed + slot.remaining}</h3>
      {slot.blockers?.map(item => <p key={item}>{item}</p>)}
      {slot.conflicts?.map(item => <p key={item.player_id}>{item.player_id} · {item.match_ids.join(', ')}</p>)}
      <select aria-label="Global slot match" value={match} onChange={e => { clear(); setMatch(e.target.value) }}>
        <option value="">{cs ? 'První zbývající zápas' : 'First remaining match'}</option>
        {slot.matches.filter(m => !m.completed).map(m => <option key={m.match_id} value={m.match_id}>
          {m.edition_id} · {m.player_a_id} / {m.player_b_id}
        </option>)}
      </select>
    </section>}
    <div className="actions">
      {!scope.rankingOnly && <>
      {saved && entry?.supported && entry.command_id && entry.command_data &&
        button('resolve-live-entry', cs ? 'Přihlášky a výběr' : 'Entries and selection')}
      {saved && !entry && draws.map(id => button('adopt-saved-draw', cs ? 'Převzít los' : 'Adopt Saved Draw', id))}
      {!entry && !draws.length && slot && !slot.blockers?.length && <>
        {!slot.conflicts?.length && button('next-slot', cs ? 'Další slot' : 'Next slot')}
        {button('next-match', cs ? 'Další zápas' : 'Next match')}
      </>}
      {saved && live_editions.filter(row => row.has_result && !row.confirmed).map(row =>
        button('confirm-result', cs ? 'Potvrdit výsledek' : 'Confirm result', row.edition_id))}
      </>}
      {saved && !week.length && button('transition', cs ? 'Další týden' : 'Week transition')}
      {saved && !season.length && button('season-transition', cs ? 'Další sezona' : 'Season transition')}
    </div>
    {!!week.length && <p>{cs ? 'Přechod týdne blokuje' : 'Week transition blocked by'} · {week.join(', ')}</p>}
    {!!season.length && <p>{cs ? 'Přechod sezony blokuje' : 'Season transition blocked by'} · {season.join(', ')}</p>}
    {review && <>
      <Impact review={review} current={current}/>
      {changeAvailable && <fieldset>
        <legend>{cs ? 'Změnit pravidlo pro příští žebříček' : 'Change the next ranking rule'}</legend>
        <label>Best N · {current.data.current_best_n} → <input data-testid="best-n" inputMode="numeric"
          value={best} onChange={e => {approve(false); setBest(e.target.value)}}/></label>
        <button type="button" data-testid="review-best-n" onClick={() => propose(review)}
          disabled={!/^[1-9]\d*$/.test(best) || !Number.isSafeInteger(Number(best)) || Number(best) === current.data.current_best_n}>
          {cs ? 'Zkontrolovat dopad změny' : 'Review impact'}
        </button>
      </fieldset>}
      {policy && <BestNReview current={current} report={policy.report} cs={cs}/>}
      {best === '' && <>
      <label><input type="checkbox" data-testid="consent" checked={approved} onChange={e => approve(e.target.checked)}/>
        {cs ? 'Potvrzuji zobrazenou operaci v tomto Runu a větvi.' : 'Confirm this operation on the displayed Run and Branch.'}
      </label>
      <button data-testid="execute" disabled={!approved}
        onClick={() => submit(signal => execute(scope, current, review, signal), true)}>
        {policy ? (cs ? 'Potvrdit změnu Best N' : 'Confirm Best N change') : 'Execute'}
      </button></>}
      {(policy || best !== '') && <button type="button" onClick={clear}>{cs ? 'Zrušit kontrolu' : 'Cancel review'}</button>}
    </>}
    {!saved && <>
      <label><input type="checkbox" data-testid="save-consent" checked={confirmed} onChange={e => confirm(e.target.checked)}/>
        {cs ? 'Uložit celý Working Draft jako novou revizi.' : 'Save the entire Working Draft as a new revision.'}
      </label>
      <button data-testid="save" disabled={!confirmed} onClick={() => submit(signal => save(scope, current, signal), true)}>Save</button>
    </>}
  </fieldset>
}
