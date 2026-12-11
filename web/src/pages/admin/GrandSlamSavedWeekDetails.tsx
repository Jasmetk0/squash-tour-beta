import { useQuery } from '@tanstack/react-query'
import { getSavedGrandSlamWeekPreview } from '../../api/client'
import { useLanguage } from '../../i18n/LanguageContext'
import { formatApiError } from '../../utils/apiErrors'

const seriesNames: Record<string, string> = {
  grand_slam_australian_open: 'Australian Open',
  grand_slam_roland_garros: 'Roland Garros',
  grand_slam_wimbledon: 'Wimbledon',
  grand_slam_us_open: 'US Open',
}

export function GrandSlamSavedWeekDetails({ runId, branchId, revisionId }: {
  runId: string
  branchId: string
  revisionId: string
}): JSX.Element {
  const { language } = useLanguage()
  const cs = language === 'cs'
  const preview = useQuery({
    queryKey: ['grand-slam-saved-week-preview', runId, branchId, revisionId],
    queryFn: () => getSavedGrandSlamWeekPreview(runId, branchId, revisionId),
    enabled: false,
    retry: false,
  })
  const result = preview.isSuccess && !preview.isFetching ? preview.data : undefined

  return <section className="package-apply-step" aria-labelledby="grand-slam-saved-weeks"
    data-run-navigation-readonly>
    <h3 id="grand-slam-saved-weeks">
      {cs ? 'Grand Slamy v týdnech Runu (W52)' : 'Grand Slams in Run weeks (W52)'}
    </h3>
    <button type="button" disabled={preview.isFetching} onClick={() => { void preview.refetch() }}>
      {cs ? 'Načíst uložené termíny Grand Slamů' : 'Preview Saved Grand Slam dates'}
    </button>
    {preview.isFetching && <p role="status">{cs ? 'Načítám termíny…' : 'Loading dates…'}</p>}
    {preview.isError && <p role="alert" className="error">{formatApiError(preview.error)}</p>}
    {result && <>
      <p className="status">
        {cs ? 'Archivní okna hlavní soutěže' : 'Archived main draw windows'}
        {' · '}{cs ? 'Verze balíčku' : 'Package version'} {result.source_package.source_version}
      </p>
      <div className="table-responsive">
        <table>
          <thead><tr>
            <th scope="col">{cs ? 'Ročník' : 'Season'}</th>
            <th scope="col">{cs ? 'Turnaj' : 'Tournament'}</th>
            <th scope="col">{cs ? 'Původní termín' : 'Original dates'}</th>
            <th scope="col">{cs ? 'Týdny Runu' : 'Run weeks'}</th>
          </tr></thead>
          <tbody>{result.events.map(event => <tr key={event.source_identity}>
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
    </>}
  </section>
}
