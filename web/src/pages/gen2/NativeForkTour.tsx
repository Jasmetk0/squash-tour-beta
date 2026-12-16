import { useEffect, useRef, useState } from 'react'
import { newCommandId } from '../../admin/branchSimulation'
import type { TourAction, TourCommand, TourPreview } from '../../api/calendarTour'
import type { SavedPlayerCareer } from '../../api/savedPlayerCareer'
import { executeFork, inspectFork, nativeScope, readForkCareer, reviewFork, saveFork, type NativePosition, type NativeScope } from './nativeForkApi'

// The scoped pilot is separate from the ordinary route/Branch directory.
// Only an explicit local operator connects; the capability is never persisted.
export function NativeForkTour() {
  const scope = nativeScope()
  return scope ? <Session key={JSON.stringify(scope)} scope={scope}/> :
    <main className="panel"><h1>Gen II · Native fork</h1><p role="alert">Neplatná lokální adresa nebo Run/Branch.</p></main>
}

function Session({scope}: {scope: NativeScope}) {
  const capability = useRef('')
  const password = useRef<HTMLInputElement>(null)
  const pending = useRef<AbortController>()
  const lock = useRef(false)
  const [current, setCurrent] = useState<NativePosition>()
  const [review, setReview] = useState<TourPreview>()
  const [career, setCareer] = useState<SavedPlayerCareer>()
  const [reason, setReason] = useState('')
  const [seed, setSeed] = useState('231')
  const [match, setMatch] = useState('')
  const [player, setPlayer] = useState('')
  const [consent, setConsent] = useState(false)
  const [saveConsent, setSaveConsent] = useState(false)
  const [busy, setBusy] = useState(false)
  const [failure, setFailure] = useState('')
  const [connected, setConnected] = useState(false)

  function clearReview() {
    setReview(undefined); setConsent(false); setSaveConsent(false)
  }
  function position(next: NativePosition) {
    setCurrent(next); clearReview(); setCareer(undefined); setMatch(''); setPlayer('')
  }
  async function submit(work: (secret: string, signal: AbortSignal) => Promise<void>) {
    if (lock.current) return
    lock.current = true
    const handle = new AbortController()
    pending.current = handle
    setBusy(true); setFailure('')
    try {
      await work(capability.current, handle.signal)
    } catch (reason) {
      if (!handle.signal.aborted) {
        setCurrent(undefined); clearReview(); setCareer(undefined)
        setFailure(String(reason) + ' · Načti znovu ověřený stav. Neopakuj neověřenou operaci.')
      }
    } finally {
      if (!handle.signal.aborted) { lock.current = false; setBusy(false) }
    }
  }
  function reload() {
    setCurrent(undefined); clearReview(); setCareer(undefined)
    void submit(async (secret, signal) => {
      const next = await inspectFork(scope, secret, signal)
      if (!signal.aborted) position(next)
    })
  }
  function disconnect() {
    pending.current?.abort(); capability.current = ''; lock.current = false
    setConnected(false); setBusy(false); setFailure(''); setCurrent(undefined); clearReview(); setCareer(undefined)
  }
  useEffect(() => {
    // BFCache must not restore a prior capability or reviewed position.
    const forget = () => disconnect()
    window.addEventListener('pagehide', forget)
    return () => { window.removeEventListener('pagehide', forget); pending.current?.abort(); capability.current = '' }
  }, [])

  const view = current?.inspection
  const ready = !!reason.trim() && /^-?\d+$/.test(seed) && Number.isSafeInteger(Number(seed))
  function prepare(action: TourAction, editionId: string | null = null) {
    if (!current || !ready || !current.supported_actions.includes(action)) return
    clearReview()
    const command: TourCommand = {
      action, command_id: newCommandId(), expected_saved_head: current.inspection.saved_head_revision_id,
      expected_checkpoint_fingerprint: current.inspection.checkpoint_fingerprint,
      expected_tour_fingerprint: current.inspection.tour_fingerprint, edition_id: editionId,
      seed: Number(seed), operator_label: 'Admin', audit_reason: reason.trim(),
      data: action === 'next-match' && match ? {match_id: match} : {}
    }
    void submit(async (secret, signal) => {
      const result = await reviewFork(scope, secret, current, command, signal)
      if (!signal.aborted) setReview(result)
    })
  }
  function button(action: TourAction, label: string, editionId: string | null = null) {
    if (!current?.supported_actions.includes(action)) return null
    return <button key={action + editionId} data-action={action} disabled={!ready} onClick={() => prepare(action, editionId)}>
      Preview · {label}
    </button>
  }

  return <main className="panel">
    <h1>Gen II · Native fork Admin</h1>
    <p>Run <code>{scope.runId}</code> · Branch <code>{scope.branchId}</code></p>
    <p>Interní lokální režim. Ověřuje celý uložený řetězec; nejde o rychlé aktivní okno ani kompletní Admin.</p>
    {!connected ? <form onSubmit={event => {
      event.preventDefault()
      const key = password.current?.value ?? ''
      if (!/^[a-f0-9]{64}$/.test(key)) { setFailure('Zadej 64 hexadecimálních znaků.'); return }
      capability.current = key
      if (password.current) password.current.value = ''
      setConnected(true); reload()
    }}>
      <label>Lokální Admin capability <input ref={password} type="password" autoComplete="off" spellCheck={false} data-testid="native-capability"/></label>
      <button type="submit" data-testid="native-connect">Připojit</button>
    </form> : <div className="actions">
      <button data-testid="native-refresh" disabled={busy} onClick={reload}>Načíst ověřený stav</button>
      <button data-testid="native-disconnect" onClick={disconnect}>Odpojit</button>
    </div>}
    {busy && <p role="status">Ověřuji stav nebo provádím potvrzenou operaci…</p>}
    {failure && <p role="alert">{failure}</p>}
    {current && view && <section data-testid="native-current" data-saved={view.saved} data-head={view.saved_head_revision_id} data-snapshot={current.snapshot}>
      <h2>S{view.state.week.season_index + 1} · W{view.state.week.week} · {view.saved ? 'Saved' : 'Working Draft'}</h2>
      <p>Saved HEAD · <code>{view.saved_head_revision_id}</code> · Draft {view.draft_version}</p>
      <fieldset disabled={busy}>
        <legend>Herní operace</legend>
        <label>Důvod operace <input data-testid="native-reason" maxLength={1000} value={reason} onChange={e => {clearReview(); setReason(e.target.value)}}/></label>
        <label>Seed <input value={seed} onChange={e => {clearReview(); setSeed(e.target.value)}}/></label>
        {view.next_slot && <>
          <h3>Slot {view.next_slot.number} · {view.next_slot.completed} / {view.next_slot.completed + view.next_slot.remaining}</h3>
          {view.next_slot.blockers?.map(item => <p key={item}>{item}</p>)}
          <label>Zápas <select value={match} onChange={e => {clearReview(); setMatch(e.target.value)}}>
            <option value="">První nezpracovaný zápas</option>
            {view.next_slot.matches.filter(m => !m.completed).map(m => <option key={m.match_id} value={m.match_id}>
              {m.edition_id} · {m.player_a_id} / {m.player_b_id}
            </option>)}
          </select></label>
          {!view.next_slot.blockers?.length && <div className="actions">
            {button('next-match', 'Další zápas')}
            {!view.next_slot.conflicts?.length && button('next-slot', 'Další slot')}
          </div>}
        </>}
        {view.saved && view.state.editions.filter(e => e.tournament_fingerprint && !e.result_confirmed
          && e.edition.week.season_index === view.state.week.season_index && e.edition.week.week === view.state.week.week)
          .map(e => button('confirm-result', 'Potvrdit výsledek · ' + e.edition.name, e.edition.edition_id))}
        {view.saved && !view.transition_blockers.length && button('transition', 'Další týden')}
        {view.saved && !view.season_transition_blockers.length && button('season-transition', 'Další sezona')}
        {!!view.transition_blockers.length && <p>Přechod týdne: {view.transition_blockers.join(', ')}</p>}
        {!!view.season_transition_blockers.length && <p>Přechod sezony: {view.season_transition_blockers.join(', ')}</p>}
        {review && <article data-testid="native-preview">
          <h3>Preview · {review.command.action}</h3>
          <p>{review.command.audit_reason} · Seed {review.command.seed}</p>
          <details open><summary>Vstupy a dopady operace</summary><pre style={{maxHeight:'22rem', overflow:'auto'}}>{JSON.stringify(review, null, 2)}</pre></details>
          <label><input type="checkbox" data-testid="native-consent" checked={consent} onChange={e => setConsent(e.target.checked)}/> Potvrzuji zobrazenou operaci v tomto Runu a větvi.</label>
          <button data-testid="native-execute" disabled={!consent} onClick={() => void submit(async (secret, signal) => {
            const next = await executeFork(scope, secret, current, review, signal)
            if (!signal.aborted) position(next)
          })}>Execute</button>
        </article>}
        {!view.saved && <>
          <label><input type="checkbox" data-testid="native-save-consent" checked={saveConsent} onChange={e => setSaveConsent(e.target.checked)}/> Uložit celý Working Draft jako novou Saved revizi.</label>
          <button data-testid="native-save" disabled={!saveConsent} onClick={() => void submit(async (secret, signal) => {
            const next = await saveFork(scope, secret, current, signal)
            if (!signal.aborted) position(next)
          })}>Save</button>
        </>}
      </fieldset>
      <fieldset disabled={busy}>
        <legend>Kariéra hráče · pouze Saved</legend>
        <select aria-label="Hráč" data-testid="native-player" value={player} onChange={e => {setCareer(undefined); setPlayer(e.target.value)}}>
          <option value="">Vyber hráče</option>
          {view.players.map(p => <option key={p.player_id} value={p.player_id}>{p.name}</option>)}
        </select>
        <button data-testid="native-career-read" disabled={!player} onClick={() => void submit(async (secret, signal) => {
          const result = await readForkCareer(scope, secret, current, player, signal)
          if (!signal.aborted) setCareer(result)
        })}>Načíst Saved kariéru</button>
        {career && <article data-testid="native-career"><h3>{career.player.name}</h3>
          <p>{career.player.country_code} · Tituly {career.overview.titles} · Finále {career.overview.finals} · Turnaje {career.overview.editions_played}</p>
          <details><summary>Historie</summary><pre>{JSON.stringify(career.timeline, null, 2)}</pre></details>
        </article>}
      </fieldset>
      <p>Restore, výběr jiné větve, změna Viewer Branch a další produktové obrazovky nejsou v tomto režimu dostupné.</p>
    </section>}
  </main>
}
