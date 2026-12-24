import { ViewerPublicComparisonPage } from './ViewerPublicComparisonPage'

export function ViewerPlayerComparisonPage(): JSX.Element {
  return <ViewerPublicComparisonPage mode="compare" />
}
export function ViewerPlayerComparePage(): JSX.Element {
  return <ViewerPlayerComparisonPage />
}
export function ViewerH2HPage(): JSX.Element {
  return <ViewerPublicComparisonPage mode="h2h" />
}
