import {rankingMilestoneRow, checkRankingMilestones, type RankingCoverage} from './gen2RankingMilestones'
import type {TourView} from './calendarTour'
import {digest, managedBranchApi, managedRequestWithHeaders, record} from './gen2Managed'
import type {ManagedSavedRow, ManagedSavedSelection} from './gen2ManagedTour'

type SavedWeek = Pick<ManagedSavedSelection, 'season_index' | 'week'>
export type SavedSportRevision = ManagedSavedRow & SavedWeek

export type SportKind = 'players' | 'editions' | 'seasons' | 'publications' | 'results' | 'matches'
  | 'player-rankings' | 'player-publications' | 'player-matches' | 'player-open-matches' | 'player-lifecycle' | 'player-ranking-milestones' | 'player-results' | 'entry-editions' | 'entry-applications'
type LifecyclePosition = {ordinal:number; season_index:number; week:number}
export type LifecycleCoverage = {as_of:LifecyclePosition; first_transition:LifecyclePosition|null;
  last_transition:LifecyclePosition|null; transition_count:number; opening_professional:boolean|null}
type EntryPublication = {season_index:number; week:number; slot:number; draw_outcome:null|'drawn'|'insufficient_applications'}
export type SportPage = {rows: Record<string, unknown>[], offset: number, next: number | null, total: number;
  entryPublication?: EntryPublication; lifecycleCoverage?: LifecycleCoverage; rankingCoverage?: RankingCoverage
  milestonePages?: ReadonlyMap<number,string>}
export type RankingPage = SportPage & {week: number, season: number, fingerprint: string}

const int = (value: unknown, min = 0): value is number =>
  typeof value === 'number' && Number.isSafeInteger(value) && value >= min
const string = (value: unknown): value is string => typeof value === 'string' && value.length > 0
const name = (value: unknown) => value === null || string(value)
const entryPublication = (value: unknown): value is EntryPublication => record(value)
  && int(value.season_index) && int(value.week,1) && int(value.slot,1) && value.slot <= 8
  && (value.draw_outcome === null || value.draw_outcome === 'drawn' || value.draw_outcome === 'insufficient_applications')

// Compare Run positions, not calendar years or a fixed number of weeks per season.
function visibleAt(season: unknown, week: unknown, selected: SavedWeek, includeSelected = true) {
  return int(season) && int(week, 1) && (season < selected.season_index
    || (season === selected.season_index && (includeSelected ? week <= selected.week : week < selected.week)))
}

function visibleRow(kind: SportKind, item: Record<string,unknown>, selected: SavedWeek) {
  if (kind === 'seasons') return int(item.season_index) && item.season_index <= selected.season_index
  if (kind === 'entry-editions') return visibleAt(item.season_index, item.week, selected)
  if (kind === 'editions' && !item.confirmed) return true
  if (kind === 'editions' || kind === 'publications' || kind === 'player-results'
    || kind === 'player-open-matches' || isPlayerHistory(kind)) {
    return visibleAt(item.season_index, item.week, selected)
  }
  return true
}

function validatePage(value: unknown, view: TourView, row: ManagedSavedRow, offset: number, limit = 30): SportPage {
  if (!record(value) || value.run_id !== view.run_id || value.branch_id !== view.branch_id
    || value.revision_id !== row.revision_id || value.root !== row.root || value.offset !== offset
    || !int(value.total_rows) || !int(offset) || (offset !== 0 && offset >= value.total_rows)
    || !Array.isArray(value.rows) || !value.rows.every(record)
    || value.rows.length !== Math.min(limit, value.total_rows - offset)
    || value.next_offset !== (offset + value.rows.length < value.total_rows ? offset + value.rows.length : null)) {
    throw new Error('Saved page does not match the selected revision')
  }
  return {rows:value.rows, offset, next:value.next_offset as number | null, total:value.total_rows}
}

function path(view: TourView, row: ManagedSavedRow, leaf: string) {
  return managedBranchApi(view.run_id, view.branch_id) + '/calendar-tour/saved-revisions/'
    + encodeURIComponent(row.revision_id) + '/' + leaf
}

export const isPlayerHistory = (kind: string) => kind === 'player-rankings' || kind === 'player-publications'
export const isMatches = (kind: string) => kind === 'matches' || kind === 'player-matches' || kind === 'player-open-matches'

