import {useEffect, useState} from 'react'
import {Link, useParams, useSearchParams} from 'react-router-dom'

import {record} from '../../api/gen2Managed'
import {LanguageProvider, useLanguage} from '../../i18n/LanguageContext'

type Selection = {revision?:string; edition?:string; offset:number; view?:'ranking'|'ranking-history'; before?:string}
type Position = {season_index:number; week:number; slot:number; draw_outcome: 'drawn'|'insufficient_applications'|null}
type Edition = Position & {edition_id:string; name:string}
type Application = {player_id:string; display_name:string|null; origin:'main'|'qualification'; status:'provisional'|'confirmed'}
type RankingRow = {player_id:string; display_name:string|null; rank:number; points:number}
type RankingWeek = Pick<Position,'season_index'|'week'>
type PublicationLink = RankingWeek & {revision:string}
type View = {revision:string; next:number|null} & (
  {kind:'editions'; rows:Edition[]} |
  {kind:'ranking'; week:RankingWeek|null; rows:RankingRow[]} |
  {kind:'ranking-history'; before:string|null; limited:boolean; rows:PublicationLink[]} |
  {kind:'applications'; publication:Position|null; rows:Application[]}
)

const id = /^[A-Za-z0-9_-]{1,128}$/
const editionKey = /^[A-Za-z0-9_.-]{3,80}$/
const integer = (value:unknown):value is number => typeof value === 'number' && Number.isSafeInteger(value)
const viewerRoot = '/viewer/gen2/runs'
export const managedViewerEntryPage = (run:string) => `${viewerRoot}/${encodeURIComponent(run)}`

function selection(params:URLSearchParams):Selection {
  const keys = new Set(['revision_id', 'edition_id', 'offset', 'view', 'before_revision_id'])
  if ([...params.keys()].some(key => !keys.has(key) || params.getAll(key).length !== 1)) throw new Error()
  const revision = params.get('revision_id') ?? undefined
  const edition = params.get('edition_id') ?? undefined
  const offset = params.get('offset') ?? '0'
  const view = params.get('view') ?? undefined
  const before = params.get('before_revision_id') ?? undefined
  if (view !== undefined && ((view !== 'ranking' && view !== 'ranking-history') || edition !== undefined)) throw new Error()
  if ((view === 'ranking-history' && params.has('offset'))
      || (before !== undefined && (view !== 'ranking-history' || revision === undefined || !id.test(before)))) throw new Error()
  if ((revision !== undefined && !id.test(revision)) || (edition !== undefined && !editionKey.test(edition))
      || !/^[0-9]{1,9}$/.test(offset)) throw new Error()
  return {revision,edition,offset:Number(offset),view,before}
}

function query({revision,edition,offset,view,before}:Selection, page=true):string {
  const params = new URLSearchParams()
  if (page && view !== undefined) params.set('view', view)
  if (before !== undefined) params.set('before_revision_id', before)
  if (revision !== undefined) params.set('revision_id', revision)
  if (edition !== undefined) params.set('edition_id', edition)
  if (offset > 0) params.set('offset', String(offset))
  return params.size ? `?${params}` : ''
}

function position(value:unknown):Position {
  if (!record(value) || !integer(value.season_index) || value.season_index < 0
      || !integer(value.week) || value.week < 1 || !integer(value.slot) || value.slot < 1
      || (value.draw_outcome !== null && value.draw_outcome !== 'drawn'
          && value.draw_outcome !== 'insufficient_applications')) throw new Error()
  return {season_index:value.season_index, week:value.week, slot:value.slot, draw_outcome:value.draw_outcome}
}

