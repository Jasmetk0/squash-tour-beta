import { Link } from 'react-router-dom'

import { ViewerActiveRunLinks, ViewerEmptyState, ViewerMetadataList } from '../../../components/viewer/ViewerLandingComponents'
import { useActiveViewerProductRunId } from '../../../viewer/useActiveViewerProductRunId'
import { useViewerOfficialRunContext } from '../../../viewer/useViewerOfficialRunContext'
import { viewerRunsPath, viewerTopAllCountriesPath } from '../../../viewer/viewerRoutes'
import { playerViewerBranch } from '../people/viewerPlayerDirectory'
import { ViewerAllCountriesPage } from './ViewerAllCountriesPage'
import { ViewerHostingNationsPage } from './ViewerHostingNationsPage'
import { viewerCountriesDeferredConfigs, type ViewerCountriesDeferredKind } from './viewerDeferredConfigs'
import { buildCountriesDeferredSourceLinks } from './viewerDeferredLinks'

export function ViewerCountriesDeferredPage({ kind }: {
  kind: ViewerCountriesDeferredKind
}): JSX.Element {
  if (kind === 'hosting') return <ViewerHostingNationsPage />
  if (kind === 'all') return <ViewerAllCountriesPage />
  return <ViewerOtherCountriesDeferredPage kind={kind} />
}

// The adjacent directory and hosting routes have public Saved projections.
// Ranking, talent pipeline and records do not. In particular a current legacy
// SimulationRun's nation list and snapshot counts are not proof for these views.
function ViewerOtherCountriesDeferredPage({ kind }: {
  kind: Exclude<ViewerCountriesDeferredKind, 'all' | 'hosting'>
}): JSX.Element {
  const productRunId = useActiveViewerProductRunId()?.trim() || null
  const context = useViewerOfficialRunContext(productRunId)
  const branch = productRunId ? playerViewerBranch(context.data, productRunId) : null
  const config = viewerCountriesDeferredConfigs[kind]

  return <section className="panel viewer-shell-page">
    <div className="page-intro">
      <span className="eyebrow">Read-only Viewer section</span>
      <h2>{config.title}</h2>
      <p className="subtitle">Unpublished country statistics are not inferred.</p>
    </div>
    {!productRunId ? <>
      <ViewerEmptyState>No data is available for this run yet.</ViewerEmptyState>
      <Link to={viewerRunsPath()}>Open run browser</Link>
    </> : context.isPending || context.isFetching ? (
      <p role="status">Verifying Saved Viewer Branch…</p>
    ) : context.isError || !branch ? (
      <ViewerEmptyState>Saved Viewer Branch is unavailable or does not match this Product Run.</ViewerEmptyState>
    ) : (
      <article className="viewer-active-run-card" aria-label={`${config.title} saved source`}>
        <h3>{config.title} sources</h3>
        <ViewerMetadataList ariaLabel="Verified Saved context" items={[
          { label: 'Product Run', value: productRunId },
          { label: 'Viewer Branch', value: branch },
        ]} />
        <p>{config.deferredCopy}</p>
        <ViewerActiveRunLinks links={[
          { label: 'Open public country directory', to: viewerTopAllCountriesPath() },
          ...buildCountriesDeferredSourceLinks(productRunId),
        ]} />
      </article>
    )}
  </section>
}
