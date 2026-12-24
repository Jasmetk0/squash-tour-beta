import type {TourView} from './calendarTour'
import {managedBranchApi, managedRequestWithHeaders, record} from './gen2Managed'

/** Entry lists of Editions from earlier weeks. The career view only counts them. */
export type EntryListRow = {edition_id:string; name:string; season_index:number; week:number;
  main:number; qualification:number; draw_outcome:null|'drawn'|'insufficient_applications'}
export type EntryListPage = {editions:EntryListRow[]; offset:number; total:number; next:string|null}
export type EntryApplicant = {player_id:string; display_name:string|null; origin:'main'|'qualification';
  status:'provisional'|'confirmed'}
export type EntryApplicantPage = {edition:EntryListRow; applications:EntryApplicant[]; offset:number; total:number; next:number|null}

export const ENTRY_EDITIONS_LIMIT = 20
export const ENTRY_APPLICANTS_LIMIT = 100

const int = (value:unknown, min = 0):value is number => typeof value === 'number' && Number.isSafeInteger(value) && value >= min
const text = (value:unknown):value is string => typeof value === 'string' && value.length > 0
const invalid = () => new Error('Entry lists do not match the current Saved revision')

function editionRow(value:unknown):EntryListRow {
  if (!record(value) || !text(value.edition_id) || !text(value.name) || !int(value.season_index) || !int(value.week,1)
    || !int(value.main) || !int(value.qualification) || (value.draw_outcome !== null && value.draw_outcome !== 'drawn'
      && value.draw_outcome !== 'insufficient_applications')) throw invalid()
  return {edition_id:value.edition_id,name:value.name,season_index:value.season_index,week:value.week,
    main:value.main,qualification:value.qualification,draw_outcome:value.draw_outcome}
}

async function read(view:TourView, leaf:string, params:URLSearchParams, schema:string, signal:AbortSignal) {
  params.set('expected_revision_id',view.saved_head_revision_id)
  const {value} = await managedRequestWithHeaders(managedBranchApi(view.run_id,view.branch_id)
    + '/calendar-tour/entry-lists' + leaf + '?' + params, undefined, signal)
  if (!record(value) || value.schema_version !== schema || value.run_id !== view.run_id || value.branch_id !== view.branch_id
    || value.saved_head_revision_id !== view.saved_head_revision_id || !int(value.total_count) || !int(value.offset)) throw invalid()
  return {value,total:value.total_count,offset:value.offset}
}

export async function inspectPastEntryLists(view:TourView, season:number|null, before:string|null, signal:AbortSignal):Promise<EntryListPage> {
  const params = new URLSearchParams({limit:String(ENTRY_EDITIONS_LIMIT)})
  if (season !== null) params.set('season_index',String(season))
  if (before !== null) params.set('before_edition_id',before)
  const {value,total,offset} = await read(view,'',params,'gen2_entry_lists.v1',signal)
  if (value.season_index !== season || !Array.isArray(value.editions) || (before === null) !== (offset === 0)) throw invalid()
  const editions = value.editions.map(editionRow)
  const end = offset + editions.length
  if (editions.length !== Math.min(ENTRY_EDITIONS_LIMIT,total - offset) || editions.some(row => (season !== null && row.season_index !== season) || row.draw_outcome === null)
    || new Set(editions.map(row => row.edition_id)).size !== editions.length
    || value.next_before_edition_id !== (end < total ? editions[editions.length - 1]?.edition_id : null)) throw invalid()
  return {editions,offset,total,next:end < total ? editions[editions.length - 1].edition_id : null}
}

export async function inspectEntryApplicants(view:TourView, edition:EntryListRow, start:number, signal:AbortSignal):Promise<EntryApplicantPage> {
  const params = new URLSearchParams({offset:String(start),limit:String(ENTRY_APPLICANTS_LIMIT)})
  const {value,total,offset} = await read(view,'/' + encodeURIComponent(edition.edition_id),params,'gen2_entry_list.v1',signal)
  const shown = editionRow(value.edition)
  if (offset !== start || !Array.isArray(value.applications) || shown.main + shown.qualification !== total
    || (Object.keys(edition) as (keyof EntryListRow)[]).some(field => shown[field] !== edition[field])) throw invalid()
  const applications = value.applications.map((row):EntryApplicant => {
    if (!record(row) || !text(row.player_id) || (row.display_name !== null && !text(row.display_name))
      || (row.origin !== 'main' && row.origin !== 'qualification') || (row.status !== 'provisional' && row.status !== 'confirmed')) throw invalid()
    return {player_id:row.player_id,display_name:row.display_name,origin:row.origin,status:row.status}
  })
  const end = offset + applications.length
  if (applications.length !== Math.min(ENTRY_APPLICANTS_LIMIT,total - offset)
    || new Set(applications.map(row => row.player_id)).size !== applications.length
    || value.next_offset !== (end < total ? end : null)) throw invalid()
  return {edition:shown,applications,offset,total,next:end < total ? end : null}
}