async function load(run:string, chosen:Selection, signal:AbortSignal):Promise<View> {
  const type = chosen.view ?? 'entries'
  const reply = await fetch(managedViewerEntryPage(run) + '/' + type + query(chosen,false), {
    signal, headers:{Accept:'application/json'}, cache:'no-store', credentials:'same-origin', redirect:'error',
  })
  if (!reply.ok || !reply.headers.get('Content-Type')?.toLowerCase().includes('application/json')) throw new Error()
  const value:unknown = await reply.json()
  if (!record(value) || value.schema_version !== `gen2_managed_viewer_${type.replace('-', '_')}.v1` || value.run_id !== run
      || typeof value.viewer_branch_id !== 'string' || !id.test(value.viewer_branch_id)
      || typeof value.revision_id !== 'string' || !id.test(value.revision_id)
      || (chosen.revision !== undefined && value.revision_id !== chosen.revision)
      || !Array.isArray(value.rows)) throw new Error()
  if (type === 'ranking-history') {
    const next = value.next_before_revision_id
    if (value.rows.length > 10 || typeof value.history_limited !== 'boolean'
        || (next !== null && (typeof next !== 'string' || !id.test(next)))) throw new Error()
    const rows = value.rows.map((row:unknown):PublicationLink => {
      if (!record(row) || typeof row.revision_id !== 'string' || !id.test(row.revision_id)
          || !integer(row.season_index) || row.season_index < 0 || !integer(row.week) || row.week < 1) throw new Error()
      return {revision:row.revision_id,season_index:row.season_index,week:row.week}
    })
    for (let i=1;i<rows.length;i++) {
      const current = rows[i], previous = rows[i-1]
      if (current.season_index > previous.season_index
          || (current.season_index === previous.season_index && current.week >= previous.week)) throw new Error()
    }
    if (new Set(rows.map(row => row.revision)).size !== rows.length || rows.some(row => row.revision === chosen.before)
        || (next !== null && rows[rows.length-1]?.revision !== next)) throw new Error()
    return {revision:value.revision_id,next:null,kind:'ranking-history',before:next,limited:value.history_limited,rows}
  }
  if ((type === 'entries' && value.edition_id !== (chosen.edition ?? null)) || value.offset !== chosen.offset
      || value.rows.length > 30 || !integer(value.total_rows)) throw new Error()
  const end = chosen.offset + value.rows.length
  const next = end < value.total_rows ? end : null
  if (value.total_rows < end || (next !== null && !value.rows.length) || value.next_offset !== next) throw new Error()
  const common = {revision:value.revision_id, next}
  if (type === 'ranking') {
    const week = value.ranking_week
    let published:RankingWeek|null = null
    if (week === null) {
      if (value.total_rows !== 0) throw new Error()
    } else {
      if (!record(week) || !integer(week.season_index) || week.season_index < 0
          || !integer(week.week) || week.week < 1) throw new Error()
      published = {season_index:week.season_index,week:week.week}
    }
    const rows = value.rows.map((row:unknown, index:number):RankingRow => {
      if (!record(row) || typeof row.player_id !== 'string' || row.rank !== chosen.offset + index + 1
          || (row.display_name !== null && typeof row.display_name !== 'string')
          || !integer(row.points) || row.points < 0) throw new Error()
      return {player_id:row.player_id,display_name:row.display_name,rank:chosen.offset + index + 1,points:row.points}
    })
    if (new Set(rows.map(row => row.player_id)).size !== rows.length) throw new Error()
    return {...common,kind:'ranking',week:published,rows}
  }
  if (chosen.edition === undefined) {
    if (value.publication !== null) throw new Error()
    const rows = value.rows.map((row:unknown):Edition => {
      if (!record(row) || typeof row.edition_id !== 'string' || !editionKey.test(row.edition_id)
          || typeof row.name !== 'string') throw new Error()
      return {...position(row), edition_id:row.edition_id, name:row.name}
    })
    if (new Set(rows.map(row => row.edition_id)).size !== rows.length) throw new Error()
    return {...common,kind:'editions',rows}
  }
  const publication = value.publication === null ? null : position(value.publication)
  if (!publication && value.rows.length) throw new Error()
  const rows = value.rows.map((row:unknown):Application => {
    if (!record(row) || typeof row.player_id !== 'string'
        || (row.display_name !== null && typeof row.display_name !== 'string')
        || (row.origin !== 'main' && row.origin !== 'qualification')
        || (row.status !== 'provisional' && row.status !== 'confirmed')) throw new Error()
    return {player_id:row.player_id,display_name:row.display_name,origin:row.origin,status:row.status}
  })
  if (new Set(rows.map(row => row.player_id)).size !== rows.length) throw new Error()
  return {...common,kind:'applications',publication,rows}
}

