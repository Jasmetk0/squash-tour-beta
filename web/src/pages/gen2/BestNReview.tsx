import { newCommandId } from '../../admin/branchSimulation'
import { post, preview, type Active, type Preview, type Scope } from './api'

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
  projection: { roster_size: number; changes: Delta[]; proposed_fingerprint: string }
}
export type ReviewedPolicy = { preview: Preview; report: Report }

export async function reviewBestN(scope: Scope, current: Active, transition: Preview,
  best_n: number, signal: AbortSignal): Promise<ReviewedPolicy> {
  const target = transition.impact.target_week
  if (!target || !Number.isSafeInteger(best_n) || best_n < 1 || best_n === current.data.current_best_n ||
      !['transition','season-transition'].includes(transition.command.action)) throw Error('Invalid Best N review')
  const review = {
    expected_revision: current.saved_head_revision_id, season_index: target.season_index, week: target.week, best_n,
    transition: {command: transition.command, expected_preview_fingerprint: transition.preview_fingerprint},
  }
  const impact: Report = await post(scope, current, 'ranking-policy/impact', review, signal)
  if (impact.schema !== 'ordinary-ranking-impact.v2' || impact.run_id !== scope.runId ||
      impact.branch_id !== scope.branchId || !/^[a-f0-9]{64}$/.test(impact.review_fingerprint))
    throw Error('Unexpected Best N impact')
  const command = {...transition.command, action: 'policy' as const, command_id: newCommandId(),
    data: {schema_version: 'native_best_n_change.v1', review, review_fingerprint: impact.review_fingerprint}}
  const checked = await preview(scope, current, command, signal)
  const {review: report, amendment} = checked.impact as unknown as {
    review: Report; amendment: {proposed_fingerprint: string; ranking: {best_n: number}}
  }
  if (report.review_fingerprint !== impact.review_fingerprint ||
      report.run_id !== scope.runId || report.branch_id !== scope.branchId ||
      report.request.expected_revision !== current.saved_head_revision_id ||
      report.request.season_index !== target.season_index || report.request.week !== target.week ||
      report.request.best_n !== best_n || amendment.ranking.best_n !== best_n ||
      report.previous.best_n !== current.data.current_best_n ||
      !/^[a-f0-9]{64}$/.test(report.projection.proposed_fingerprint) ||
      report.projection.proposed_fingerprint !== amendment.proposed_fingerprint ||
      !Array.isArray(report.projection.changes) || !Array.isArray(report.warnings) ||
      !Array.isArray(report.entry_references)) throw Error('Best N confirmation does not match the reviewed change')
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