const publicationRow = (r: Record<string,unknown>) =>
  int(r.ordinal) && int(r.season_index) && int(r.week,1) && digest(r.fingerprint)
const playerRanking = (r: Record<string,unknown>) =>
  int(r.season_index) && int(r.week,1) && (r.rank === null ? r.points === null : int(r.rank,1) && int(r.points))
const matchRow = (r: Record<string,unknown>) =>
  string(r.match_id) && [r.player_a_id, r.player_b_id, r.winner_player_id].every(string)
  && r.player_a_id !== r.player_b_id && [r.player_a_id,r.player_b_id].includes(r.winner_player_id)
  && [r.player_a_name, r.player_b_name, r.winner_player_name].every(name) && int(r.rally_count)

function awardPoints(r: Record<string,unknown>) {
  if (r.main_points === null) return r.qualification_points === null
  return r.ranked === true && int(r.main_points) && int(r.qualification_points)
}

const resultIdentity = (r: Record<string,unknown>) =>
  string(r.player_id) && string(r.edition_id) && string(r.name) && int(r.season_index) && int(r.week,1)
  && digest(r.source_fingerprint)
const resultRow = (r: Record<string,unknown>) => resultIdentity(r)
  && typeof r.ranked === 'boolean' && (r.stage === null || string(r.stage))
  && int(r.wins) && int(r.losses) && awardPoints(r)

const lifecyclePosition = (r:unknown): r is LifecyclePosition & Record<string,unknown> => record(r)
  && int(r.ordinal) && int(r.season_index) && int(r.week,1)
const lifecycleRow = (r:Record<string,unknown>) => lifecyclePosition(r)
  && string(r.player_id) && string(r.command_id) && (r.source === 'pre-tour' || r.source === 'tour')
  && (r.event === 'turn_pro' || r.event === 'retirement')
  && (digest(r.source_fingerprint) || (r.source === 'pre-tour' && r.event === 'retirement' && r.source_fingerprint === null))

export function savedPosition(r:unknown, width:number|undefined) {
  return lifecyclePosition(r) && int(width,1) && r.week <= width && r.ordinal === r.season_index * width + r.week - 1
}

function lifecycleCoverage(value:unknown, page:SportPage, selected:SavedWeek, width:number|undefined): value is LifecycleCoverage {
  if (!record(value) || !lifecyclePosition(value.as_of) || !savedPosition(value.as_of,width)
    || value.as_of.season_index !== selected.season_index || value.as_of.week !== selected.week || !int(value.transition_count)
    || !(value.opening_professional === null || typeof value.opening_professional === 'boolean')) return false
  if (value.transition_count === 0) return value.first_transition === null && value.last_transition === null && page.total === 0
  if (!lifecyclePosition(value.first_transition) || !lifecyclePosition(value.last_transition)) return false
  if (!savedPosition(value.first_transition,width) || !savedPosition(value.last_transition,width)
    || !page.rows.every(r => savedPosition(r,width))) return false
  const first = value.first_transition.ordinal, last = value.last_transition.ordinal
  if (value.opening_professional && page.rows.some(r => r.event === 'turn_pro')) return false
  return first <= last && last <= value.as_of.ordinal && value.transition_count <= last-first+1
    && (value.transition_count === 1) === (first === last)
    && page.rows.every(r => Number(r.ordinal) >= first && Number(r.ordinal) <= last)
    && page.rows.every((r,i) => i === 0 || Number(r.ordinal) <= Number(page.rows[i-1].ordinal))
}

const checks: Record<SportKind, (row: Record<string, unknown>) => boolean> = {
  players: r => string(r.player_id) && name(r.display_name),
  seasons: r => int(r.season_index),
  editions: r => string(r.edition_id) && string(r.name) && int(r.season_index) && int(r.week, 1)
    && typeof r.confirmed === 'boolean',
  publications: publicationRow,
  results: r => string(r.player_id) && name(r.display_name) && string(r.stage)
    && int(r.main_points) && int(r.qualification_points),
  'entry-editions': r => Object.keys(r).length === 6 && string(r.edition_id) && string(r.name) && entryPublication(r),
  'entry-applications': r => Object.keys(r).length === 4 && string(r.player_id) && name(r.display_name)
    && (r.origin === 'main' || r.origin === 'qualification') && (r.status === 'provisional' || r.status === 'confirmed'),
  'player-rankings': playerRanking,
  'player-publications': r => publicationRow(r) && playerRanking(r),
  'player-results': resultRow,
  'player-lifecycle': lifecycleRow,
  'player-ranking-milestones': rankingMilestoneRow,
  matches: matchRow,
  'player-matches': matchRow,
  'player-open-matches': r => matchRow(r) && int(r.rally_count,1) && string(r.edition_id) && string(r.edition_name)
    && int(r.season_index) && int(r.week,1) && int(r.slot,1),
}

