import { useEffect, useState } from 'react'

import {
  executeManagedManual, inspectManagedManual, previewManagedManual, saveManagedManual,
  type ManualResult, type ManualReview, type ManualView,
} from '../../api/gen2Managed'
import { newCommandId } from '../../admin/branchSimulation'
import { SectionCard } from '../../components/RunScopedUi'
import { useLanguage } from '../../i18n/LanguageContext'
import { useManagedOperation } from './managedOperation'

type AuthoredPlayer = {name: string; country: string; birthYear: string; birthWeek: string; technique: string}
const firstPlayer = (): AuthoredPlayer => ({name: '', country: 'CZE', birthYear: '1976', birthWeek: '1', technique: '80'})

const whole = (raw: string, minimum: number, maximum: number) =>
  /^\d+$/.test(raw) && Number.isSafeInteger(Number(raw)) && Number(raw) >= minimum && Number(raw) <= maximum

function validPlayer(input: AuthoredPlayer): boolean {
  return Boolean(input.name.trim() && /^[A-Z]{3}$/.test(input.country)
    && whole(input.birthYear, 1900, 2100) && whole(input.birthWeek, 1, 61) && whole(input.technique, 1, 99))
}

// Fixed, explicit exhibition inputs using the existing authored-player DTO.
// They are shown during review, not used as a career generator or inferred country profile.
function playerIntent(input: AuthoredPlayer, playerId: string): Record<string, unknown> {
  return {player: {
    player_id: playerId, name: input.name.trim(), country_code: input.country,
    nationality: input.country, birth_year: Number(input.birthYear), birth_year_week: Number(input.birthWeek),
    current_ability: 80, potential_ability: 86, potential_tier: 'A', career_stage: 'prime',
    play_style: 'balanced', archetype: 'all_court',
    attributes: {technique: Number(input.technique), movement: 80, physical: 79, mental: 81, consistency: 80, clutch: 80, recovery: 80},
    hidden_career_traits: {potential_ceiling: 90, growth_curve: 'steady', professionalism: 0.8, ambition: 0.8,
      travel_tolerance: 0.8, schedule_aggression: 0.6, injury_proneness: 0.2, resilience: 0.8},
    created_for_season: '2000/2001', actor: 'admin', reason: 'Reviewed authored Gen II standalone exhibition player',
  }}
}

function MatchResult({ result, signed, names, cs }: {
  result: ManualResult; signed: boolean; names: Map<string, string>; cs: boolean
}): JSX.Element {
  const who = (playerId: string) => names.get(playerId) ?? playerId
  return <SectionCard title={cs ? 'Výsledek zápasu' : 'Match result'}>
    <p>{signed ? (cs ? 'Uložený zápas' : 'Saved match') : (cs ? 'Neuložený výsledek' : 'Unsaved result')}</p>
    <p>{cs ? 'Vítěz' : 'Winner'}: <strong>{who(result.winner_player_id)}</strong></p>
    <p>{who(result.player_a_id)} {result.sets_won[result.player_a_id]} : {result.sets_won[result.player_b_id]} {who(result.player_b_id)}</p>
    <ul aria-label={cs ? 'Výsledky her' : 'Game scores'}>
      {result.sets.map(game => <li key={game.set_number}>
        {cs ? 'Hra' : 'Game'} {game.set_number}: {who(game.winner_player_id)} {game.winner_games}:{game.loser_games} {who(game.loser_player_id)}
      </li>)}
    </ul>
    <details>
      <summary>{cs ? 'Průběh výměn' : 'Rally log'} ({result.rally_log.events.length})</summary>
      <table>
        <caption>{who(result.player_a_id)} : {who(result.player_b_id)}</caption>
        <thead><tr>
          <th scope="col">{cs ? 'Výměna' : 'Rally'}</th><th scope="col">{cs ? 'Hra' : 'Game'}</th>
          <th scope="col">{cs ? 'Vítěz' : 'Winner'}</th><th scope="col">{cs ? 'Skóre' : 'Score'}</th>
          <th scope="col">{cs ? 'Čas (s)' : 'Time (s)'}</th>
        </tr></thead>
        <tbody>
          {result.rally_log.events.map(rally => <tr key={rally.rally_index}>
            <td>{rally.rally_index}</td><td>{rally.set_number}</td>
            <td>{rally.winner_player_id ? who(rally.winner_player_id) : rally.official_resolution}</td>
            <td>{rally.score_after.points_a}:{rally.score_after.points_b}</td><td>{rally.elapsed_seconds.toFixed(1)}</td>
          </tr>)}
        </tbody>
      </table>
    </details>
  </SectionCard>
}

