import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router-dom'

import { getViewerPlayers } from '../../../api/client'
import type { ViewerPlayer } from '../../../api/types'
import { ViewerActiveRunLinks, ViewerEmptyState, ViewerLandingGrid, ViewerMetadataList, ViewerSectionCard } from '../../../components/viewer/ViewerLandingComponents'
import { useLanguage } from '../../../i18n/LanguageContext'
import { useViewerContext } from '../../../viewer/ViewerContext'
import { useActiveViewerProductRunId } from '../../../viewer/useActiveViewerProductRunId'
import { useViewerOfficialRunContext } from '../../../viewer/useViewerOfficialRunContext'
import { viewerCountryProfilePath, viewerPlayerProfilePath, viewerPlayersPath, viewerRunsPath, viewerTopH2HPath, viewerTopSearchPath } from '../../../viewer/viewerRoutes'
import { playerViewerBranch, verifiedViewerPlayers } from '../people/viewerPlayerDirectory'
import { comparablePlayerIds } from './viewerComparisonDisplay'

export const PUBLIC_COMPARISON_ROSTER_QUERY = 'viewer-public-comparison-roster'

const copy = {
  en: {
    prediction: 'Match Predictor',
    compare: 'Player Comparison',
    description: 'Read-only public player profiles from the verified Saved Viewer Branch. No historical head-to-head record or predicted odds.',
    noRun: 'Select a Product Run first.', browse: 'Open Run browser',
    resolving: 'Verifying the Saved Viewer Branch…', loading: 'Loading the verified Saved player roster…',
    noContext: 'Could not verify the exact Saved Viewer Branch revision and week.',
    historical: 'No Saved player roster is available for this selected week. Latest player profiles are not shown in a historical view.',
    useLatest: 'Use latest Saved week', failed: 'The exact Saved player roster is unavailable.',
    mismatch: 'Saved player roster does not match this Run and Viewer Branch or contains invalid public data.',
    retry: 'Refresh Saved source (GET)', select: 'Choose exact player IDs',
    compareSelect: 'Choose two players by exact ID', run: 'Product Run', branch: 'Viewer Branch', saved: 'Saved week',
    subjects: 'Public profiles', total: 'Total players', sampleTitle: 'Sample public players',
    choose: 'Enter two player IDs to inspect the Saved public profiles.',
    empty: 'There are no player profiles in this Saved roster.',
    first: 'Player A ID', second: 'Player B ID',
    compareFirst: 'First player ID', compareSecond: 'Second player ID',
    show: 'Show player attributes', compareButton: 'Compare players',
    clear: 'Clear player IDs', compareClear: 'Clear comparison',
    invalid: 'Choose two different, valid player IDs.',
    pending: 'Apply the edited player IDs before loading another comparison.',
    missing: 'One or both player IDs are absent from this Saved roster. No comparison is shown.',
    left: 'Player A', right: 'Player B', identity: 'Player', id: 'Player ID', country: 'Country', searchPlayer: 'Search',
    age: 'Age', status: 'Status', active: 'Active', retired: 'Retired',
    comparison: 'Input Comparison', compareSummary: 'Comparison Summary', differences: 'differences',
    ageDifference: 'Age difference', hidden: 'Detailed abilities and internal ratings are unavailable in this public view.',
    links: 'Links', openPlayers: 'Open active Run players', search: 'Open Viewer search', h2h: 'Open H2H comparison',
    deferred: 'Deferred Predictor Outputs',
    noModel: 'There is no connected prediction read model for this Run.',
    noOdds: 'No match-win probability, odds or simulated result is calculated.',
    noInference: 'No historical H2H or future event is inferred from these player profiles.',
  },
  cs: {
    prediction: 'Prediktor zápasu',
    compare: 'Porovnání hráčů',
    description: 'Čtecí porovnání veřejných profilů z ověřené uložené Viewer Branch. Bez historických statistik vzájemných zápasů a bez odhadu kurzů.',
    noRun: 'Nejprve vyber Product Run.', browse: 'Otevřít přehled Runů',
    resolving: 'Ověřuji uloženou Viewer Branch…', loading: 'Načítám ověřený uložený seznam hráčů…',
    noContext: 'Nepodařilo se ověřit přesnou uloženou revizi a týden Viewer Branch.',
    historical: 'Pro vybraný týden není uložený seznam hráčů dostupný. Aktuální profily se v historickém pohledu nezobrazují.',
    useLatest: 'Přejít na nejnovější uložený týden', failed: 'Přesný uložený seznam hráčů není dostupný.',
    mismatch: 'Uložený seznam hráčů neodpovídá tomuto Runu a Viewer Branch nebo obsahuje neplatná veřejná data.',
    retry: 'Znovu načíst uložený zdroj (GET)', select: 'Vyber přesná ID hráčů',
    compareSelect: 'Vyber dva hráče podle přesného ID', run: 'Product Run', branch: 'Viewer Branch', saved: 'Uložený týden',
    subjects: 'Veřejné profily', total: 'Celkem hráčů', sampleTitle: 'Ukázka veřejných profilů',
    choose: 'Zadej dvě ID hráčů pro zobrazení uložených veřejných profilů.',
    empty: 'Uložený seznam zatím neobsahuje žádné profily hráčů.',
    first: 'ID hráče A', second: 'ID hráče B',
    compareFirst: 'ID prvního hráče', compareSecond: 'ID druhého hráče',
    show: 'Zobrazit atributy hráčů', compareButton: 'Porovnat hráče',
    clear: 'Vymazat ID hráčů', compareClear: 'Vymazat porovnání',
    invalid: 'Zadej dvě různá platná ID hráčů.',
    pending: 'Pro nové porovnání potvrď změněná ID hráčů.',
    missing: 'Jedno nebo obě ID v tomto uloženém seznamu chybí. Porovnání se nezobrazuje.',
    left: 'Hráč A', right: 'Hráč B', identity: 'Hráč', id: 'ID hráče', country: 'Země', searchPlayer: 'Vyhledat',
    age: 'Věk', status: 'Stav', active: 'Aktivní', retired: 'Po kariéře',
    comparison: 'Porovnání vstupů', compareSummary: 'Souhrn porovnání', differences: 'rozdíly',
    ageDifference: 'Rozdíl věku', hidden: 'Detailní schopnosti a interní hodnocení nejsou ve veřejném pohledu dostupné.',
    links: 'Odkazy', openPlayers: 'Otevřít hráče aktivního Runu', search: 'Otevřít vyhledávání', h2h: 'Otevřít porovnání H2H',
    deferred: 'Odložené výstupy prediktoru',
    noModel: 'Pro tento Run neexistuje napojený veřejný model predikcí.',
    noOdds: 'Neodhadujeme pravděpodobnost výhry, kurzy ani simulovaný výsledek.',
    noInference: 'Z těchto profilů neodvozujeme historické H2H ani budoucí události.',
  },
} as const