export type SportFilter = {query?: string; playerId?: string}
export const sportPageSize = (kind: string) => kind === 'player-results' ? 4 : isPlayerHistory(kind) ? 8 : 30
const hasPlayerItem = (kind: SportKind) => isPlayerHistory(kind) || kind === 'player-results' || kind === 'player-open-matches' || kind === 'player-lifecycle' || kind === 'player-ranking-milestones'
function exactPlayerResults(rows: SportPage['rows'], playerId?: string) {
  return new Set(rows.map(r => r.edition_id)).size === rows.length && rows.every(r => r.player_id === playerId)
}

function checkPlayerPage(kind: SportKind, rows: SportPage['rows'], playerId?: string) {
  if (kind === 'players') return new Set(rows.map(r => r.player_id)).size === rows.length
  if (kind === 'player-matches' || kind === 'player-open-matches') return new Set(rows.map(r => r.match_id)).size === rows.length
    && rows.every(r => r.player_a_id === playerId || r.player_b_id === playerId)
  if (kind === 'player-lifecycle') return new Set(rows.map(r => r.event)).size === rows.length
    && rows.every(r => r.player_id === playerId)
  if (kind === 'player-publications') return rows.every((r,i) => i === 0 || Number(r.ordinal) < Number(rows[i-1].ordinal))
  return kind !== 'player-results' || exactPlayerResults(rows,playerId)
}

export async function inspectSavedSport(view: TourView, row: SavedSportRevision, kind: SportKind, offset: number,
  signal: AbortSignal, item?: string, filter: SportFilter = {}, previous?: SportPage): Promise<SportPage> {
  const limit = sportPageSize(kind)
  const playerId = hasPlayerItem(kind) ? item : filter.playerId
  const editionId = hasPlayerItem(kind) ? undefined : item
  const params = new URLSearchParams({kind, offset:String(offset), limit:String(limit)})
  if (playerId) params.set('player_id',playerId)
  if (editionId) params.set('edition_id',editionId)
  if (filter.query) params.set('q',filter.query)
  const {value} = await managedRequestWithHeaders(path(view,row,'sport-history') + '?' + params, undefined, signal)
  const page = validatePage(value,view,row,offset,limit)
  if (!record(value) || value.schema_version !== 'gen2_managed_saved_sport_history.v1' || value.kind !== kind
    || value.edition_id !== (editionId ?? null) || value.player_id !== (playerId ?? null) || value.q !== filter.query
    || !page.rows.every(r => checks[kind](r) && visibleRow(kind, r, row)) || !checkPlayerPage(kind,page.rows,playerId)) {
    throw new Error('Invalid Saved sport history')
  }
  const width = view.run_calendar?.weeks_per_year ?? view.state?.week.calendar.weeks_per_year
  if (kind === 'player-lifecycle') {
    if (!lifecycleCoverage(value.lifecycle_coverage,page,row,width) || page.total > 2) throw new Error('Invalid Saved lifecycle evidence')
    return {...page,lifecycleCoverage:value.lifecycle_coverage}
  }
  if (kind === 'player-ranking-milestones') {
    const coverage = value.ranking_coverage
    if (!checkRankingMilestones(coverage,page,playerId,previous)
      || coverage.as_of.season_index !== row.season_index || coverage.as_of.week !== row.week
      || !savedPosition(coverage.as_of,width) || !page.rows.every(r => savedPosition(r,width))
      || (coverage.publication_count > 0 && (!savedPosition(coverage.first_publication,width)
        || !savedPosition(coverage.last_publication,width)))) {
      throw new Error('Invalid Saved ranking milestone evidence')
    }
    const milestonePages = new Map(previous?.milestonePages)
    const signature = JSON.stringify(page.rows.map(r => [r.ordinal,r.rank,r.points,r.fingerprint,r.event,r.first_top_rank]))
    if (milestonePages.has(offset) && milestonePages.get(offset) !== signature) {
      throw new Error('Changed Saved ranking milestone evidence')
    }
    milestonePages.set(offset,signature)
    return {...page,rankingCoverage:coverage,milestonePages}
  }
  if (kind === 'entry-applications') {
    const publication = value.entry_publication
    if ((publication === null ? page.total !== 0 : !entryPublication(publication)
      || !visibleAt(publication.season_index, publication.week, row) || Object.keys(publication).length !== 4)
      || new Set(page.rows.map(r => r.player_id)).size !== page.rows.length) {
      throw new Error('Public Entry list does not match the Saved revision')
    }
    if (entryPublication(publication)) return {...page,entryPublication:publication}
  }
  return page
}

