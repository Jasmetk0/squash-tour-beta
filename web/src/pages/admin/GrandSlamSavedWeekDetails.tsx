import { useQuery } from '@tanstack/react-query'
import { getSavedGrandSlamWeekPreview } from '../../api/client'
import { useLanguage } from '../../i18n/LanguageContext'
import { formatApiError } from '../../utils/apiErrors'
import { GrandSlamWeekTable } from './GrandSlamWeekTable'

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
      <GrandSlamWeekTable events={result.events} cs={cs} />
    </>}
  </section>
}
