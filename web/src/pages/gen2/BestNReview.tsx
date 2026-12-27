import { tourWeekOffset } from '../../api/nativeTourCalendar'
import { newCommandId } from '../../admin/branchSimulation'
import { checkScope, post, preview, sameJson, type Active, type Preview, type Scope } from './api'

type Delta = {
  player_id: string
  prior_rank: number
  proposed_rank: number
  prior_points: number
  proposed_points: number
}
type Report = {
  schema: string
  run_id: string
  branch_id: string
  review_fingerprint: string
  request: { season_index: number; week: number; best_n: number; expected_revision: string }
  previous: { best_n: number }
  warnings: string[]
  publications_in_scope: number
  entry_references: { edition_id: string; role?: string; also_used_for_lucky_losers?: boolean }[]
  review_only: boolean
  player_positions_projected: boolean
  projection: { roster_size: number; changes: Delta[]; baseline_fingerprint: string; proposed_fingerprint: string }
}
export type ReviewedPolicy = { preview: Preview; report: Report }

type Amendment = {
  command_id: string
  review_fingerprint: string
  proposed_fingerprint: string
  ranking: {best_n: number}
  decided_week: Active['data']['week']
  effective_week: Active['data']['week']
}

function reviewRequest(current: Active, transition: Preview, best_n: number) {
  const target = transition.impact.target_week
  const {command} = transition
  if (!target || !current.data.saved || !Number.isSafeInteger(best_n) || best_n < 1
    || best_n === current.data.current_best_n || command.action !== (target.week === 1 ? 'season-transition' : 'transition')) {
    throw Error('Invalid Best N review')
  }
  if (!sameJson(target, tourWeekOffset(current.data.week, 1)) || command.edition_id !== null
    || !sameJson(command.data, {}) || !validDigest(transition.preview_fingerprint)) {
    throw Error('Invalid Best N publication boundary')
  }
  if (command.expected_saved_head !== current.saved_head_revision_id
    || command.expected_checkpoint_fingerprint !== current.checkpoint_fingerprint
    || command.expected_tour_fingerprint !== current.tour_fingerprint) {
    throw Error('Stale Best N transition')
  }
  return {
    expected_revision: current.saved_head_revision_id, season_index: target.season_index, week: target.week, best_n,
    transition: {command, expected_preview_fingerprint: transition.preview_fingerprint},
  }
}

function validDigest(value: unknown): boolean {
  return typeof value === 'string' && /^[a-f0-9]{64}$/.test(value)
}

function validDelta(row: Delta, size: number) {
  return typeof row?.player_id === 'string' && row.player_id.length > 0
    && [row.prior_rank, row.proposed_rank].every(rank => Number.isSafeInteger(rank) && rank >= 1 && rank <= size)
    && [row.prior_points, row.proposed_points].every(points => Number.isSafeInteger(points) && points >= 0)
}

function requireProjection(report: Report, transition: Preview) {
  const projection = report.projection
  if (!validDigest(projection?.baseline_fingerprint)
    || projection.baseline_fingerprint !== transition.impact.ranking_fingerprint
    || !validDigest(projection.proposed_fingerprint) || !Array.isArray(projection.changes)
    || !Number.isSafeInteger(projection.roster_size) || projection.changes.length > projection.roster_size) {
    throw Error('Unexpected Best N projection')
  }
  const rows = projection.changes
  if (rows.some(row => !validDelta(row, projection.roster_size))
    || new Set(rows.map(row => row.player_id)).size !== rows.length
    || new Set(rows.map(row => row.prior_rank)).size !== rows.length
    || new Set(rows.map(row => row.proposed_rank)).size !== rows.length) {
    throw Error('Unexpected Best N roster')
  }
}

function requireImpact(report: Report, request: ReturnType<typeof reviewRequest>, current: Active) {
  if (report.schema !== 'ordinary-ranking-impact.v2' || !validDigest(report.review_fingerprint)
    || report.review_only !== true || report.player_positions_projected !== true
    || !sameJson(report.request, request) || report.previous.best_n !== current.data.current_best_n
    || !Array.isArray(report.warnings) || !Array.isArray(report.entry_references)) {
    throw Error('Unexpected Best N impact')
  }
}

