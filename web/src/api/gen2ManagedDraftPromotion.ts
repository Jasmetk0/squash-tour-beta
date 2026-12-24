import type {TourCommand, TourPreview, TourWeek} from './calendarTour'
import {record} from './gen2Managed'

export const draftPromotionStates = [
  'source_available','draft_needs_correction','save_draft_before_review','ready_to_schedule',
  'schedule_pending_save','scheduled','announced','ready_for_entry','entered',
] as const
export type DraftPromotionState = typeof draftPromotionStates[number]
const known = new Set<string>(draftPromotionStates)
const id = /^synthetic-[a-z0-9][a-z0-9-]{0,62}$/

export function isDraftPromotionState(value: unknown): value is DraftPromotionState {
  return typeof value === 'string' && known.has(value)
}

export function inspectManagedDraftPromotionStatus(view: unknown):
{edition_id: string; state: Exclude<DraftPromotionState,'source_available'>} | null {
  if (!record(view) || view.draft_promotion === undefined || view.draft_promotion === null) return null
  const p = view.draft_promotion
  if (!record(p) || typeof p.edition_id !== 'string' || !id.test(p.edition_id)
    || !isDraftPromotionState(p.state) || p.state === 'source_available') throw Error('Invalid Gen II Edition Draft status')
  return {edition_id:p.edition_id,state:p.state}
}

export type ExactDraftSource = {
  edition_id: string; name: string; week: TourWeek; announcement_week: TourWeek; source_package_id: string
}
export type ManagedDraftPromotion<Draft> = {
  state: DraftPromotionState; source_fingerprint: string; draft_digest: string | null;
  draft: Draft & ExactDraftSource; entry_count: number;
}
export function lockPromotedDraft(state: DraftPromotionState): boolean {
  return state === 'schedule_pending_save' || state === 'scheduled' || state === 'announced'
    || state === 'ready_for_entry' || state === 'entered'
}

// The server owns this versioned admission command and its resulting state.
// The client only repeats exact reviewed identifiers and verifies the returned schedule.
export function draftScheduleCommand<Draft>(source: ManagedDraftPromotion<Draft>, position: {
  saved_head_revision_id: string; checkpoint_fingerprint: string | null; tour_fingerprint: string | null;
}, commandId: string): TourCommand {
  if (source.state !== 'ready_to_schedule' || !source.draft_digest
    || !position.checkpoint_fingerprint || !position.tour_fingerprint) throw Error('A complete Saved Draft is required')
  return {
    action:'create-edition',edition_id:null,command_id:commandId,seed:231,operator_label:'Admin',
    audit_reason:'Explicitly reviewed Schedule for a Saved synthetic Edition Draft',
    expected_saved_head:position.saved_head_revision_id,
    expected_checkpoint_fingerprint:position.checkpoint_fingerprint,
    expected_tour_fingerprint:position.tour_fingerprint,
    data:{schema_version:'native_edition_draft_promotion.v1',edition_id:source.draft.edition_id,
      expected_draft_digest:source.draft_digest,source_fingerprint:source.source_fingerprint},
  }
}
function exactWeek(actual: unknown, expected: TourWeek): boolean {
  if (!record(actual) || !record(actual.calendar)) return false
  const clock = actual.calendar
  return actual.season_index === expected.season_index && actual.week === expected.week
    && Object.keys(expected.calendar).every(key => clock[key] === expected.calendar[key as keyof TourWeek['calendar']])
}
export function verifyDraftSchedule<Draft>(review: TourPreview, source: ManagedDraftPromotion<Draft>): void {
  const impact: unknown = review.impact
  if (!record(impact) || impact.scheduled_edition_id !== source.draft.edition_id
    || impact.scheduled_source_fingerprint !== source.source_fingerprint
    || !exactWeek(impact.scheduled_announcement_week,source.draft.announcement_week)
    || !exactWeek(impact.scheduled_play_week,source.draft.week)
    || impact.entries_open !== false || impact.draw_created !== false || impact.manual_save_required !== true) {
    throw Error('Schedule preview does not match the reviewed synthetic source and dates')
  }
}