export type RankingPublication = SavedWeek & {ordinal: number; fingerprint: string}

function visibleRankingWeek(value: unknown, selected: SavedWeek): value is SavedWeek {
  return record(value) && visibleAt(value.season_index,value.week,selected)
}

export async function inspectPagedRanking(view: TourView, row: SavedSportRevision, offset: number,
  signal: AbortSignal, publication?: RankingPublication, previous?: RankingPage): Promise<RankingPage> {
  const params = new URLSearchParams({offset:String(offset)})
  if (publication) params.set('ordinal',String(publication.ordinal))
  const {value} = await managedRequestWithHeaders(path(view,row,'ranking') + '?' + params, undefined, signal)
  const page = validatePage(value,view,row,offset)
  if (!record(value) || value.schema_version !== 'gen2_managed_saved_ranking.v1' || !digest(value.ranking_fingerprint)
    || !visibleRankingWeek(value.ranking_week,row)
    || (publication && (value.ranking_fingerprint !== publication.fingerprint
      || value.ranking_week.season_index !== publication.season_index || value.ranking_week.week !== publication.week))
    || (previous && (value.ranking_fingerprint !== previous.fingerprint || page.total !== previous.total
      || value.ranking_week.season_index !== previous.season || value.ranking_week.week !== previous.week))
    || !page.rows.every((r,i) => r.rank === offset + i + 1 && string(r.player_id) && name(r.display_name) && int(r.points))
    || new Set(page.rows.map(r => r.player_id)).size !== page.rows.length) {
    throw new Error('Invalid Saved ranking page')
  }
  return {...page, week:value.ranking_week.week, season:value.ranking_week.season_index, fingerprint:value.ranking_fingerprint}
}

export type RankingSelection = {playerId: string; rank: number; points: number; fingerprint: string; week: number; season: number; ordinal?: number}
// Only retain evidence for pages requested within this open breakdown.
export type ContributionPage = SportPage & {
  zeros: number
  visited: ReadonlyMap<number,string>
  editions: ReadonlySet<string>
  sum: number
}
export async function inspectRankingContributions(view: TourView, row: SavedSportRevision, offset: number,
  signal: AbortSignal, selection: RankingSelection, previous?: ContributionPage): Promise<ContributionPage> {
  const width = view.run_calendar?.weeks_per_year ?? view.state?.week.calendar.weeks_per_year
  const params = new URLSearchParams({offset:String(offset), player_id:selection.playerId})
  if (selection.ordinal !== undefined) params.set('ordinal',String(selection.ordinal))
  const {value} = await managedRequestWithHeaders(path(view,row,'ranking') + '?' + params, undefined, signal)
  const page = validatePage(value,view,row,offset)
  if (!record(value) || value.schema_version !== 'gen2_managed_saved_ranking_contributions.v1'
    || !visibleAt(selection.season, selection.week, row)
    || value.player_id !== selection.playerId || value.rank !== selection.rank || value.points !== selection.points
    || value.ranking_fingerprint !== selection.fingerprint || !int(value.disciplinary_zero_count)
    || !record(value.ranking_week) || value.ranking_week.season_index !== selection.season || value.ranking_week.week !== selection.week
    || !page.rows.every(r => string(r.edition_id) && int(r.qualification_points) && int(r.main_points)
      && record(r.completed_week) && (width === undefined || (int(r.completed_week.week,1) && r.completed_week.week <= width))
      && visibleAt(r.completed_week.season_index, r.completed_week.week,
        {season_index:selection.season, week:selection.week}, false))
    || (previous && (previous.total !== page.total || previous.zeros !== value.disciplinary_zero_count))
    || (offset !== 0 && !previous?.visited.has(offset) && previous?.next !== offset)) {
    throw new Error('Invalid Saved ranking points breakdown')
  }
  const signature = JSON.stringify(page.rows.map(r => {
    const week = r.completed_week as SavedWeek
    return [r.edition_id,week.season_index,week.week,r.qualification_points,r.main_points]
  }))
  if (previous?.visited.has(offset)) {
    if (previous.visited.get(offset) !== signature) throw new Error('Changed Saved ranking points breakdown')
    return {...previous,...page}
  }
  const editions = new Set(previous?.editions)
  let sum = previous?.sum ?? 0
  for (const r of page.rows) {
    const id = String(r.edition_id)
    if (editions.has(id)) throw new Error('Duplicate edition in Saved ranking points breakdown')
    editions.add(id)
    sum += Number(r.qualification_points) + Number(r.main_points)
  }
  if (sum > selection.points || (page.next === null && sum !== selection.points)) {
    throw new Error('Invalid Saved ranking points breakdown')
  }
  return {...page, zeros:value.disciplinary_zero_count, visited:new Map(previous?.visited).set(offset,signature), editions, sum}
}