function requireAmendment(event: Amendment, report: Report, current: Active, transition: Preview, id: string) {
  if (event.command_id !== id || event.review_fingerprint !== report.review_fingerprint
    || event.proposed_fingerprint !== report.projection.proposed_fingerprint
    || event.ranking.best_n !== report.request.best_n
    || !sameJson(event.decided_week, current.data.week)
    || !sameJson(event.effective_week, transition.impact.target_week)) {
    throw Error('Best N amendment does not match the reviewed change')
  }
}

export async function reviewBestN(scope: Scope, current: Active, transition: Preview,
  best_n: number, signal: AbortSignal): Promise<ReviewedPolicy> {
  checkScope(current, scope)
  checkScope(transition, scope)
  const review = reviewRequest(current, transition, best_n)
  const impact: Report = await post(scope, current, 'ranking-policy/impact', review, signal)
  signal.throwIfAborted()
  checkScope(impact, scope)
  requireImpact(impact, review, current)
  requireProjection(impact, transition)
  const command = {...transition.command, action: 'policy' as const, command_id: newCommandId(),
    data: {schema_version: 'native_best_n_change.v1', review, review_fingerprint: impact.review_fingerprint}}
  const checked = await preview(scope, current, command, signal)
  signal.throwIfAborted()
  const {review: report, amendment} = checked.impact as unknown as {review: Report; amendment: Amendment}
  if (!sameJson(report, impact)) throw Error('Best N confirmation does not match the reviewed change')
  requireAmendment(amendment, report, current, transition, command.command_id)
  return {preview: checked, report}
}

export function BestNReview({report, cs, current}: {report: Report; cs: boolean; current: Active}) {
  const {request, previous, projection} = report
  const names = new Map(current.data.players.map(p => [p.player_id, p.name]))
  return <section data-testid="best-n-impact">
    <h3>Best N · {previous.best_n} → {request.best_n} · S{request.season_index+1} W{request.week}</h3>
    <p>{cs ? 'Počet dotčených publikací' : 'Publications in scope'} · {report.publications_in_scope}</p>
    {report.warnings.map(code => <p role="alert" key={code}>{code === 'MID_SEASON_CHANGE'
      ? (cs ? 'Pravidlo se mění během sezóny.' : 'The rule changes during the season.')
      : code === 'OUTSIDE_RECOMMENDED_BEST_N'
        ? (cs ? 'Hodnota je mimo doporučené rozmezí 10 až 18.' : 'Outside the recommended range of 10 to 18.')
        : code}</p>)}
    <p>{cs ? 'Změny v příštím žebříčku' : 'Changes in the next ranking'} · {projection.changes.length} / {projection.roster_size}</p>
    {!!projection.changes.length && <table><thead><tr>
      <th>{cs ? 'Hráč' : 'Player'}</th><th>{cs ? 'Pořadí' : 'Rank'}</th><th>{cs ? 'Body' : 'Points'}</th>
    </tr></thead><tbody>{projection.changes.map(row => <tr key={row.player_id}>
      <td>{names.get(row.player_id) ?? row.player_id}</td>
      <td>{row.prior_rank} → {row.proposed_rank}</td><td>{row.prior_points} → {row.proposed_points}</td>
    </tr>)}</tbody></table>}
    {!!report.entry_references.length && <details>
      <summary>{cs ? 'Dotčené přihlášky a nasazení' : 'Affected Entry and seeding references'} · {report.entry_references.length}</summary>
      <ul>{report.entry_references.map((r,i) => <li key={i}>{r.edition_id} {r.role} {r.also_used_for_lucky_losers && '· Lucky Losers'}</li>)}</ul>
    </details>}
    <p>{cs ? 'Po potvrzení změnu uložte. Potom znovu zkontrolujte přechod do dalšího týdne.'
      : 'Save the confirmed change, then review the transition again.'}</p>
  </section>
}
