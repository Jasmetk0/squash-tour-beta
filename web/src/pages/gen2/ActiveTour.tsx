import { useEffect, useRef, useState } from 'react'
import { useLanguage } from '../../i18n/LanguageContext'
import { active, type Active, type Scope } from './api'
import { TourHistory } from './TourHistory'
import { TourActions } from './TourActions'

// The parent keys this session by Run and Branch. Every accepted state owns a
// new set of controls and readers, including a manual reload of the same Saved.
export function ActiveTour(scope: Scope) {
  const cs = useLanguage().language === 'cs'
  const [view, setView] = useState<Active>()
  const [busy, setBusy] = useState(false)
  const [reading, setReading] = useState(false)
  const [error, setError] = useState<string>()
  const writing = useRef(false)
  const task = useRef<AbortController>()
  const generation = useRef(0)
  const channel = useRef<BroadcastChannel>()

  function fail(reason: unknown) {
    task.current?.abort()
    writing.current = false
    generation.current++
    setBusy(false)
    setReading(false)
    setError(String(reason))
    setView(undefined)
  }
  async function submit(work: (signal: AbortSignal) => Promise<Active | void>, refresh = false) {
    task.current?.abort()
    const handle = new AbortController()
    task.current = handle
    setBusy(true)
    setError(undefined)
    try {
      const result = await work(handle.signal)
      if (!handle.signal.aborted && result) {
        generation.current++
        setView(result)
        setReading(false)
        if (!refresh) channel.current?.postMessage('changed')
      }
    } catch (reason) {
      if (!handle.signal.aborted) fail(reason)
    } finally {
      if (!handle.signal.aborted) {
        writing.current = false
        setBusy(false)
      }
    }
  }
  function reload() {
    generation.current++
    setView(undefined)
    setReading(false)
    void submit(signal => active(scope, signal), true)
  }
  useEffect(() => {
    if (typeof BroadcastChannel !== 'undefined') {
      channel.current = new BroadcastChannel(JSON.stringify(['gen2-tour', scope.runId, scope.branchId]))
      channel.current.onmessage = () => fail('Gen II · ' + (cs ? 'Změna v jiném okně' : 'Changed in another window'))
    }
    const restore = (event: PageTransitionEvent) => { if (event.persisted) reload() }
    window.addEventListener('pageshow', restore)
    reload()
    return () => {
      generation.current++
      task.current?.abort()
      channel.current?.close()
      window.removeEventListener('pageshow', restore)
    }
  }, [scope.runId, scope.branchId])

  useEffect(() => {
    window.dispatchEvent(new Event('gen2-draft-state'))
    return () => { window.dispatchEvent(new Event('gen2-draft-state')) }
  }, [view])
  const epoch = generation.current
  const serial = view?.data.history_mode === 'serial' && view.data.cooperative_history !== true
  return <section aria-label="Gen II Admin">
    <h1>Gen II · {cs ? 'Interní režim Tour' : 'Internal Tour'}</h1>
    {scope.rankingOnly && <p>{cs
      ? 'Best N · Otevřete náhled přechodu pro kontrolu příští publikace. Ostatní turnajové operace dokončete v běžném Adminu.'
      : 'Best N · Preview a transition to review the next publication. Complete other tournament actions in the regular Admin.'}</p>}
    <p>Run <code>{scope.runId}</code> · Branch <code>{scope.branchId}</code></p>
    <button data-testid="refresh" disabled={busy || (serial && reading)} onClick={reload}>
      {cs ? 'Načíst aktuální stav' : 'Refresh active state'}
    </button>
    {busy && <p role="status">{cs ? 'Probíhá požadavek…' : 'Request in progress…'}</p>}
    {error && <p role="alert" data-testid="gen2-error">{error} · {cs ?
      'Než budete pokračovat, načtěte znovu Saved a Working Draft. Po obnovení databáze restartujte server.' :
      'Reload Saved and Working Draft before continuing. Restart the server after a database restore.'}</p>}
    {view && <div key={epoch} data-testid="active" data-snapshot={view.snapshot}
      data-head={view.saved_head_revision_id} data-saved={view.data.saved} data-mode={view.data.history_mode}
      data-season={view.data.week.season_index + 1} data-week={view.data.week.week} data-draft={view.draft_version}
      data-closed={view.data.closed_edition_count} data-gen2-draft={!view.data.saved}>
      <h2>S{view.data.week.season_index + 1} · W{view.data.week.week} · {view.data.saved ? 'Saved' : 'Working Draft'}</h2>
      <p>Saved HEAD · <code>{view.saved_head_revision_id}</code> · Draft {view.draft_version}</p>
      {serial && <p role="status">{cs ? 'Sériový režim. S další operací počkejte na dokončení historie.' :
        'Serial mode. Wait for the history check before submitting another operation.'}</p>}
      <ul>{view.data.live_editions.map(item => <li key={item.edition_id}>
        {item.name} · W{item.week.week} · {item.confirmed ? (cs ? 'Potvrzeno' : 'Confirmed') :
          item.has_result ? (cs ? 'Čeká na potvrzení' : 'Awaiting confirmation') : (cs ? 'Otevřeno' : 'Open')}
      </li>)}</ul>
      <TourActions scope={scope} current={view} locked={busy || (serial && reading)}
        submit={(work, write = false) => {
          if (generation.current !== epoch || writing.current) return
          writing.current = write
          void submit(work)
        }}/>
      {!scope.rankingOnly && <TourHistory scope={scope} current={view} locked={busy} onBusy={setReading}
        onError={reason => {
          // A read bound to the old token can finish just after Execute,
          // before the new active GET arrives. Only the write receipt and
          // refreshed identities may advance this screen in that interval.
          if (generation.current !== epoch) return
          if (writing.current && String(reason).includes('Stale Admin snapshot')) return
          fail(reason)
        }}/>}
    </div>}
  </section>
}
