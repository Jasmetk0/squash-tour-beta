import { useEffect, useRef, useState } from 'react'
import { validateTourView, type TourView, type TourContribution } from '../../api/calendarTour'
import { useLanguage } from '../../i18n/LanguageContext'
import { read, ReadUnavailable, type Scope, type Active, type Edition } from './api'

type Page<T> = { from: number; items: T[]; next: number | null; closed_editions: number }
type Detail = { index: number; edition_id: string; evidence: TourView['edition_evidence'][string] }
type Points = { id: string; page: Page<TourContribution> }
type Props = {
  scope: Scope
  current: Active
  locked: boolean
  onBusy: (busy: boolean) => void
  onError: (reason: unknown) => void
}

function checkPage<T>(page: Page<T>, start: number, size: number, total: number) {
  const end = start + size
  if (page.from !== start || page.next !== (end < total ? end : null) ||
    !Array.isArray(page.items) || page.closed_editions !== total) throw Error('Wrong history range')
  return page
}

export function TourHistory({ scope, current, locked, onBusy, onError }: Props) {
  const cs = useLanguage().language === 'cs'
  const { leaders, players, closed_edition_count: total } = current.data
  const names = new Map(players.map(p => [p.player_id, p.name]))
  const name = (id: string) => names.get(id) ?? id
  const [playerId, pick] = useState(leaders[0]?.player_id ?? players[0]?.player_id ?? '')
  const [catalog, setCatalog] = useState<Page<Edition>>()
  const [detail, setDetail] = useState<Detail>()
  const [points, setPoints] = useState<Points>()
  const [verified, setVerified] = useState<TourView>()
  const [pending, setPending] = useState('')
  const [notice, setNotice] = useState('')
  const job = useRef<AbortController>()
  useEffect(() => () => { job.current?.abort() }, [])

  async function load<T>(kind: string, fetchData: (signal: AbortSignal) => Promise<T>, show: (value: T) => void) {
    if (job.current || locked) return
    const handle = new AbortController()
    job.current = handle
    onBusy(true)
    setPending(kind)
    setNotice('')
    try {
      const result = await fetchData(handle.signal)
      if (!handle.signal.aborted) show(result)
    } catch (error) {
      if (handle.signal.aborted) return
      // A history GET has its own deadline. Its timeout must never abort
      // an in-flight command or claim that the requested data were verified.
      if (error instanceof ReadUnavailable) {
        setVerified(undefined)
        setCatalog(undefined)
        setDetail(undefined)
        setPoints(undefined)
        setNotice(cs ? 'Historie není dostupná. Ověření zopakujte.' :
          'History is unavailable. Retry verification.')
      } else if (error instanceof DOMException && error.name === 'TimeoutError') {
        setNotice(cs ? 'Čtení historie překročilo 120 s. Kontrolu můžete opakovat.' :
          'History read exceeded 120 s. You can retry verification.')
      } else if (String(error).includes('Use full inspection') || String(error).includes('use full inspection')) {
        setNotice(cs ? 'Nejdřív ověřte celou historii edic.' : 'Verify the entire edition history first.')
      } else onError(error)
    } finally {
      if (!handle.signal.aborted) {
        job.current = undefined
        setPending('')
        onBusy(false)
      }
    }
  }

  function cancel() {
    job.current?.abort()
    job.current = undefined
    setPending('')
    onBusy(false)
    setNotice(cs ? 'Čekání zrušeno. Server může ještě dokončovat kontrolu.' :
      'Stopped waiting. The server may still finish verification.')
  }
  function verify() {
    setVerified(undefined)
    void load('verified', async signal => {
      const view = await read<TourView>(scope, current, 'verified', 'all_edition_evidence', signal)
      validateTourView(view, scope.runId, scope.branchId)
      if (view.saved_head_revision_id !== current.saved_head_revision_id ||
        view.draft_version !== current.draft_version || view.saved !== current.data.saved ||
        !view.edition_evidence || Object.keys(view.edition_evidence).length < total)
        throw Error('Inconsistent complete history')
      return view
    }, setVerified)
  }
  function browse(start: number) {
    setDetail(undefined)
    void load('catalog', async signal => {
      const page = await read<Page<Edition>>(scope, current, 'history', 'closed_authorities_only',
        signal, { start: String(start), size: '20' })
      return checkPage(page, start, 20, total)
    }, setCatalog)
  }
  function inspect(index: number, id: string) {
    setDetail(undefined)
    void load('detail', async signal => {
      const item = await read<Detail>(scope, current, 'history/' + index, 'one_closed_edition', signal)
      if (item.index !== index || item.edition_id !== id || !Array.isArray(item.evidence.matches) ||
        !Array.isArray(item.evidence.results)) throw Error('Wrong edition evidence')
      return item
    }, setDetail)
  }
  function contributions(id: string, start: number) {
    setPoints(undefined)
    void load('points', async signal => {
      const page = await read<Page<TourContribution>>(scope, current,
        'players/' + encodeURIComponent(id) + '/contributions', 'closed_edition_page',
        signal, { start: String(start), size: '1' })
      if (page.items.some(item => item.player_id !== id)) throw Error('Wrong player evidence')
      return { id, page: checkPage(page, start, 1, total) }
    }, setPoints)
  }
  const disabled = !!pending || locked
  const player = players.find(p => p.player_id === playerId)
  const rows = verified?.state?.rankings.slice(-1)[0]?.rows ?? leaders
  return <section data-run-navigation-readonly="">
    <h2>{cs ? 'Historie edic' : 'Edition history'} · {total}</h2>
    <p role="status" data-testid="history-state" data-verified={!!verified} data-reading={pending}>
      {verified ? (cs ? 'Ověřeny všechny edice. Bez replaye.' : 'All edition evidence verified. No replay.') :
        (cs ? 'Ověřeno aktivní okno. Historie je dílčí.' : 'Active window verified. History is partial.')}
      {pending && (cs ? ' Probíhá čtení…' : ' Reading…')} {notice}
    </p>
    <div className="actions">
      <button data-testid="verify" disabled={disabled} onClick={verify}>
        {cs ? 'Ověřit všechny edice' : 'Verify all editions'}
      </button>
      {pending && <button data-testid="cancel" onClick={cancel}>{cs ? 'Přestat čekat' : 'Cancel wait'}</button>}
      <button data-testid="catalog" disabled={disabled || !total} onClick={() => browse(0)}>
        {cs ? 'Procházet uzavřené edice' : 'Browse closed editions'}
      </button>
    </div>
    {catalog && <>
      <p>{cs ? 'Přehled potvrzených edic. Ověření zápasů otevřete kliknutím.' :
        'Confirmed editions. Select an edition to verify matches.'}</p>
      <ol start={catalog.from + 1}>{catalog.items.map((item, offset) =>
        <li key={item.edition_id}><button data-testid={'edition-' + (catalog.from + offset)}
          disabled={disabled} onClick={() => inspect(catalog.from + offset, item.edition_id)}>
          S{item.week.season_index + 1} W{item.week.week} · {item.name}
        </button></li>)}</ol>
      <button disabled={disabled || !catalog.from} onClick={() => browse(catalog.from - 20)}>←</button>
      <button disabled={disabled || catalog.next === null} onClick={() => browse(catalog.next!)}>→</button>
    </>}
    {detail && <article data-testid="edition" data-matches={detail.evidence.matches.length}>
      <h3>{cs ? 'Ověřená edice' : 'Verified edition'} · {detail.edition_id}</h3>
      <table><thead><tr><th>Slot</th><th>{cs ? 'Zápas' : 'Match'}</th><th>{cs ? 'Vítěz' : 'Winner'}</th>
        <th>{cs ? 'Výměny' : 'Rallies'}</th></tr></thead><tbody>
        {detail.evidence.matches.map(m => <tr key={m.match_id}>
          <td>{m.slot}</td><td>{name(m.player_a_id)} / {name(m.player_b_id)}</td>
          <td>{name(m.winner_player_id)}</td><td>{m.rally_count}</td></tr>)}
      </tbody></table>
      <ul>{detail.evidence.results.map(r => <li key={r.player_id}>
        {name(r.player_id)} · {r.stage} · {r.main_points + r.qualification_points}
      </li>)}</ul>
    </article>}
    <h2>{cs ? 'Žebříček' : 'Rankings'} · {verified ? (cs ? 'Úplný' : 'Complete') : 'Top 20'}</h2>
    <div style={{maxHeight: '22rem', overflow: 'auto'}}><table data-testid="ranking">
      <thead><tr><th>#</th><th>{cs ? 'Hráč' : 'Player'}</th><th>{cs ? 'Body' : 'Points'}</th></tr></thead>
      <tbody>{rows.map(row => <tr key={row.player_id}>
        <td>{row.rank}</td><td><button disabled={disabled} onClick={() => {pick(row.player_id); setPoints(undefined)}}>
          {name(row.player_id)}</button></td><td>{row.points}</td></tr>)}</tbody>
    </table></div>
    <h2>{cs ? 'Hráči' : 'Players'} · {players.length}</h2>
    <select aria-label="Tour player" data-testid="players" disabled={disabled} value={playerId}
      onChange={event => { pick(event.target.value); setPoints(undefined) }}>
      {players.map(p => <option key={p.player_id} value={p.player_id}>{p.name} · {p.player_id}</option>)}
    </select>
    {player && <p>{player.name} · {player.age} · {player.status}</p>}
    <button data-testid="contributions" disabled={disabled || !player || !total} onClick={() => contributions(playerId, 0)}>
      {cs ? 'Body z uzavřených edic' : 'Points from closed editions'}
    </button>
    {points && <article data-testid="points">
      <h3>{name(points.id)} · {points.page.from + 1} / {total}</h3>
      {points.page.items.map(r => <p key={r.source_fingerprint}>{r.edition_id} · {r.main_points + r.qualification_points} · {r.status}</p>)}
      {!points.page.items.length && <p>{cs ? 'V této edici bez příspěvku.' : 'No contribution in this edition.'}</p>}
      <button disabled={disabled || !points.page.from} onClick={() => contributions(playerId, points.page.from - 1)}>←</button>
      <button disabled={disabled || points.page.next === null} onClick={() => contributions(playerId, points.page.next!)}>→</button>
    </article>}
  </section>
}