export function ManagedManualCareer({ run, branch }: {run: string; branch: string}): JSX.Element {
  const cs = useLanguage().language === 'cs'
  const operation = useManagedOperation()
  const [view, setView] = useState<ManualView>()
  const [player, setPlayer] = useState<AuthoredPlayer>(firstPlayer)
  const [seed, setSeed] = useState('777')
  const [review, setReview] = useState<ManualReview>()
  const [attempted, setAttempted] = useState(false)
  const [notice, setNotice] = useState<string>()

  function refresh() {
    void operation.run(signal => inspectManagedManual(run, branch, signal), next => {
      setView(next); setReview(undefined); setAttempted(false); setNotice(undefined)
    }, () => { setView(undefined); setReview(undefined); setAttempted(false); setNotice(undefined) })
  }

  useEffect(refresh, [run, branch])

  function change(key: keyof AuthoredPlayer, value: string) {
    setPlayer(input => ({...input, [key]: value}))
    setReview(undefined)
    setNotice(undefined)
    operation.clearError()
  }

  function reviewPlayer() {
    if (!view || review || view.draft.players.length >= 2 || !validPlayer(player)) return
    const id = newCommandId()
    void operation.run(signal => previewManagedManual(view, 'add-player', id, playerIntent(player, id), signal), setReview)
  }

  const dirty = Boolean(view?.draft_version)
  const canMatch = view?.saved.players.length === 2 && !dirty && view.draft.match === null
  const matchSeedValid = whole(seed, 0, Number.MAX_SAFE_INTEGER)
  function reviewMatch() {
    if (!view || review || !canMatch || !matchSeedValid) return
    const [a, b] = view.saved.players
    void operation.run(signal => previewManagedManual(view, 'simulate', newCommandId(), {
      player_a_id: a.player_id, player_b_id: b.player_id, seed: Number(seed),
    }, signal), setReview)
  }

  function accept() {
    if (!view || !review) return
    setAttempted(true)
    void operation.run(signal => executeManagedManual(view, review, signal), next => {
      setView(next)
      setReview(undefined)
      setAttempted(false)
      if (review.command.action === 'add-player') setPlayer(firstPlayer())
      setNotice(cs ? 'Změna je v pracovní verzi. Uložte ji do kariéry.' : 'Change is in the Working Draft. Save it to the career.')
    })
  }

  function save() {
    if (!view || !dirty || review || attempted) return
    void operation.run(signal => saveManagedManual(view, signal), saved => {
      setView(saved)
      setNotice(cs ? 'Kariéra uložena.' : 'Career saved.')
    }, () => {
      // Save does not have a command key; its scope is an exact CAS. Do not
      // try it again against an unconfirmed response. Read the actual HEAD.
      setView(undefined)
      setNotice(cs ? 'Před dalším uložením načtěte skutečný stav.' : 'Reload the actual state before saving again.')
    })
  }

  return <>
    <p>Run <code>{run}</code> · Branch <code>{branch}</code></p>
    <button type="button" disabled={operation.busy} onClick={refresh}>{cs ? 'Načíst stav kariéry' : 'Reload career state'}</button>
    {operation.busy && <p role="status">{cs ? 'Probíhá požadavek…' : 'Request in progress…'}</p>}
    {operation.error && <p role="alert">{operation.error}</p>}
    {notice && <p role="status">{notice}</p>}
    {view && <>
      <p>{cs ? 'Uložená revize' : 'Saved revision'} <code>{view.saved_head_revision_id}</code> · {dirty ? 'Working Draft' : 'Saved'}</p>
      <SectionCard title={cs ? 'Soupiska' : 'Roster'}>
        <p>{cs ? 'Uložení hráči' : 'Saved players'}: {view.saved.players.length}. {cs ? 'Hráči v pracovní verzi' : 'Draft players'}: {view.draft.players.length}.</p>
        <ul>{view.draft.players.map(item => <li key={item.player_id}>{item.name} ({item.country_code})</li>)}</ul>
        {view.draft.players.length < 2 && <form onSubmit={event => {event.preventDefault(); reviewPlayer()}}>
          <fieldset disabled={operation.busy || attempted}>
            <legend>{cs ? 'Ručně přidat hráče' : 'Add an authored player'}</legend>
            <label>{cs ? 'Jméno hráče' : 'Player name'}
              <input value={player.name} maxLength={120} required onChange={event => change('name', event.target.value)} />
            </label>
            <label>{cs ? 'Kód země (3 znaky)' : 'Country code (3 letters)'}
              <input value={player.country} maxLength={3} pattern="[A-Z]{3}" required onChange={event => change('country', event.target.value.toUpperCase())} />
            </label>
            <label>{cs ? 'Rok narození' : 'Birth year'}
              <input type="number" value={player.birthYear} min={1900} max={2100} required onChange={event => change('birthYear', event.target.value)} />
            </label>
            <label>{cs ? 'Týden narození' : 'Birth week'}
              <input type="number" value={player.birthWeek} min={1} max={61} required onChange={event => change('birthWeek', event.target.value)} />
            </label>
            <label>{cs ? 'Technika' : 'Technique'}
              <input type="number" value={player.technique} min={1} max={99} required onChange={event => change('technique', event.target.value)} />
            </label>
            <button type="submit" disabled={!validPlayer(player) || Boolean(review)}>{cs ? 'Zkontrolovat hráče' : 'Review player'}</button>
          </fieldset>
        </form>}
      </SectionCard>
      {canMatch && <SectionCard title={cs ? 'Samostatný zápas' : 'Standalone match'}>
        <p>{view.saved.players[0].name} : {view.saved.players[1].name}</p>
        <label>{cs ? 'Seed zápasu' : 'Match seed'}
          <input type="number" min={0} value={seed} disabled={operation.busy || attempted}
            onChange={event => {setSeed(event.target.value); setReview(undefined); operation.clearError()}} />
        </label>
        <button type="button" disabled={!matchSeedValid || operation.busy || Boolean(review)} onClick={reviewMatch}>
          {cs ? 'Zkontrolovat zápas' : 'Review match'}
        </button>
      </SectionCard>}
      {review && <SectionCard title={cs ? 'Kontrola příkazu' : 'Command review'}>
        {review.command.action === 'add-player' ? <>
          <p>{player.name.trim()} · {player.country} · {player.birthYear}/W{player.birthWeek} · {cs ? 'Technika' : 'Technique'} {player.technique}</p>
          <details>
            <summary>{cs ? 'Přesné zadané hodnoty (testovací profil)' : 'Exact authored values (exhibition profile)'}</summary>
            <pre>{JSON.stringify(review.command.data.player, null, 2)}</pre>
          </details>
        </> : <p>{view.saved.players.map(item => item.name).join(' : ')} · Seed {seed}</p>}
        {attempted && operation.error && <p>{cs
          ? 'Příkaz nebyl potvrzen. Zopakujte stejný příkaz nebo načtěte stav.'
          : 'The command is unconfirmed. Retry exactly this command or reload the actual state.'}</p>}
        <button type="button" disabled={operation.busy} onClick={accept}>{review.command.action === 'add-player'
          ? (cs ? 'Potvrdit hráče' : 'Confirm player') : (cs ? 'Potvrdit a odehrát zápas' : 'Confirm and play match')}</button>{' '}
        {!attempted && <button type="button" disabled={operation.busy} onClick={() => setReview(undefined)}>
          {cs ? 'Zrušit kontrolu příkazu' : 'Cancel command review'}
        </button>}
      </SectionCard>}
      <button type="button" disabled={!dirty || operation.busy || Boolean(review)} onClick={save}>
        {cs ? 'Uložit kariéru' : 'Save career'}
      </button>
      {view.draft.match && <MatchResult result={view.draft.match.result} signed={view.saved.match !== null}
        names={new Map(view.draft.players.map(item => [item.player_id, item.name]))} cs={cs} />}
    </>}
  </>
}