type Labels = (typeof copy)[keyof typeof copy]
type PublicProfile = Pick<ViewerPlayer, 'player_id' | 'name' | 'country_code' | 'age' | 'status'>
const keysA = ['playerA', 'player_a', 'a']
const keysB = ['playerB', 'player_b', 'b']
const sampleSize = 50

function selectedPair(params: URLSearchParams) {
  const left = keysA.flatMap(key => params.getAll(key))
  const right = keysB.flatMap(key => params.getAll(key))
  const first = left[0] ?? ''
  const second = right[0] ?? ''
  return {
    first, second, present: left.length > 0 || right.length > 0,
    valid: left.length === 1 && right.length === 1 && comparablePlayerIds(first, second),
  }
}

function selectedSeasonStart(label: string): number | null {
  const match = /^(\d{4})(?:\/(\d{2}|\d{4}))?$/.exec(label)
  if (!match) return null
  const year = Number(match[1])
  const next = match[2]
  if (next && Number(next) !== (next.length === 2 ? (year + 1) % 100 : year + 1)) return null
  return year
}

function seasonLabel(year: number): string {
  return `${String(year).padStart(4, '0')}/${String((year + 1) % 100).padStart(2, '0')}`
}

function publicProfile(player: ViewerPlayer): PublicProfile {
  // Explicit allowlist, not a spread of the server DTO.
  const { player_id, name, country_code, age, status } = player
  return { player_id, name, country_code, age, status }
}