function Entries({run,chosen}: {run:string; chosen:Selection}):JSX.Element {
  const cs = useLanguage().language === 'cs'
  const [view,setView] = useState<View>()
  const [unavailable,setUnavailable] = useState(false)
  const {revision,edition,offset,view:mode,before} = chosen
  useEffect(() => {
    const controller = new AbortController()
    void load(run,{revision,edition,offset,view:mode,before},controller.signal).then(result => {
      if (!controller.signal.aborted) setView(result)
    }, () => {
      if (!controller.signal.aborted) setUnavailable(true)
    })
    return () => controller.abort()
  },[run,revision,edition,offset,mode,before])
  const base = managedViewerEntryPage(run)
  const whenever = (p:Position) => `S${p.season_index+1} W${p.week} · slot ${p.slot}`
  const draw = (p:Position) => p.draw_outcome === 'drawn' ? (cs ? 'Los zveřejněn' : 'Draw published')
    : p.draw_outcome === 'insufficient_applications' ? (cs ? 'Nedostatek přihlášek' : 'Insufficient entries') : null
  if (unavailable) return <p role="alert">{mode
    ? (cs ? 'Uložený žebříček není dostupný.' : 'The Saved ranking is unavailable.')
    : (cs ? 'Uložený přehled přihlášek není dostupný.' : 'The Saved Entry view is unavailable.')}</p>
  if (!view) return <p role="status">{cs ? 'Načítám zveřejněná data…' : 'Loading published data…'}</p>
  const pinned = {revision:view.revision, offset:0}
  return <section>
    <nav aria-label={cs ? 'Veřejné přehledy' : 'Public views'}>
      {mode && <Link to={base+query(pinned)}>{cs ? 'Zveřejněné přihlášky' : 'Published entries'}</Link>}
      {mode !== 'ranking' && <Link to={base+query({...pinned,view:'ranking'})}>{cs ? 'Oficiální žebříček' : 'Official ranking'}</Link>}
      {mode === 'ranking' && <> · <Link to={base+query({...pinned,view:'ranking-history'})}>
        {cs ? 'Historie žebříčku' : 'Ranking history'}</Link></>}
    </nav>
    <p>{cs ? 'Uložená revize' : 'Saved revision'}: <code>{view.revision}</code></p>
    <p><Link to={base+query({view:mode,offset:0})}>{cs ? 'Nejnovější uložený přehled' : 'Latest Saved overview'}</Link>{' · '}
      <Link to={base+query({...chosen,revision:view.revision})}>{cs ? 'Odkaz na tuto revizi' : 'Link to this revision'}</Link></p>
    {!mode && !view.rows.length && <p>{cs ? 'Žádné zveřejněné přihlášky.' : 'No published entries.'}</p>}
    {view.kind === 'editions'
      ? <ul>{view.rows.map(row => <li key={row.edition_id}>
        <Link to={base+query({...pinned,edition:row.edition_id})}>{row.name}</Link> · {whenever(row)}{draw(row) && <> · {draw(row)}</>}
      </li>)}</ul>
      : view.kind === 'ranking-history'
        ? <>
          <h2>{cs ? 'Zveřejněné týdenní žebříčky' : 'Published weekly rankings'}</h2>
          <ul>{view.rows.map(row => <li key={row.revision}><Link to={base+query({view:'ranking',offset:0,revision:row.revision})}>
            S{row.season_index+1} W{row.week}
          </Link></li>)}</ul>
          {!view.rows.length && !view.limited && <p>{cs ? 'Žádné zveřejněné týdny.' : 'No published weeks.'}</p>}
          {view.limited && <p role="status">{cs ? 'Byl dosažen limit čtení historie.' : 'The history read limit was reached.'}</p>}
          {view.before && <Link to={base+query({...pinned,view:'ranking-history',before:view.before})}>
            {cs ? 'Starší zveřejnění' : 'Older publications'}
          </Link>}
        </>
      : view.kind === 'ranking'
        ? <>
          <h2>{cs ? 'Oficiální žebříček' : 'Official ranking'}</h2>
          {view.week && <p>S{view.week.season_index+1} W{view.week.week}</p>}
          {view.rows.length ? <table>
            <thead><tr><th scope="col">{cs ? 'Pořadí' : 'Rank'}</th><th scope="col">{cs ? 'Hráč' : 'Player'}</th>
              <th scope="col">{cs ? 'Body' : 'Points'}</th></tr></thead>
            <tbody>{view.rows.map(row => <tr key={row.player_id}><td>{row.rank}</td>
              <td>{row.display_name || row.player_id}</td><td>{row.points}</td></tr>)}</tbody>
          </table> : <p>{cs ? 'Žádné zveřejněné pozice.' : 'No published ranking positions.'}</p>}
        </>
      : <>
        <p><Link to={base+query(pinned)}>{cs ? 'Turnaje v této revizi' : 'Editions in this revision'}</Link></p>
        {view.publication && <p>{cs ? 'Zveřejněno' : 'Published'}: {whenever(view.publication)}{draw(view.publication) && <> · {draw(view.publication)}</>}</p>}
        <ul>{view.rows.map(row => <li key={row.player_id}>{row.display_name || row.player_id} · {
          row.origin === 'main' ? (cs ? 'Hlavní část' : 'Main') : (cs ? 'Kvalifikace' : 'Qualification')
        } · {row.status === 'confirmed' ? (cs ? 'Potvrzená' : 'Confirmed') : (cs ? 'Předběžná' : 'Provisional')}</li>)}</ul>
      </>}
    {view.next !== null && <Link to={base+query({...chosen,revision:view.revision,offset:view.next})}>
      {cs ? 'Další strana' : 'Next page'}
    </Link>}
  </section>
}

function Page():JSX.Element {
  const {nativeViewerRunId:run = ''} = useParams()
  const [params] = useSearchParams()
  const cs = useLanguage().language === 'cs'
  let entries:JSX.Element
  let ranking = false
  try {
    if (!id.test(run)) throw new Error()
    const chosen = selection(params)
    ranking = chosen.view !== undefined
    entries = <Entries key={run+query(chosen)} run={run} chosen={chosen} />
  } catch {
    entries = <p role="alert">{cs ? 'Neplatný veřejný přehled.' : 'Invalid public Entry view.'}</p>
  }
  return <main className="panel">
    <h1>{ranking ? (cs ? 'Viewer Gen II: žebříček' : 'Gen II Viewer: ranking')
      : (cs ? 'Viewer Gen II: přihlášky' : 'Gen II Viewer: entries')}</h1>
    <p>{cs ? 'Experimentální přehled pouze ke čtení.' : 'Experimental read-only view.'}</p>
    {entries}
  </main>
}

export function ManagedViewerEntryPage():JSX.Element {
  return <LanguageProvider><Page /></LanguageProvider>
}
