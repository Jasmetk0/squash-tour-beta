import { Link } from 'react-router-dom'

import {
  ViewerActiveRunLinks, ViewerEmptyState, ViewerMetadataList, ViewerSectionCard,
} from '../../../components/viewer/ViewerLandingComponents'
import { useActiveViewerProductRunId } from '../../../viewer/useActiveViewerProductRunId'
import { useViewerOfficialRunContext } from '../../../viewer/useViewerOfficialRunContext'
import {
  viewerPlayersPath, viewerRacePath, viewerRankingsPath, viewerRunsPath,
  viewerTopH2HPath, viewerTournamentsPath,
} from '../../../viewer/viewerRoutes'
import { playerViewerBranch } from '../people/viewerPlayerDirectory'
import { viewerH2HSubrouteContent, type ViewerH2HSubrouteKind } from './viewerDeferredConfigs'
import { ViewerSelectedPublishedH2HPage } from './ViewerSelectedPublishedH2HPage'

export function ViewerH2HSubroutePage({ kind }: {
  kind: ViewerH2HSubrouteKind
}): JSX.Element {
  if (kind === 'rivalries') return <ViewerSelectedPublishedH2HPage />
  return <DeferredH2HSourceMetadata kind={kind} />
}

// A public directory or a handful of publications cannot prove the all-time
// denominator. Do not fetch raw player values or infer a leaderboard.
function DeferredH2HSourceMetadata({ kind }: {
  kind: Exclude<ViewerH2HSubrouteKind, 'rivalries'>
}): JSX.Element {
  const productRunId = useActiveViewerProductRunId()?.trim() || null
  const context = useViewerOfficialRunContext(productRunId)
  const branch = productRunId ? playerViewerBranch(context.data, productRunId) : null
  const content = viewerH2HSubrouteContent[kind]

  return <section className="panel viewer-shell-page">
    <div className="page-intro">
      <span className="eyebrow">Read-only Viewer section</span>
      <h2>{content.title}</h2>
      <p className="subtitle">Authoritative all-time rankings are not available here.</p>
    </div>
    {!productRunId ? <>
      <ViewerEmptyState>No Product Run is selected yet.</ViewerEmptyState>
      <Link to={viewerRunsPath()}>Open run browser</Link>
    </> : context.isPending || context.isFetching ? (
      <p role="status">Verifying Saved Viewer Branch…</p>
    ) : context.isError || !branch ? (
      <ViewerEmptyState>Saved Viewer Branch is unavailable or does not match this Product Run.</ViewerEmptyState>
    ) : <>
      <ViewerSectionCard title={content.title + ' source metadata'} kicker="Selected Product Run">
        <ViewerMetadataList ariaLabel="Verified Saved context" items={[
          { label: 'Product Run', value: productRunId },
          { label: 'Viewer Branch', value: branch },
        ]} />
      </ViewerSectionCard>
      <ViewerSectionCard title="Deferred H2H outputs" kicker="No authoritative match read model">
        <ViewerEmptyState>This preview is not connected for this data shape yet.</ViewerEmptyState>
        <p className="status">{content.note}</p>
      </ViewerSectionCard>
      <ViewerSectionCard title="Source links" kicker="Read-only navigation">
        <ViewerActiveRunLinks links={[
          { label: 'Open H2H comparison', to: viewerTopH2HPath() },
          { label: 'Open active run players', to: viewerPlayersPath(productRunId) },
          { label: 'Open active run tournaments', to: viewerTournamentsPath(productRunId) },
          { label: 'Open active run rankings', to: viewerRankingsPath(productRunId) },
          { label: 'Open active run race', to: viewerRacePath(productRunId) },
          { label: 'Open run browser', to: viewerRunsPath() },
        ]} />
      </ViewerSectionCard>
    </>}
  </section>
}
