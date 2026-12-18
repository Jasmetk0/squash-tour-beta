import {useEffect, useState} from 'react'
import {Link, useLocation, useParams, useSearchParams} from 'react-router-dom'

import {record} from '../../api/gen2Managed'
import {LanguageProvider, useLanguage} from '../../i18n/LanguageContext'
import {managedViewerEntryPage} from './managedViewerRoute'

type Selection = {revision?:string; edition?:string; offset:number; player?:string; view?:'players'|'ranking'|'ranking-history'|'entry-history'|'edition-scores'; before?:string; scan?:string}
type Position = {season_index:number; week:number; slot:number; draw_outcome: 'drawn'|'insufficient_applications'|null}
type Edition = Position & {edition_id:string; name:string}
type Application = {player_id:string; display_name:string|null; origin:'main'|'qualification'; status:'provisional'|'confirmed'}
type PublicPlayer = {player_id:string; display_name:string; country_code:string; age:number; status:'active'|'retired';
  tour_entry_season_index:number|null; tour_entry_week:number|null}
type RankingRow = {player_id:string; display_name:string|null; rank:number; points:number}
type RankingWeek = Pick<Position,'season_index'|'week'>
type PublicationLink = RankingWeek & {revision:string; slot:number}
type Score = RankingWeek & {slot:number; player_a_id:string; player_b_id:string; winner_player_id:string;
  player_a_name:string|null; player_b_name:string|null;games_a:number;games_b:number;retired:boolean}
type View = {revision:string; next:number|null} & (
  {kind:'editions'; rows:Edition[]} |
  {kind:'ranking'; week:RankingWeek|null; rows:RankingRow[]} |
  {kind:'players'; week:RankingWeek; rows:PublicPlayer[]} |
  {kind:'edition-scores'; confirmed:boolean; rows:Score[]} |
  {kind:'ranking-history'|'entry-history'; before:string|null; scan:string|null; limited:boolean; rows:PublicationLink[]} |
  {kind:'applications'; publication:Position|null; rows:Application[]}
)

const id = /^[A-Za-z0-9_-]{1,128}$/
const scanToken = /^[A-Za-z0-9_-]{32}$/
const editionKey = /^[A-Za-z0-9_.-]{3,80}$/
const integer = (value:unknown):value is number => typeof value === 'number' && Number.isSafeInteger(value)

function selection(params:URLSearchParams, hash:string):Selection {
  const keys = new Set(['revision_id', 'edition_id', 'offset', 'view', 'before_revision_id', 'player_id'])
  if ([...params.keys()].some(key => !keys.has(key) || params.getAll(key).length !== 1)) throw new Error()
  const revision = params.get('revision_id') ?? undefined
  const edition = params.get('edition_id') ?? undefined
  const offset = params.get('offset') ?? '0'
  const player = params.get('player_id') ?? undefined
  const view = params.get('view') ?? undefined
  const before = params.get('before_revision_id') ?? undefined
  const history = view === 'ranking-history' || view === 'entry-history'
  if (view !== undefined && view !== 'players' && view !== 'ranking' && view !== 'edition-scores' && !history) throw new Error()
  if (((view === 'entry-history' || view === 'edition-scores') && edition === undefined)
      || ((view === 'players' || view === 'ranking' || view === 'ranking-history') && edition !== undefined)) throw new Error()
  if (player !== undefined && (view !== 'players' || revision === undefined || params.has('offset')
      || !player.length || player.length > 128 || /[\u0000-\u001f\u007f]/.test(player))) throw new Error()
  if (view === 'players' && Number(offset) > 0 && revision === undefined) throw new Error()
  if ((history && params.has('offset'))
      || (before !== undefined && (!history || revision === undefined || !id.test(before)))) throw new Error()
  const scan = hash.startsWith('#scan=') ? hash.slice(6) : undefined
  if (scan !== undefined && (view !== 'ranking-history' || revision === undefined || before !== undefined
      || !scanToken.test(scan))) throw new Error()
  if ((revision !== undefined && !id.test(revision)) || (edition !== undefined && !editionKey.test(edition))
      || !/^[0-9]{1,9}$/.test(offset)) throw new Error()
  return {revision,edition,player,offset:Number(offset),view,before,scan}
}

