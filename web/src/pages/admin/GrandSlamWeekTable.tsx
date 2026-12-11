import type { GrandSlamWeekEvent } from '../../api/atpCalendarReferencePackages'

const seriesNames: Record<string, string> = {
  grand_slam_australian_open: 'Australian Open',
  grand_slam_roland_garros: 'Roland Garros',
  grand_slam_wimbledon: 'Wimbledon',
  grand_slam_us_open: 'US Open',
}

export function GrandSlamWeekTable({ events, cs }: {
  events: GrandSlamWeekEvent[]
  cs: boolean
}): JSX.Element {
  return (
    <div className="table-responsive">
      <table>
        <thead><tr>
          <th scope="col">{cs ? 'Ročník' : 'Season'}</th>
          <th scope="col">{cs ? 'Turnaj' : 'Tournament'}</th>
          <th scope="col">{cs ? 'Původní termín' : 'Original dates'}</th>
          <th scope="col">{cs ? 'Týdny Runu' : 'Run weeks'}</th>
        </tr></thead>
        <tbody>{events.map(event => <tr key={event.source_identity}>
          <td>{event.source_archive_year}</td>
          <td>{seriesNames[event.source_series_id] ?? event.source_series_id}</td>
          <td><time dateTime={event.source_start_date}>{event.source_start_date}</time>
            {' – '}<time dateTime={event.source_end_date}>{event.source_end_date}</time></td>
          <td>{event.run_weeks.map(week =>
            `S${week.season_index + 1}/W${String(week.season_week).padStart(2, '0')}`
          ).join(', ')}</td>
        </tr>)}</tbody>
      </table>
    </div>
  )
}
