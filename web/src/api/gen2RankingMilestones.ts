import {digest, record} from './gen2Managed'
import type {SportPage} from './gen2SavedSport'

type Position = {ordinal:number; season_index:number; week:number}
export type RankingCoverage = {as_of:Position; first_publication:Position|null; last_publication:Position|null;
  publication_count:number; top_rank_threshold:number}
const int = (value:unknown,min=0): value is number =>
  typeof value === 'number' && Number.isSafeInteger(value) && value >= min
const position = (r:unknown): r is Position & Record<string,unknown> =>
  record(r) && int(r.ordinal) && int(r.season_index) && int(r.week,1)

export const rankingMilestoneRow = (r:Record<string,unknown>) => position(r)
  && typeof r.player_id === 'string' && r.player_id.length > 0 && digest(r.fingerprint)
  && int(r.rank,1) && int(r.points) && typeof r.first_top_rank === 'boolean'
  && (r.event === 'first_recorded_rank' || r.event === 'new_recorded_best')

function topRankFlag(row:Record<string,unknown>,earlier:Record<string,unknown>|undefined,threshold:number) {
  if (Number(row.rank) > threshold) return row.first_top_rank === false
  if (row.event === 'first_recorded_rank') return row.first_top_rank === true
  return earlier === undefined || row.first_top_rank === (Number(earlier.rank) > threshold)
}

function milestonesOrdered(page:SportPage,playerId:string|undefined,threshold:number) {
  return page.rows.every((r,i) => r.player_id === playerId
    && (r.event === 'first_recorded_rank') === (page.offset+i === page.total-1)
    && topRankFlag(r,page.rows[i+1],threshold)
    && (i === 0 || (Number(r.ordinal) < Number(page.rows[i-1].ordinal)
      && Number(r.rank) > Number(page.rows[i-1].rank))))
}

function adjacentPages(page:SportPage, prior:SportPage, coverage:RankingCoverage) {
  const other = prior.rankingCoverage
  if (!other || other.publication_count !== coverage.publication_count || page.total !== prior.total
    || other.top_rank_threshold !== coverage.top_rank_threshold || other.as_of.ordinal !== coverage.as_of.ordinal
    || other.first_publication?.ordinal !== coverage.first_publication?.ordinal
    || other.last_publication?.ordinal !== coverage.last_publication?.ordinal) return false
  const [newer,older] = page.offset < prior.offset ? [page,prior] : [prior,page]
  const last = newer.rows[newer.rows.length-1], first = older.rows[0]
  return newer.next === older.offset && !!last && !!first && Number(last.ordinal) > Number(first.ordinal)
    && Number(last.rank) < Number(first.rank) && topRankFlag(last,first,coverage.top_rank_threshold)
}

export function checkRankingMilestones(value:unknown,page:SportPage,playerId?:string,previous?:SportPage): value is RankingCoverage {
  if (!record(value) || !position(value.as_of) || !int(value.publication_count)
    || !int(value.top_rank_threshold,1) || page.total > value.publication_count) return false
  if (page.offset && !previous) return false
  if (value.publication_count === 0) return !previous && value.first_publication === null && value.last_publication === null
  if (!position(value.first_publication) || !position(value.last_publication)) return false
  const first = value.first_publication.ordinal, last = value.last_publication.ordinal
  return first <= last && last <= value.as_of.ordinal && value.publication_count <= last-first+1
    && (value.publication_count === 1) === (first === last)
    && page.rows.every(r => Number(r.ordinal) >= first && Number(r.ordinal) <= last)
    && (!previous || adjacentPages(page,previous,value as RankingCoverage))
    && milestonesOrdered(page,playerId,value.top_rank_threshold)
    && page.rows.filter(r => r.first_top_rank).length <= 1
}