function query({revision,edition,player,offset,view,before,scan}:Selection, page=true):string {
  const params = new URLSearchParams()
  if (page && view !== undefined) params.set('view', view)
  if (before !== undefined) params.set('before_revision_id', before)
  if (revision !== undefined) params.set('revision_id', revision)
  if (edition !== undefined) params.set('edition_id', edition)
  if (player !== undefined) params.set('player_id', player)
  if (offset > 0) params.set('offset', String(offset))
  return (params.size ? `?${params}` : '') + (page && scan ? `#scan=${scan}` : '')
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
    signal, headers:{Accept:'application/json', ...(chosen.scan ? {'X-Gen2-Viewer-Scan':chosen.scan} : {})}, cache:'no-store', credentials:'same-origin', redirect:'error',
  })
  if (!reply.ok || !reply.headers.get('Content-Type')?.toLowerCase().includes('application/json')) throw new Error()
  const value:unknown = await reply.json()
  if (!record(value) || value.schema_version !== `gen2_managed_viewer_${type.replace('-', '_')}.v1` || value.run_id !== run
      || typeof value.viewer_branch_id !== 'string' || !id.test(value.viewer_branch_id)
      || typeof value.revision_id !== 'string' || !id.test(value.revision_id)
      || (chosen.revision !== undefined && value.revision_id !== chosen.revision)
      || !Array.isArray(value.rows)) throw new Error()
  if (type === 'ranking-history' || type === 'entry-history') {
    const next = value.next_before_revision_id
    const scan = type === 'ranking-history' ? value.scan_continuation ?? null : null
    if ((scan !== null && (typeof scan !== 'string' || !scanToken.test(scan)
          || scan === chosen.scan || value.history_limited !== true))
        || (type === 'entry-history' && value.edition_id !== chosen.edition)
        || value.rows.length > 10 || typeof value.history_limited !== 'boolean'
        || (next !== null && (typeof next !== 'string' || !id.test(next)))) throw new Error()
    const rows = value.rows.map((row:unknown):PublicationLink => {
      if (!record(row) || typeof row.revision_id !== 'string' || !id.test(row.revision_id)
          || !integer(row.season_index) || row.season_index < 0 || !integer(row.week) || row.week < 1) throw new Error()
      const slot = type === 'entry-history' ? row.slot : 0
      if (!integer(slot) || (type === 'entry-history' && (slot < 1 || slot > 8))) throw new Error()
      return {revision:row.revision_id,season_index:row.season_index,week:row.week,slot}
    })
    for (let i=1;i<rows.length;i++) {
      const current = rows[i], previous = rows[i-1]
      if (current.season_index > previous.season_index
          || (current.season_index === previous.season_index && (current.week > previous.week
            || (current.week === previous.week && current.slot >= previous.slot)))) throw new Error()
    }
    if (new Set(rows.map(row => row.revision)).size !== rows.length || rows.some(row => row.revision === chosen.before)
        || (next !== null && rows[rows.length-1]?.revision !== next)) throw new Error()
    return {revision:value.revision_id,next:null,kind:type,before:next,scan,limited:value.history_limited,rows}
  }
  if (((type === 'entries' || type === 'edition-scores') && value.edition_id !== (chosen.edition ?? null)) || value.offset !== chosen.offset
      || value.rows.length > 30 || !integer(value.total_rows)) throw new Error()
  const end = chosen.offset + value.rows.length
  const next = end < value.total_rows ? end : null
  if (value.total_rows < end || (next !== null && !value.rows.length) || value.next_offset !== next) throw new Error()
  const common = {revision:value.revision_id, next}
  if (type === 'players') {
    const week = value.week
    if (!record(week) || !integer(week.season_index) || week.season_index < 0
        || !integer(week.week) || week.week < 1 || value.player_id !== (chosen.player ?? null)
        || (chosen.player !== undefined && (value.rows.length !== 1 || value.total_rows !== 1))) throw new Error()
    const seasonIndex = week.season_index, weekNumber = week.week
    const rows = value.rows.map((row:unknown):PublicPlayer => {
      if (!record(row) || typeof row.player_id !== 'string' || !row.player_id.length || row.player_id.length > 128
          || typeof row.display_name !== 'string' || !row.display_name
          || typeof row.country_code !== 'string' || row.country_code.length !== 3
          || !integer(row.age) || row.age < 0 || row.age > 120 || (row.status !== 'active' && row.status !== 'retired')
          || ((row.tour_entry_week === null) !== (row.tour_entry_season_index === null))
          || (row.tour_entry_week !== null && (!integer(row.tour_entry_week) || row.tour_entry_week < 1
             || !integer(row.tour_entry_season_index) || row.tour_entry_season_index < 0
             || row.tour_entry_season_index > seasonIndex
             || (row.tour_entry_season_index === seasonIndex && row.tour_entry_week > weekNumber)))) throw new Error()
      return {player_id:row.player_id, display_name:row.display_name, country_code:row.country_code,
        age:row.age,status:row.status,tour_entry_season_index:row.tour_entry_season_index as number|null,
        tour_entry_week:row.tour_entry_week as number|null}
    })
    if (new Set(rows.map(row => row.player_id)).size !== rows.length
        || (chosen.player !== undefined && rows[0]?.player_id !== chosen.player)) throw new Error()
    return {...common,kind:'players',week:{season_index:seasonIndex,week:weekNumber},rows}
  }
  if (type === 'edition-scores') {
    if (typeof value.confirmed !== 'boolean' || (!value.confirmed && value.total_rows !== 0) || value.rows.length > 8) throw new Error()
    const rows = value.rows.map((row:unknown):Score => {
      if (!record(row) || !integer(row.season_index) || row.season_index < 0 || !integer(row.week) || row.week < 1
          || !integer(row.slot) || row.slot < 1 || typeof row.player_a_id !== 'string'
          || typeof row.player_b_id !== 'string' || row.player_a_id === row.player_b_id
          || (row.winner_player_id !== row.player_a_id && row.winner_player_id !== row.player_b_id)
          || (row.player_a_name !== null && typeof row.player_a_name !== 'string')
          || (row.player_b_name !== null && typeof row.player_b_name !== 'string')
          || !integer(row.games_a) || row.games_a < 0 || !integer(row.games_b) || row.games_b < 0
          || typeof row.retired !== 'boolean') throw new Error()
      return {season_index:row.season_index,week:row.week,slot:row.slot,player_a_id:row.player_a_id,
        player_b_id:row.player_b_id,winner_player_id:row.winner_player_id,player_a_name:row.player_a_name,
        player_b_name:row.player_b_name,games_a:row.games_a,games_b:row.games_b,retired:row.retired}
    })
    return {...common,kind:'edition-scores',confirmed:value.confirmed,rows}
  }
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
  const {revision,edition,player,offset,view:mode,before,scan} = chosen
  useEffect(() => {
    const controller = new AbortController()
    void load(run,{revision,edition,player,offset,view:mode,before,scan},controller.signal).then(result => {
      if (!controller.signal.aborted) setView(result)
    }, () => {
      if (!controller.signal.aborted) setUnavailable(true)
    })
    return () => controller.abort()
  },[run,revision,edition,player,offset,mode,before,scan])
  const base = managedViewerEntryPage(run)
  const whenever = (p:Pick<Position,'season_index'|'week'|'slot'>) => `S${p.season_index+1} W${p.week} · slot ${p.slot}`
  const draw = (p:Position) => p.draw_outcome === 'drawn' ? (cs ? 'Los zveřejněn' : 'Draw published')
    : p.draw_outcome === 'insufficient_applications' ? (cs ? 'Nedostatek přihlášek' : 'Insufficient entries') : null
  if (unavailable && scan) return <>
    <p role="alert">{cs ? 'V procházení historie už nelze pokračovat.' : 'This history continuation is no longer available.'}</p>
    <Link to={base+query({view:'ranking-history',revision,offset:0})}>
      {cs ? 'Začít znovu od uložené revize' : 'Restart from this Saved revision'}</Link>{' · '}
    <Link to={base+query({view:'ranking-history',offset:0})}>
      {cs ? 'Nejnovější uložená historie' : 'Latest Saved history'}</Link>
  </>
  if (unavailable) return <p role="alert">{mode === 'players'
    ? (cs ? 'Uložení hráči nejsou dostupní.' : 'The Saved players are unavailable.')
    : mode === 'edition-scores'
    ? (cs ? 'Uložené výsledky nejsou dostupné.' : 'The Saved scores are unavailable.')
    : mode && mode !== 'entry-history'
    ? (cs ? 'Uložený žebříček není dostupný.' : 'The Saved ranking is unavailable.')
    : (cs ? 'Uložený přehled přihlášek není dostupný.' : 'The Saved Entry view is unavailable.')}</p>
  if (!view) return <p role="status">{cs ? 'Načítám zveřejněná data…' : 'Loading published data…'}</p>
  const pinned = {revision:view.revision, offset:0}
  return <section>
    <nav aria-label={cs ? 'Veřejné přehledy' : 'Public views'}>
      {mode && <Link to={base+query(pinned)}>{cs ? 'Zveřejněné přihlášky' : 'Published entries'}</Link>}
      {mode !== 'ranking' && <Link to={base+query({...pinned,view:'ranking'})}>{cs ? 'Oficiální žebříček' : 'Official ranking'}</Link>}
      {mode !== 'players' && <> · <Link to={base+query({...pinned,view:'players'})}>{cs ? 'Hráči' : 'Players'}</Link></>}
      {mode === 'ranking' && <> · <Link to={base+query({...pinned,view:'ranking-history'})}>
        {cs ? 'Historie žebříčku' : 'Ranking history'}</Link></>}
    </nav>
    <p>{cs ? 'Uložená revize' : 'Saved revision'}: <code>{view.revision}</code></p>
    <p><Link to={base+query({view:mode,edition:mode === 'entry-history' || mode === 'edition-scores' ? edition : undefined,offset:0})}>{cs ? 'Nejnovější uložený přehled' : 'Latest Saved overview'}</Link>{' · '}
      <Link to={base+query(scan ? {...pinned,view:mode} : {...chosen,revision:view.revision})}>{cs ? 'Odkaz na tuto revizi' : 'Link to this revision'}</Link></p>
    {!mode && !view.rows.length && <p>{cs ? 'Žádné zveřejněné přihlášky.' : 'No published entries.'}</p>}
    {view.kind === 'editions'
      ? <ul>{view.rows.map(row => <li key={row.edition_id}>
        <Link to={base+query({...pinned,edition:row.edition_id})}>{row.name}</Link> · {whenever(row)}{draw(row) && <> · {draw(row)}</>}
      </li>)}</ul>
      : view.kind === 'ranking-history' || view.kind === 'entry-history'
        ? <>
          <h2>{view.kind === 'entry-history' ? (cs ? 'Historie zveřejněných přihlášek' : 'Published Entry history')
            : (cs ? 'Zveřejněné týdenní žebříčky' : 'Published weekly rankings')}</h2>
          {view.kind === 'entry-history' && <p><Link to={base+query({...pinned,edition})}>
            {cs ? 'Přihlášky v této revizi' : 'Entries in this revision'}</Link></p>}
          <ul>{view.rows.map(row => <li key={row.revision}><Link to={base+query({
            view:view.kind === 'ranking-history' ? 'ranking' : undefined,
            edition:view.kind === 'entry-history' ? edition : undefined,offset:0,revision:row.revision,
          })}>
            {row.slot ? whenever(row) : `S${row.season_index+1} W${row.week}`}
          </Link></li>)}</ul>
          {!view.rows.length && !view.limited && <p>{cs ? 'Žádná zveřejnění.' : 'No publications.'}</p>}
          {view.limited && <p role="status">{view.scan
            ? (cs ? 'Ověřování historie lze dokončit po částech.' : 'History can be verified in several steps.')
            : (cs ? 'Byl dosažen limit čtení historie.' : 'The history read limit was reached.')}</p>}
          {view.scan && <Link to={base+query({...pinned,view:'ranking-history',scan:view.scan})}>
            {cs ? 'Pokračovat v ověřování historie' : 'Continue checking earlier publications'}
          </Link>}
          {!view.scan && view.before && <Link to={base+query({...pinned,view:view.kind,edition,before:view.before})}>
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
      : view.kind === 'players' ? <>
        <h2>{cs ? 'Hráči v uložené revizi' : 'Players in Saved revision'}</h2>
        <p>S{view.week.season_index+1} W{view.week.week}</p>
        {player !== undefined && <p><Link to={base+query({...pinned,view:'players'})}>
          {cs ? 'Všichni hráči v této revizi' : 'All players in this revision'}</Link></p>}
        {view.rows.length ? <table>
          <thead><tr><th scope="col">{cs ? 'Hráč' : 'Player'}</th><th scope="col">{cs ? 'Země' : 'Country'}</th>
            <th scope="col">{cs ? 'Věk' : 'Age'}</th><th scope="col">{cs ? 'Stav' : 'Status'}</th>
            <th scope="col">{cs ? 'Vstup na Tour' : 'Tour entry'}</th></tr></thead>
          <tbody>{view.rows.map(row => <tr key={row.player_id}>
            <td>{player !== undefined ? row.display_name : <Link to={base+query({...pinned,view:'players',player:row.player_id})}>
              {row.display_name}</Link>}</td>
            <td>{row.country_code}</td><td>{row.age}</td><td>{row.status === 'active' ? (cs ? 'Aktivní' : 'Active') : (cs ? 'Ukončená kariéra' : 'Retired')}</td>
            <td>{row.tour_entry_season_index !== null ? `S${row.tour_entry_season_index+1} W${row.tour_entry_week}` : '—'}</td>
          </tr>)}</tbody>
        </table> : <p>{cs ? 'Žádní hráči.' : 'No players.'}</p>}
      </>
      : view.kind === 'edition-scores' ? <>
        <h2>{cs ? 'Výsledky turnaje' : 'Edition scores'}</h2>
        <p><Link to={base+query({...pinned,edition})}>
          {cs ? 'Přihlášky v této revizi' : 'Entries in this revision'}</Link></p>
        {!view.confirmed ? <p>{cs ? 'V této revizi ještě nejsou potvrzené výsledky.' : 'No confirmed results in this revision.'}</p>
          : view.rows.length ? <table>
            <thead><tr><th scope="col">{cs ? 'Termín' : 'When'}</th><th scope="col">{cs ? 'Hráči' : 'Players'}</th>
              <th scope="col">{cs ? 'Gemy' : 'Games'}</th><th scope="col">{cs ? 'Vítěz' : 'Winner'}</th></tr></thead>
            <tbody>{view.rows.map((row,i) => <tr key={offset+i}>
              <td>{whenever(row)}</td>
              <td>{row.player_a_name || row.player_a_id} · {row.player_b_name || row.player_b_id}</td>
              <td>{row.games_a} – {row.games_b}{row.retired && (cs ? ' (skreč)' : ' (retired)')}</td>
              <td>{row.winner_player_id === row.player_a_id ? row.player_a_name || row.player_a_id
                : row.player_b_name || row.player_b_id}</td>
            </tr>)}</tbody>
          </table> : <p>{cs ? 'Žádné odehrané zápasy.' : 'No played matches.'}</p>}
      </>
      : view.kind === 'applications' ? <>
        <p><Link to={base+query(pinned)}>{cs ? 'Turnaje v této revizi' : 'Editions in this revision'}</Link></p>
        {view.publication && <>
          <p>{cs ? 'Zveřejněno' : 'Published'}: {whenever(view.publication)}{draw(view.publication) && <> · {draw(view.publication)}</>}</p>
          <p><Link to={base+query({...pinned,edition,view:'entry-history'})}>
            {cs ? 'Historie přihlášek' : 'Entry history'}</Link>
            {view.publication.draw_outcome === 'drawn' && <> · <Link to={base+query({...pinned,edition,view:'edition-scores'})}>
              {cs ? 'Výsledky turnaje' : 'Edition scores'}</Link></>}</p>
        </>}
        <ul>{view.rows.map(row => <li key={row.player_id}>{row.display_name || row.player_id} · {
          row.origin === 'main' ? (cs ? 'Hlavní část' : 'Main') : (cs ? 'Kvalifikace' : 'Qualification')
        } · {row.status === 'confirmed' ? (cs ? 'Potvrzená' : 'Confirmed') : (cs ? 'Předběžná' : 'Provisional')}</li>)}</ul>
      </> : null}
    {view.next !== null && <Link to={base+query({...chosen,revision:view.revision,offset:view.next})}>
      {cs ? 'Další strana' : 'Next page'}
    </Link>}
  </section>
}

