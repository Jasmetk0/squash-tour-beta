const root = '/viewer/gen2/runs'
export const managedViewerEntryRoute = root + '/:nativeViewerRunId'
export const managedViewerEntryPage = (run:string) => root + '/' + encodeURIComponent(run)