export const MATCH_DETAILS_LIMIT = 8
export const MATCH_RALLIES_LIMIT = 50

export type SavedMatchDetail = {
  match_id: string; season_index: number; week: number
  player_a_id: string; player_b_id: string; winner_player_id: string
  sets_a: number; sets_b: number; termination_reason: string
  games: {number: number; points_a: number; points_b: number; ended_by_retirement: boolean}[]
  rally_offset: number; next_rally_offset: number | null; rally_count: number
  rallies: {index: number; set: number; winner_player_id: string | null; points_a: number; points_b: number;
    call: string; event_hash: string}[]
}

function matchDetail(value: unknown, matchId: string, offset: number): value is SavedMatchDetail {
  if (!record(value) || value.match_id !== matchId || !int(value.season_index) || !int(value.week,1)
    || !string(value.player_a_id) || !string(value.player_b_id) || value.player_a_id === value.player_b_id
    || !string(value.winner_player_id) || ![value.player_a_id,value.player_b_id].includes(value.winner_player_id)
    || !int(value.sets_a) || !int(value.sets_b) || !string(value.termination_reason) || value.rally_offset !== offset
    || !Array.isArray(value.games) || !value.games.every((game,i) => record(game)
      && game.number === i+1 && int(game.points_a) && int(game.points_b) && typeof game.ended_by_retirement === 'boolean')
    || !int(value.rally_count,1) || !int(offset) || offset >= value.rally_count || !Array.isArray(value.rallies)
    || value.rallies.length !== Math.min(MATCH_RALLIES_LIMIT,value.rally_count - offset)
    || value.next_rally_offset !== (offset + value.rallies.length < value.rally_count ? offset + value.rallies.length : null)) {
    return false
  }
  return value.rallies.every((event,i) => record(event) && event.index === offset+i+1 && int(event.set,1)
    && (event.winner_player_id === null || event.winner_player_id === value.player_a_id || event.winner_player_id === value.player_b_id)
    && int(event.points_a) && int(event.points_b) && string(event.call) && digest(event.event_hash))
}

export async function inspectSavedMatchDetails(view: TourView, row: SavedSportRevision, ids: string[],
  signal: AbortSignal, offset=0): Promise<SavedMatchDetail[]> {
  if (ids.length < 1 || ids.length > MATCH_DETAILS_LIMIT || new Set(ids).size !== ids.length || (offset && ids.length !== 1)) {
    throw new Error('Invalid Saved match selection')
  }
  const params = new URLSearchParams()
  ids.forEach(id => params.append('match_id', id))
  if (offset > 0) params.set('rally_offset',String(offset))
  const {value} = await managedRequestWithHeaders(path(view,row,'match-details') + '?' + params, undefined, signal)
  if (!record(value) || value.schema_version !== 'gen2_managed_saved_match_details.v1' || value.run_id !== view.run_id
    || value.branch_id !== view.branch_id || value.revision_id !== row.revision_id || value.root !== row.root
    || !Array.isArray(value.matches) || value.matches.length !== ids.length
    || !value.matches.every((match,i) => matchDetail(match,ids[i],offset)
      && visibleAt(match.season_index, match.week, row))) {
    throw new Error('Invalid Saved match detail')
  }
  return value.matches as SavedMatchDetail[]
}
