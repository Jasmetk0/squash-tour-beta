import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, matchRoutes, RouterProvider } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'

import appSource from './App.tsx?raw'
import { browserRoutes } from './browserRoutes'

const loaded = vi.hoisted(() => ({ stock: vi.fn(), viewer: vi.fn() }))

vi.mock('./App', async () => {
  loaded.stock()
  const { useLocation } = await import('react-router-dom')
  return {
    default: () => {
      const current = useLocation()
      return <p>Stock child: {current.pathname}{current.search}{current.hash}</p>
    },
  }
})

vi.mock('./pages/gen2/ManagedViewerEntries', async () => {
  loaded.viewer()
  const { Link, useLocation, useParams } = await import('react-router-dom')
  return {
    ManagedViewerEntryPage: () => {
      const current = useLocation()
      const {nativeViewerRunId} = useParams()
      return <>
        <p>Managed child: {nativeViewerRunId}{current.search}{current.hash}</p>
        <Link to="/viewer/runs/example">Open stock sibling</Link>
      </>
    },
  }
})

afterEach(cleanup)

it.each([
  ['/viewer/gen2/runs/managed', 'managed-viewer-entry'],
  ['/viewer/gen2/runs/managed/', 'managed-viewer-entry'],
  ['/viewer/gen2/runs/managed?edition_id=a#scan=foo', 'managed-viewer-entry'],
  ['/viewer/gen2/runs/managed/unrelated', 'stock-app'],
  ['/viewer/gen2/runs', 'stock-app'],
  ['/viewer/runs/stock/rankings/2', 'stock-app'],
  ['/viewer/predictions/match-predictor', 'stock-app'],
  ['/admin/gen2', 'managed-admin-catalog'],
  ['/admin/gen2/managed/branch', 'managed-admin-career'],
  ['/admin/gen2/managed/branch/unknown', 'stock-app'],
  ['/admin/runs/new', 'stock-app'],
  ['/admin/runs', 'stock-app'],
  ['/runs/old/tour', 'stock-app'],
  ['/', 'stock-app'],
])('preserves ownership of %s', (url, routeId) => {
  const matches = matchRoutes(browserRoutes,url) ?? []
  expect(matches[matches.length - 1]?.route.id).toBe(routeId)
})

it('leaves the stock layout, legacy redirects and final sibling fallback in App', () => {
  expect(appSource).toContain('<Route path="/" element={<Layout />}>')
  expect(appSource).toContain('<Route index element={<Navigate to="/admin" replace />} />')
  expect(appSource).toContain('<Route path="runs/:runId/*" element={<LegacyRunRedirect />} />')
  expect(appSource).toContain('<Route path="world/*" element={<LegacyWorldRedirect />} />')
  expect(appSource).toContain('<Route path="*" element={<Navigate to="/" replace />} />')
  expect(appSource).not.toContain('ManagedViewerEntryPage')
})

it('does not load stock code on a Managed deep link and loads it when crossing to stock in the same router', async () => {
  const router = createMemoryRouter(browserRoutes, {
    initialEntries: ['/viewer/gen2/runs/managed/?view=ranking-history&revision_id=rev#scan=opaque'],
  })
  render(<RouterProvider router={router} />)
  expect(await screen.findByText('Managed child: managed?view=ranking-history&revision_id=rev#scan=opaque')).toBeInTheDocument()
  expect(loaded.viewer).toHaveBeenCalledOnce()
  expect(loaded.stock).not.toHaveBeenCalled()
  await userEvent.click(screen.getByRole('link', {name:'Open stock sibling'}))
  expect(await screen.findByText('Stock child: /viewer/runs/example')).toBeInTheDocument()
  expect(loaded.stock).toHaveBeenCalledOnce()
  router.dispose()
})
