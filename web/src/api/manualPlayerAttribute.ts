import { newCommandId } from '../admin/branchSimulation'
import { executeCalendarTour, inspectCalendarTourPlayer, previewCalendarTour } from './client'
import { validateTourPreview, type TourCommand, type TourWeek } from './calendarTour'

export type AttributeEditScope = {
  runId: string
  branchId: string
  savedHead: string
  playerId: string
}

type Impact = {
  schema_version: 'native_player_attribute_set.v1'
  origin: 'Manual'
  effective_week: TourWeek
  player_id: string
  attribute: string
  value_before: number
  value_after: number
  ovr_before: number
  ovr_after: number
}

export type AttributeInput = { name: string; value: number; before: number; operator: string; reason: string }

export type AttributeReview = {
  command: TourCommand
  fingerprint: string
  impact: Impact
}

export type AttributeEditBasis = Awaited<ReturnType<typeof readAttributeEditBasis>>

const fingerprint = /^[0-9a-f]{64}$/

function validAttribute(value: unknown): value is number {
  return typeof value === 'number' && Number.isInteger(value) && value >= 0 && value <= 200
}

export async function readAttributeEditBasis(scope: AttributeEditScope, signal?: AbortSignal) {
  const { runId, branchId, savedHead, playerId } = scope
  const player = await inspectCalendarTourPlayer(runId, branchId, playerId, { signal, includeAttributeEdit: true })
  if (player.run_id !== runId || player.branch_id !== branchId ||
      player.saved_head_revision_id !== savedHead || player.record?.player_id !== playerId) {
    throw Error('Working player source changed. Refresh the selected Branch and try again.')
  }
  const policy = player.manual_attribute_edit
  if (!policy) return { status: 'unsupported' } as const
  if (policy.sporting_started === true) return { status: 'started' } as const
  if (policy.sporting_started !== false || !fingerprint.test(policy.tour_fingerprint) ||
      !fingerprint.test(player.checkpoint_fingerprint) || !Array.isArray(player.record.attributes) ||
      !player.record.attributes.length ||
      !player.record.attributes.every(pair => Array.isArray(pair) &&
        typeof pair[0] === 'string' && validAttribute(pair[1]))) {
    throw Error('The Working attribute source is invalid.')
  }
  return {
    status: 'ready',
    attributes: player.record.attributes,
    checkpoint: player.checkpoint_fingerprint,
    tour: policy.tour_fingerprint,
  } as const
}

export async function reviewAttribute(
  scope: AttributeEditScope, basis: Extract<AttributeEditBasis, { status: 'ready' }>, input: AttributeInput,
): Promise<AttributeReview> {
  const { runId, branchId, savedHead, playerId } = scope
  const { name, value, before, operator, reason } = input
  const command: TourCommand = {
    action: 'set-player-attribute',
    command_id: newCommandId(),
    expected_saved_head: savedHead,
    expected_checkpoint_fingerprint: basis.checkpoint,
    expected_tour_fingerprint: basis.tour,
    edition_id: null,
    seed: 1,
    operator_label: operator,
    audit_reason: reason,
    data: { player_id: playerId, attribute: name, value },
  }
  const preview = validateTourPreview(await previewCalendarTour(runId, branchId, command), command, runId, branchId)
  const impact = preview.impact as unknown as Impact | undefined
  if (impact?.schema_version !== 'native_player_attribute_set.v1' || impact.origin !== 'Manual' ||
      impact.player_id !== playerId || impact.attribute !== name ||
      impact.value_before !== before || impact.value_after !== value ||
      !validAttribute(impact.ovr_before) || !validAttribute(impact.ovr_after) ||
      !Number.isSafeInteger(impact.effective_week?.season_index) || !Number.isSafeInteger(impact.effective_week?.week) ||
      !impact.effective_week.calendar) {
    throw Error('The attribute preview does not match the reviewed change.')
  }
  return { command, impact, fingerprint: preview.preview_fingerprint }
}

function sameImpact(actual: Partial<Impact>, expected: Impact): boolean {
  const { effective_week: week, ...attributes } = expected
  const actualWeek = actual.effective_week
  return actualWeek?.season_index === week.season_index && actualWeek.week === week.week &&
    Object.entries(week.calendar).every(([key, value]) => actualWeek.calendar?.[key as keyof TourWeek['calendar']] === value) &&
    Object.entries(attributes).every(([key, value]) => actual[key as keyof Impact] === value)
}

export async function confirmAttribute(scope: AttributeEditScope, review: AttributeReview) {
  const result = await executeCalendarTour(scope.runId, scope.branchId, review.command, review.fingerprint) as {
    command_id?: string
    action?: string
    manual_save_required?: boolean
    impact?: Partial<Impact>
  } | null
  if (result?.command_id !== review.command.command_id || result.action !== review.command.action ||
      result.manual_save_required !== true || !result.impact || !sameImpact(result.impact, review.impact)) {
    throw Error('The command receipt does not match the reviewed change.')
  }
}