export function ViewerPublicComparisonPage({ mode }: { mode: 'predictor' | 'compare' | 'h2h' }): JSX.Element {
  const run = useActiveViewerProductRunId() ?? ''
  const navigation = useViewerContext()
  const t = copy[useLanguage().language]
  const predictor = mode === 'predictor'
  const context = useViewerOfficialRunContext(run)
  const branch = playerViewerBranch(context.data, run)
  const revision = context.data?.saved_head_revision_id
  const year = context.data?.current_season
  const week = context.data?.current_week
  const source = branch && context.data?.resolution_version === 'viewer_saved_revision_v2' && typeof revision === 'string' && revision.trim() === revision &&
    revision.length > 0 && revision.length <= 256 &&
    typeof year === 'number' && Number.isSafeInteger(year) && year >= 0 && year <= 9999 &&
    typeof week === 'number' && Number.isSafeInteger(week) && week >= 1 && week <= 61
    ? { branch, revision, year, week } : null
  const contextPending = context.isPending || context.fetchStatus !== 'idle'
  const matchedClock = Boolean(source && source.year === selectedSeasonStart(navigation.selectedSeason) &&
    source.week === navigation.selectedWeek)
  const enabled = Boolean(run && source && !contextPending && !context.isError && matchedClock)
  const rosterQuery = useQuery({
    queryKey: [PUBLIC_COMPARISON_ROSTER_QUERY, run, source?.branch ?? null, source?.revision ?? null],
    queryFn: () => getViewerPlayers(run, source!.revision),
    enabled, retry: false, refetchOnWindowFocus: false,
    // These rows belong to an immutable exact revision. Reuse across the
    // Compare/Predictor aliases until the separately refreshed Viewer context
    // yields another revision, which always receives its own query key.
    staleTime: 60_000,
  })
  const rosterPending = rosterQuery.isPending || rosterQuery.fetchStatus !== 'idle'
  const roster = useMemo(() => {
    if (!enabled || !source || rosterPending || rosterQuery.isError) return null
    const validated = verifiedViewerPlayers(rosterQuery.data, run, source.branch)
    // The endpoint atomically compares this requested revision against the
    // snapshot before projection. Independently validate the response shape,
    // branch/Run, clock and server-side redaction before using any row.
    return validated?.week === source.week &&
      validated.players.every(player => player.current_ovr === null)
      ? validated : null
  }, [enabled, run, source?.branch, source?.revision, source?.week, rosterPending, rosterQuery.isError, rosterQuery.data])

  const [params, setParams] = useSearchParams()
  const pair = selectedPair(params)
  const [left, setLeft] = useState(pair.first)
  const [right, setRight] = useState(pair.second)
  useEffect(() => { setLeft(pair.first) }, [pair.first])
  useEffect(() => { setRight(pair.second) }, [pair.second])
  const synced = left === pair.first && right === pair.second
  const first = synced && pair.valid ? roster?.players.find(player => player.player_id === pair.first) : undefined
  const second = synced && pair.valid ? roster?.players.find(player => player.player_id === pair.second) : undefined
  const players = first && second ? [publicProfile(first), publicProfile(second)] as const : null
  const summary = predictor ? t.comparison : t.compareSummary
  const ageDifference = players ? players[0].age - players[1].age : 0

  function select(firstId: string, secondId: string): void {
    setParams(previous => {
      const next = new URLSearchParams(previous)
      for (const key of [...keysA, ...keysB]) next.delete(key)
      if (firstId && secondId) {
        next.set('playerA', firstId)
        next.set('playerB', secondId)
      }
      return next
    })
  }
  function submit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault()
    const firstId = left.trim(), secondId = right.trim()
    if (comparablePlayerIds(firstId, secondId)) select(firstId, secondId)
  }
  function clear(): void {
    setLeft(''); setRight(''); select('', '')
  }

  return <section className="panel viewer-shell-page">
    <div className="page-intro">
      <h2>{predictor ? t.prediction : t.compare}</h2>
      <p className="subtitle">{t.description}</p>
    </div>
    {!run ? <p className="empty-state">{t.noRun} <Link to={viewerRunsPath()}>{t.browse}</Link></p> : (
      <ViewerLandingGrid>
        <ViewerSectionCard kicker={t.subjects} title={predictor ? t.select : t.compareSelect} variant="hero">
          {contextPending ? <p role="status">{t.resolving}</p>
            : context.isError || !source ? <div role="alert">
              <p>{t.noContext}</p>
              <button type="button" onClick={() => void context.refetch()}>{t.retry}</button>
            </div>
            : !matchedClock ? <>
              <ViewerEmptyState>{t.historical}</ViewerEmptyState>
              <button type="button" onClick={() => navigation.setViewerContext(seasonLabel(source.year), source.week)}>
                {t.useLatest}
              </button>
            </>
            : rosterPending ? <p role="status">{t.loading}</p>
            : rosterQuery.isError || !roster ? <div role="alert">
              <p>{rosterQuery.isError ? t.failed : t.mismatch}</p>
              <button type="button" onClick={() => void context.refetch().then(result => {
                if (result.isSuccess && result.data.saved_head_revision_id === source.revision) {
                  void rosterQuery.refetch()
                }
              })}>{t.retry}</button>
            </div> : null}
          {roster && source ? <ViewerMetadataList ariaLabel={t.subjects} items={[
            { label: t.run, value: run },
            { label: t.branch, value: source.branch },
            { label: t.saved, value: `${seasonLabel(source.year)} · W${roster.week}` },
            { label: t.total, value: roster.player_count },
          ]} /> : null}
          {(matchedClock && source) ? <>
            <form onSubmit={submit} className="viewer-comparison-select">
              <label htmlFor="viewer-public-comparison-first">{predictor ? t.first : t.compareFirst}</label>
              <input id="viewer-public-comparison-first" maxLength={256} value={left}
                onChange={event => setLeft(event.target.value)} />
              <label htmlFor="viewer-public-comparison-second">{predictor ? t.second : t.compareSecond}</label>
              <input id="viewer-public-comparison-second" maxLength={256} value={right}
                onChange={event => setRight(event.target.value)} />
              <div className="actions">
                <button type="submit" disabled={!comparablePlayerIds(left.trim(), right.trim())}>
                  {predictor ? t.show : t.compareButton}
                </button>
                <button type="button" onClick={clear} disabled={!pair.present && !left && !right}>
                  {predictor ? t.clear : t.compareClear}
                </button>
              </div>
            </form>
            {!synced ? <p role="status">{t.pending}</p> : null}
            {synced && pair.present && !pair.valid ? <p role="alert">{t.invalid}</p> : null}
            {synced && pair.valid && roster && !players ? <p role="alert">{t.missing}</p> : null}
            {synced && !pair.present && roster ? <>
              <ViewerEmptyState>{roster.player_count === 0 ? t.empty : t.choose}</ViewerEmptyState>
              {roster.player_count > 0 ? <ul aria-label={t.sampleTitle} className="viewer-home-list">
                {roster.players.slice(0, sampleSize).map(({ player_id, name, country_code }) => <li key={player_id}>
                  <Link to={viewerPlayerProfilePath(run, player_id)}>{name}</Link>
                  {' · '}<Link to={viewerPlayerProfilePath(run, player_id)}>{player_id}</Link>
                  {' · '}<Link to={viewerCountryProfilePath(run, country_code)}>{country_code}</Link>
                </li>)}
              </ul> : null}
            </> : null}
          </> : null}
        </ViewerSectionCard>
        {players ? <>
          {players.map((player, index) => {
            const title = index === 0 ? t.left : t.right
            return <ViewerSectionCard key={player.player_id} title={title} kicker={t.subjects}>
              <ViewerMetadataList ariaLabel={title} items={[
                { label: t.identity, value: <Link to={viewerPlayerProfilePath(run, player.player_id)}>{player.name}</Link> },
                { label: t.id, value: <Link to={viewerPlayerProfilePath(run, player.player_id)}>{player.player_id}</Link> },
                { label: t.country, value: <Link to={viewerCountryProfilePath(run, player.country_code)}>{player.country_code}</Link> },
                { label: t.age, value: player.age },
                { label: t.status, value: player.status === 'active' ? t.active : t.retired },
              ]} />
            </ViewerSectionCard>
          })}
          <ViewerSectionCard title={summary} kicker={t.subjects}>
            <ViewerMetadataList ariaLabel={`${summary} ${t.differences}`} items={[
              { label: t.ageDifference, value: ageDifference > 0 ? `+${ageDifference}` : ageDifference },
            ]} />
            <p className="status">{t.hidden}</p>
          </ViewerSectionCard>
        </> : null}
        {enabled ? <ViewerSectionCard title={t.links} kicker={t.subjects}>
          <ViewerActiveRunLinks links={[
            { label: t.openPlayers, to: viewerPlayersPath(run) },
            { label: t.search, to: viewerTopSearchPath() },
            ...(!predictor && players ? players.map(player => ({
              label: `${t.searchPlayer} ${player.name}`,
              to: viewerTopSearchPath() + '?' + new URLSearchParams({ q: player.player_id }),
            })) : []),
            ...(predictor ? [{ label: t.h2h, to: viewerTopH2HPath() + (players
              ? '?' + new URLSearchParams({ playerA: players[0].player_id, playerB: players[1].player_id }) : '') }] : []),
          ]} />
        </ViewerSectionCard> : null}
        {predictor ? <ViewerSectionCard title={t.deferred} kicker={t.subjects}>
          <ul className="viewer-home-list" aria-label={t.deferred}>
            <li>{t.noModel}</li><li>{t.noOdds}</li><li>{t.noInference}</li>
          </ul>
        </ViewerSectionCard> : null}
      </ViewerLandingGrid>
    )}
  </section>
}
