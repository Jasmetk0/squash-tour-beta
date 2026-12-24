import type { RouteObject } from 'react-router-dom'

import { managedViewerEntryRoute } from './pages/gen2/managedViewerRoute'

// Match before loading modules. In particular a direct Managed Viewer link
// does not evaluate the stock App, whose legacy routes stay under their
// original wildcard and continue to own their original redirects.
const EmptyWhileLoading = () => null

export const browserRoutes = [
  {
    id: 'managed-viewer-entry',
    path: managedViewerEntryRoute,
    HydrateFallback: EmptyWhileLoading,
    lazy: async () => ({ Component: (await import('./pages/gen2/ManagedViewerEntries')).ManagedViewerEntryPage }),
  },
  {
    id: 'managed-admin-catalog',
    path: '/admin/gen2',
    HydrateFallback: EmptyWhileLoading,
    lazy: async () => ({ Component: (await import('./pages/gen2/ManagedGen2Pages')).NativeAdminCatalogRoute }),
  },
  {
    id: 'managed-admin-career',
    path: '/admin/gen2/:nativeRunId/:nativeBranchId',
    HydrateFallback: EmptyWhileLoading,
    lazy: async () => ({ Component: (await import('./pages/gen2/ManagedGen2Pages')).NativeAdminCareerRoute }),
  },
  {
    id: 'stock-app',
    path: '*',
    HydrateFallback: EmptyWhileLoading,
    lazy: async () => ({ Component: (await import('./App')).default }),
  },
] satisfies RouteObject[]