function Page():JSX.Element {
  const {nativeViewerRunId:run = ''} = useParams()
  const [params] = useSearchParams()
  const {hash} = useLocation()
  const cs = useLanguage().language === 'cs'
  let entries:JSX.Element
  let heading:Selection['view']
  try {
    if (!id.test(run)) throw new Error()
    const chosen = selection(params,hash)
    heading = chosen.view
    entries = <Entries key={run+query(chosen)} run={run} chosen={chosen} />
  } catch {
    entries = <p role="alert">{cs ? 'Neplatný veřejný přehled.' : 'Invalid public Entry view.'}</p>
  }
  return <main className="panel">
    <h1>{heading === 'players' ? (cs ? 'Viewer Gen II: hráči' : 'Gen II Viewer: players')
      : heading === 'edition-scores' ? (cs ? 'Viewer Gen II: výsledky' : 'Gen II Viewer: scores')
      : heading === 'ranking' || heading === 'ranking-history' ? (cs ? 'Viewer Gen II: žebříček' : 'Gen II Viewer: ranking')
      : (cs ? 'Viewer Gen II: přihlášky' : 'Gen II Viewer: entries')}</h1>
    <p>{cs ? 'Experimentální přehled pouze ke čtení.' : 'Experimental read-only view.'}</p>
    {entries}
  </main>
}

export function ManagedViewerEntryPage():JSX.Element {
  return <LanguageProvider><Page /></LanguageProvider>
}
