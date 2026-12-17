import { useEffect, useState } from 'react'

import {
  executeManagedManual, inspectManagedManual, inspectManagedManualMatch, previewManagedManual, saveManagedManual,
  type ManualMatchSummary, type ManualPlayer, type ManualResult, type ManualReview, type ManualView,
} from '../../api/gen2Managed'
import { newCommandId } from '../../admin/branchSimulation'
import { SectionCard } from '../../components/RunScopedUi'
import { useLanguage } from '../../i18n/LanguageContext'
import { useManagedOperation } from './managedOperation'
import {inspectManagedBranches, type ManagedBranchDirectory} from '../../api/gen2ManagedFork'
import { ManagedManualHistory } from './ManagedManualHistory'

type AuthoredPlayer = {name: string; country: string; birthYear: string; birthWeek: string; technique: string}
type PlayerEdit = { original: ManualPlayer; name: string; technique: string }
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

function historicalNames(row: ManualMatchSummary): Map<string, string> {
  return new Map([[row.player_a_id,row.player_a_name],[row.player_b_id,row.player_b_name]])
}

export function ManagedManualCareer({ run, branch, primaryBranch, historyEnabled, directory, onBranchesChanged }: {
  run: string; branch: string; primaryBranch?: string; historyEnabled?: boolean; directory?: ManagedBranchDirectory;
  onBranchesChanged?: (next: ManagedBranchDirectory) => void
}): JSX.Element {
  const cs = useLanguage().language === 'cs'
  const operation = useManagedOperation()
  const [view, setView] = useState<ManualView>()
  const [player, setPlayer] = useState<AuthoredPlayer>(firstPlayer)
  const [edit, setEdit] = useState<PlayerEdit>()
  const [pair, setPair] = useState<readonly [string,string]>(['',''])
  const [seed, setSeed] = useState('777')
  const [review, setReview] = useState<ManualReview>()
  const [attempted, setAttempted] = useState(false)
  const [notice, setNotice] = useState<string>()
  const [detail, setDetail] = useState<{row:ManualMatchSummary; result:ManualResult}>()
  const [shown, setShown] = useState(25)
  const [historyEpoch, setHistoryEpoch] = useState(0)

  function refresh(explicit = false) {
    void operation.run(async signal => {
      const current = await inspectManagedManual(run, branch, signal)
      const verified = explicit && historyEnabled && primaryBranch
        ? await inspectManagedBranches(run, primaryBranch, signal) : undefined
      if (verified && !verified.branches.some(item => item.branch_id === branch
        && item.saved_head_revision_id === current.saved_head_revision_id)) {
        throw new Error('The active Branch changed during reload')
      }
      return {current,verified}
    }, ({current,verified}) => {
      if (verified) onBranchesChanged?.(verified)
      if (explicit) setHistoryEpoch(v => v + 1)
      setView(current); setReview(undefined); setAttempted(false); setNotice(undefined); setEdit(undefined); setDetail(undefined)
    }, () => { setView(undefined); setReview(undefined); setAttempted(false); setNotice(undefined); setEdit(undefined); setDetail(undefined) })
  }

  useEffect(() => refresh(), [run, branch])

  function resetReview() {
    setReview(undefined); setNotice(undefined); operation.clearError()
  }

  function change(key: keyof AuthoredPlayer, value: string) {
    setPlayer(input => ({...input, [key]: value}))
    resetReview()
  }

  const atDraftLimit = Boolean(view && view.draft_version >= 128)
  function reviewPlayer() {
    if (!view || review || edit || atDraftLimit || !validPlayer(player)) return
    const id = newCommandId()
    void operation.run(signal => previewManagedManual(view, 'add-roster-player', id, playerIntent(player, id), signal), setReview)
  }

  function editPlayer(original: ManualPlayer) {
    if (typeof original.attributes?.technique !== 'number' || attempted || review) return
    setEdit({original, name:original.name, technique:String(original.attributes.technique)})
    resetReview()
  }
  const editValid = Boolean(edit?.name.trim() && edit.name.trim().length <= 120 && whole(edit.technique,1,99)
    && (edit.name.trim() !== edit.original.name || Number(edit.technique) !== edit.original.attributes?.technique))
  function reviewEdit() {
    if (!view || !edit || !editValid || review || atDraftLimit) return
    // Preserve the rest of the authored DTO exactly, including its provenance
    // and hidden attributes. Historical match records are never rewritten.
    const revised = {...edit.original, name:edit.name.trim(),
      attributes:{...edit.original.attributes, technique:Number(edit.technique)}}
    void operation.run(signal => previewManagedManual(view, 'update-roster-player', newCommandId(), {player:revised}, signal), setReview)
  }

  const dirty = Boolean(view?.draft_version)
  const roster = view?.saved.players ?? []
  const participant = (id: string, side: number) => roster.find(row => row.player_id === id)
    ?? (roster.length === 2 ? roster[side] : undefined)
  const left = participant(pair[0],0), right = participant(pair[1],1)
  const canMatch = roster.length >= 2 && !dirty && left && right && left.player_id !== right.player_id
  const matchSeedValid = whole(seed, 0, Number.MAX_SAFE_INTEGER)
  function changeParticipant(side: 0 | 1, value: string) {
    setPair(before => side === 0 ? [value,before[1]] : [before[0],value])
    resetReview()
  }
  function reviewMatch() {
    if (!view || review || !canMatch || !matchSeedValid || edit) return
    void operation.run(signal => previewManagedManual(view, 'play-exhibition', newCommandId(), {
      player_a_id: left.player_id, player_b_id: right.player_id, seed: Number(seed),
    }, signal), setReview)
  }

  function accept() {
    if (!view || !review) return
    setAttempted(true)
    void operation.run(signal => executeManagedManual(view, review, signal), next => {
      setView(next)
      setReview(undefined)
      setAttempted(false)
      setDetail(undefined)
      if (review.command.action === 'add-roster-player') setPlayer(firstPlayer())
      if (review.command.action === 'update-roster-player') setEdit(undefined)
      setNotice(cs ? 'Změna je v pracovní verzi. Uložte ji do kariéry.' : 'Change is in the Working Draft. Save it to the career.')
    })
  }

  function save() {
    if (!view || !dirty || review || attempted) return
    void operation.run(signal => saveManagedManual(view, signal), saved => {
      setView(saved)
      setEdit(undefined)
      setNotice(cs ? 'Kariéra uložena.' : 'Career saved.')
    }, () => {
      // Save does not have a command key; its scope is an exact CAS. Do not
      // try it again against an unconfirmed response. Read the actual HEAD.
      setView(undefined); setEdit(undefined); setDetail(undefined)
      setNotice(cs ? 'Před dalším uložením načtěte skutečný stav.' : 'Reload the actual state before saving again.')
    })
  }

  function readMatch(row: ManualMatchSummary) {
    if (!view || review || attempted) return
    setDetail(undefined)
    if (view.draft.history_kind === 'single-match' && view.draft.match?.result.match_id === row.match_id) {
      setDetail({row, result:view.draft.match.result})
      return
    }
    void operation.run(signal => inspectManagedManualMatch(view, row, signal), result => setDetail({row, result}))
  }

  const latest = view?.draft.matches[view.draft.matches.length - 1]
  const shownResult = detail ?? (view?.draft.match && latest ? {row:latest, result:view.draft.match.result} : undefined)
  const savedMatch = (row: ManualMatchSummary) => Boolean(view?.saved.matches.some(match => match.match_id === row.match_id))
  const storedCount = view?.draft.matches.length ?? 0
  const visibleFrom = Math.max(0, storedCount - shown)
  const ambiguousName = (player: ManualPlayer) => view?.draft.players.some(other => other.name === player.name && other.player_id !== player.player_id)
  const playerName = (player: ManualPlayer) => ambiguousName(player) ? `${player.name} [${player.player_id}]` : player.name
  const isMatchReview = review?.command.action === 'play-exhibition'
  const isEditReview = review?.command.action === 'update-roster-player'
  const reviewedPlayer = review?.command.data.player as ManualPlayer | undefined

  return <>
    <p>Run <code>{run}</code> · Branch <code>{branch}</code></p>
    <button type="button" disabled={operation.busy} onClick={() => refresh(true)}>{cs ? 'Načíst stav kariéry' : 'Reload career state'}</button>
    {operation.busy && <p role="status">{cs ? 'Probíhá požadavek…' : 'Request in progress…'}</p>}
    {operation.error && <p role="alert">{operation.error}</p>}
    {notice && <p role="status">{notice}</p>}
    {view && <>
      <p>{cs ? 'Uložená revize' : 'Saved revision'} <code>{view.saved_head_revision_id}</code> · {dirty ? 'Working Draft' : 'Saved'}</p>
      {historyEnabled && <ManagedManualHistory key={JSON.stringify([view.saved_head_revision_id,view.draft_version,historyEpoch])}
        view={view} operation={operation} locked={attempted || Boolean(review)} directory={directory}
        onDirectory={onBranchesChanged} onRestored={next => {
          setView(next); setDetail(undefined); setEdit(undefined); setPair(['',''])
          setNotice(cs ? 'Ruční kariéra obnovena. Historie zůstala nedotčená.' : 'Manual career restored. Previous history was preserved.')
        }}/>}
      <SectionCard title={cs ? 'Soupiska' : 'Roster'}>
        <p>{cs ? 'Uložení hráči' : 'Saved players'}: {view.saved.players.length}. {cs ? 'Hráči v pracovní verzi' : 'Draft players'}: {view.draft.players.length}.</p>
        <ul>{view.draft.players.map(item => <li key={item.player_id}>{playerName(item)} ({item.country_code}){' '}
          {typeof item.attributes?.technique === 'number' && <button type="button"
            disabled={operation.busy || attempted || Boolean(review) || atDraftLimit} onClick={() => editPlayer(item)}>
            {cs ? 'Upravit' : 'Edit'} {playerName(item)}</button>}
        </li>)}</ul>
        {atDraftLimit && <p>{cs ? 'Uložte rozpracované změny, abyste mohli přidávat další.' : 'Save this batch of changes before adding more.'}</p>}
        {edit ? <form onSubmit={event => {event.preventDefault(); reviewEdit()}}>
          <fieldset disabled={operation.busy || attempted || Boolean(review)}>
            <legend>{cs ? 'Upravit soupeře' : 'Edit authored player'}: {edit.original.name}</legend>
            <label>{cs ? 'Jméno hráče' : 'Player name'}
              <input value={edit.name} maxLength={120} required onChange={event => {
                setEdit({...edit,name:event.target.value}); resetReview()
              }}/>
            </label>
            <label>{cs ? 'Technika' : 'Technique'}
              <input type="number" value={edit.technique} min={1} max={99} required onChange={event => {
                setEdit({...edit,technique:event.target.value}); resetReview()
              }}/>
            </label>
            <p>{cs ? 'Upravené údaje platí pro další zápasy. Uložené zápasy se nepřepíšou.'
              : 'These changes apply to future matches. Existing match records are not overwritten.'}</p>
            <button type="submit" disabled={!editValid || atDraftLimit}>{cs ? 'Zkontrolovat změnu hráče' : 'Review player change'}</button>{' '}
            <button type="button" onClick={() => {setEdit(undefined); resetReview()}}>{cs ? 'Zrušit úpravu' : 'Cancel edit'}</button>
          </fieldset>
        </form> : <form onSubmit={event => {event.preventDefault(); reviewPlayer()}}>
          <fieldset disabled={operation.busy || attempted || Boolean(review) || atDraftLimit}>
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
            <button type="submit" disabled={!validPlayer(player)}>{cs ? 'Zkontrolovat hráče' : 'Review player'}</button>
          </fieldset>
        </form>}
      </SectionCard>
      {roster.length >= 2 && <SectionCard title={cs ? 'Samostatný zápas' : 'Standalone match'}>
        {[0,1].map(side => <label key={side}>{side === 0 ? (cs ? 'Hráč A' : 'Player A') : (cs ? 'Hráč B' : 'Player B')}
          <select value={participant(pair[side],side)?.player_id ?? ''} disabled={operation.busy || attempted || Boolean(review) || Boolean(edit) || dirty}
            onChange={event => changeParticipant(side === 0 ? 0 : 1, event.target.value)}>
            {roster.length > 2 && <option value="">{cs ? 'Vyberte hráče' : 'Choose a player'}</option>}
            {roster.map(item => <option value={item.player_id} key={item.player_id}>{playerName(item)} ({item.country_code})</option>)}
          </select>
        </label>)}
        {left && right && left.player_id === right.player_id && <p>{cs ? 'Vyberte dva různé hráče.' : 'Choose two different players.'}</p>}
        {dirty && <p>{cs ? 'Před dalším zápasem uložte pracovní změny.' : 'Save the Working Draft before playing another match.'}</p>}
        <label>{cs ? 'Seed zápasu' : 'Match seed'}
          <input type="number" min={0} value={seed} disabled={operation.busy || attempted || Boolean(review) || Boolean(edit) || dirty}
            onChange={event => {setSeed(event.target.value); resetReview()}} />
        </label>
        <button type="button" disabled={!canMatch || !matchSeedValid || operation.busy || Boolean(review) || Boolean(edit)} onClick={reviewMatch}>
          {cs ? 'Zkontrolovat zápas' : 'Review match'}
        </button>
      </SectionCard>}
      {review && <SectionCard title={cs ? 'Kontrola příkazu' : 'Command review'}>
        {isMatchReview ? <p>{left && playerName(left)} : {right && playerName(right)} · Seed {String(review.command.data.seed)}</p> : <>
          <p>{reviewedPlayer?.name} · {reviewedPlayer?.country_code} · {cs ? 'Technika' : 'Technique'} {String(reviewedPlayer?.attributes?.technique)}</p>
          <details>
            <summary>{cs ? 'Přesné zadané hodnoty (testovací profil)' : 'Exact authored values (exhibition profile)'}</summary>
            <pre>{JSON.stringify(review.command.data.player, null, 2)}</pre>
          </details>
        </>}
        {attempted && operation.error && <p>{cs
          ? 'Příkaz nebyl potvrzen. Zopakujte stejný příkaz nebo načtěte stav.'
          : 'The command is unconfirmed. Retry exactly this command or reload the actual state.'}</p>}
        <button type="button" disabled={operation.busy} onClick={accept}>{isMatchReview
          ? (cs ? 'Potvrdit a odehrát zápas' : 'Confirm and play match') : isEditReview
            ? (cs ? 'Potvrdit změnu hráče' : 'Confirm player change') : (cs ? 'Potvrdit hráče' : 'Confirm player')}</button>{' '}
        {!attempted && <button type="button" disabled={operation.busy} onClick={() => setReview(undefined)}>
          {cs ? 'Zrušit kontrolu příkazu' : 'Cancel command review'}
        </button>}
      </SectionCard>}
      <button type="button" disabled={!dirty || operation.busy || Boolean(review)} onClick={save}>
        {cs ? 'Uložit kariéru' : 'Save career'}
      </button>
      {storedCount > 0 && <SectionCard title={cs ? 'Historie samostatných zápasů' : 'Exhibition match history'}>
        <p>{cs ? 'Uložené zápasy' : 'Saved matches'}: {view.saved.matches.length}.</p>
        {visibleFrom > 0 && <button type="button" onClick={() => setShown(count => count + 25)}>
          {cs ? 'Zobrazit starší zápasy' : 'Show earlier matches'}
        </button>}
        <table>
          <thead><tr><th scope="col">#</th><th scope="col">{cs ? 'Hráči' : 'Players'}</th>
            <th scope="col">{cs ? 'Skóre' : 'Score'}</th><th scope="col">{cs ? 'Vítěz' : 'Winner'}</th>
            <th scope="col">{cs ? 'Výměny' : 'Rallies'}</th><th scope="col">{cs ? 'Stav' : 'Status'}</th></tr></thead>
          <tbody>{view.draft.matches.slice(visibleFrom).map((match, index) => {
            const status = savedMatch(match) ? 'Saved' : 'Working Draft'
            return <tr key={match.match_id}>
              <td><button type="button" disabled={operation.busy || Boolean(review) || attempted} onClick={() => readMatch(match)}>
                {cs ? 'Prohlédnout zápas' : 'View match'} {visibleFrom + index + 1}</button></td>
              <td>{match.player_a_name} : {match.player_b_name}</td>
              <td>{match.sets_won[match.player_a_id]}:{match.sets_won[match.player_b_id]}</td>
              <td>{historicalNames(match).get(match.winner_player_id)}</td><td>{match.rally_count}</td><td>{status}</td>
            </tr>
          })}</tbody>
        </table>
      </SectionCard>}
      {shownResult && <MatchResult key={shownResult.row.match_id} result={shownResult.result} signed={savedMatch(shownResult.row)}
        names={historicalNames(shownResult.row)} cs={cs} />}
    </>}
  </>
}
