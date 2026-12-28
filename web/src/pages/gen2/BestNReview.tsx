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
  const valueChangesPolicy = Number.isSafeInteger(best_n) && best_n > 0 && best_n !== current.data.current_best_n
  if (!valueChangesPolicy) throw Error('Invalid Best N review')
  const target = requireBestNBoundary(current, transition)
  return {
    expected_revision: current.saved_head_revision_id, season_index: target.season_index, week: target.week, best_n,
    transition: {command: transition.command, expected_preview_fingerprint: transition.preview_fingerprint},
  }
}

function requireBestNBoundary(current: Active, transition: Preview) {
  const target = requireBestNTransitionWeek(current, transition)
  const {command} = transition
  const advancesOneWeek = sameJson(target, tourWeekOffset(current.data.week, 1))
  const ordinaryTransition = command.edition_id === null && sameJson(command.data, {})
  const matchesPreview = validDigest(transition.preview_fingerprint)
  if ([advancesOneWeek, ordinaryTransition, matchesPreview].some(valid => !valid)) {
    throw Error('Invalid Best N publication boundary')
  }
  requireCurrentTransition(command, current)
  return target
}

function requireBestNTransitionWeek(current: Active, transition: Preview) {
  const target = transition.impact.target_week
  const {command} = transition
  if (!target || !current.data.saved) throw Error('Invalid Best N review')
  const expectedAction = target.week === 1 ? 'season-transition' : 'transition'
  if (command.action !== expectedAction) throw Error('Invalid Best N review')
  return target
}

function matchesScalars(pairs: ReadonlyArray<readonly [unknown, unknown]>): boolean {
  return pairs.every(([actual, expected]) => actual === expected)
}

function requireCurrentTransition(command: Preview['command'], current: Active) {
  if (!matchesScalars([
    [command.expected_saved_head, current.saved_head_revision_id],
    [command.expected_checkpoint_fingerprint, current.checkpoint_fingerprint],
    [command.expected_tour_fingerprint, current.tour_fingerprint],
  ])) throw Error('Stale Best N transition')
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
  const validBaseline = validDigest(projection?.baseline_fingerprint)
    && projection.baseline_fingerprint === transition.impact.ranking_fingerprint
  if (!validBaseline || !validDigest(projection.proposed_fingerprint)) {
    throw Error('Unexpected Best N projection')
  }
  requireProjectedRoster(projection)
}

function requireProjectedRoster(projection: Report['projection']) {
  const {changes: rows, roster_size: size} = projection
  if (!Array.isArray(rows) || !Number.isSafeInteger(size) || rows.length > size) {
    throw Error('Unexpected Best N projection')
  }
  if (rows.some(row => !validDelta(row, size)) || !uniqueRosterKeys(rows)) {
    throw Error('Unexpected Best N roster')
  }
}

function uniqueRosterKeys(rows: Delta[]): boolean {
  const keys = ['player_id', 'prior_rank', 'proposed_rank'] as const
  return keys.every(key => new Set(rows.map(row => row[key])).size === rows.length)
}

function requireImpact(report: Report, request: ReturnType<typeof reviewRequest>, current: Active) {
  const reviewedKind = matchesScalars([
    [report.schema, 'ordinary-ranking-impact.v2'], [report.review_only, true],
    [report.player_positions_projected, true],
  ])
  const samePolicy = sameJson(report.request, request) && report.previous?.best_n === current.data.current_best_n
  const hasLists = Array.isArray(report.warnings) && Array.isArray(report.entry_references)
  const checks = [reviewedKind, validDigest(report.review_fingerprint), samePolicy, hasLists]
  if (!checks.every(Boolean)) {
    throw Error('Unexpected Best N impact')
  }
}

function requireAmendment(event: Amendment, scope: {
  report: Report; id: string; decidedWeek: Active['data']['week']; effectiveWeek: Preview['impact']['target_week']
}) {
  const {report, id, decidedWeek, effectiveWeek} = scope
  const matchesReview = matchesScalars([
    [event.command_id, id], [event.review_fingerprint, report.review_fingerprint],
    [event.proposed_fingerprint, report.projection.proposed_fingerprint],
    [event.ranking?.best_n, report.request.best_n],
  ])
  const matchesWeeks = sameJson(event.decided_week, decidedWeek) && sameJson(event.effective_week, effectiveWeek)
  if (!matchesReview || !matchesWeeks) {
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
  requireAmendment(amendment, {
    report, id: command.command_id, decidedWeek: current.data.week, effectiveWeek: transition.impact.target_week,
  })
  return {preview: checked, report}
}

const warningMessages = new Map([
  ['MID_SEASON_CHANGE', {cs: 'Pravidlo se mění během sezóny.', en: 'The rule changes during the season.'}],
  ['OUTSIDE_RECOMMENDED_BEST_N', {cs: 'Hodnota je mimo doporučené rozmezí 10 až 18.',
    en: 'Outside the recommended range of 10 to 18.'}],
])

const reviewText = {
  cs: {
    publications: 'Počet dotčených publikací', changes: 'Změny v příštím žebříčku',
    player: 'Hráč', rank: 'Pořadí', points: 'Body', entries: 'Dotčené přihlášky a nasazení',
    next: 'Po potvrzení změnu uložte. Potom znovu zkontrolujte přechod do dalšího týdne.',
  },
  en: {
    publications: 'Publications in scope', changes: 'Changes in the next ranking',
    player: 'Player', rank: 'Rank', points: 'Points', entries: 'Affected Entry and seeding references',
    next: 'Save the confirmed change, then review the transition again.',
  },
}

export function BestNReview({report, cs, current}: {report: Report; cs: boolean; current: Active}) {
  const {request, previous, projection} = report
  const locale = cs ? 'cs' : 'en'
  const text = reviewText[locale]
  const names = new Map(current.data.players.map(p => [p.player_id, p.name]))
  return <section data-testid="best-n-impact">
    <h3>Best N · {previous.best_n} → {request.best_n} · S{request.season_index+1} W{request.week}</h3>
    <p>{text.publications} · {report.publications_in_scope}</p>
    {report.warnings.map(code => <p role="alert" key={code}>{warningMessages.get(code)?.[locale] ?? code}</p>)}
    <p>{text.changes} · {projection.changes.length} / {projection.roster_size}</p>
    {!!projection.changes.length && <table><thead><tr>
      <th>{text.player}</th><th>{text.rank}</th><th>{text.points}</th>
    </tr></thead><tbody>{projection.changes.map(row => <tr key={row.player_id}>
      <td>{names.get(row.player_id) ?? row.player_id}</td>
      <td>{row.prior_rank} → {row.proposed_rank}</td><td>{row.prior_points} → {row.proposed_points}</td>
    </tr>)}</tbody></table>}
    {!!report.entry_references.length && <details>
      <summary>{text.entries} · {report.entry_references.length}</summary>
      <ul>{report.entry_references.map((r,i) => <li key={i}>{r.edition_id} {r.role} {r.also_used_for_lucky_losers && '· Lucky Losers'}</li>)}</ul>
    </details>}
    <p>{text.next}</p>
  </section>
}
