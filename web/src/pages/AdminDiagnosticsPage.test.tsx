import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, onTestFinished, vi } from 'vitest'

import { AppShellHeader } from '../components/AppShellHeader'
import { LanguageProvider } from '../i18n/LanguageContext'
import { VIEWER_ACTIVE_PRODUCT_RUN_STORAGE_KEY } from '../viewer/activeProductRun'
import { LAST_RUN_ID_STORAGE_KEY, VIEWER_ACTIVE_RUN_STORAGE_KEY } from '../viewer/activeRun'
import { AdminDiagnosticsPage } from './AdminDiagnosticsPage'

const languageKey = 'squash-engine-language-v1'
const pathname = '/admin/diagnostics'

function isolateKey(storage: Storage, key: string) {
  const previous = storage.getItem(key)
  // Register before the first write so a later setup error cannot leak state.
  onTestFinished(() => {
    if (previous === null) storage.removeItem(key)
    else storage.setItem(key, previous)
  })
  storage.removeItem(key)
}

function mount() {
  const client = new QueryClient()
  onTestFinished(() => client.clear())
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[pathname]}>
        <LanguageProvider>
          <AppShellHeader mode="admin" pathname={pathname} adminScope={{ kind: 'global' }} />
          <AdminDiagnosticsPage />
        </LanguageProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  )
  expect(screen.getByRole('button', { name: 'Sledovat simulace' })).toHaveAttribute('aria-pressed', 'false')
}

const linked = ['Vyváženost světa', 'Validace kalendáře', 'Zdraví runu']
const planned = ['Invalidovaná data', 'Narativní zámky', 'Audit / upozornění']

function seedViewerSelection() {
  localStorage.setItem(VIEWER_ACTIVE_PRODUCT_RUN_STORAGE_KEY, 'viewer-product')
  localStorage.setItem(VIEWER_ACTIVE_RUN_STORAGE_KEY, 'viewer-legacy')
}

function expectViewerSelectionUnchanged() {
  expect(localStorage.getItem(VIEWER_ACTIVE_PRODUCT_RUN_STORAGE_KEY)).toBe('viewer-product')
  expect(localStorage.getItem(VIEWER_ACTIVE_RUN_STORAGE_KEY)).toBe('viewer-legacy')
}

function expectNoLastRunLinks() {
  expect(screen.queryByRole('link', { name: /run diagnostics|diagnostiku posledního runu|diagnostika posledního runu/i })).not.toBeInTheDocument()
  expect(document.querySelector('a[href^="/admin/runs/"][href$="/diagnostics"]')).toBeNull()
}

function expectCzechHeadings(areas: string[]) {
  // One accessible heading query per state. An exact list catches duplicates
  // and any planned card that leaked into the linked tools (or vice versa).
  const titles = screen.getAllByRole('heading').map(heading => {
    const title = heading.textContent?.trim()
    expect(heading).toHaveAccessibleName(title)
    return title
  })
  const expected = ['Diagnostika', 'Přehled', ...areas, 'Co by měla Diagnostika vysvětlit', 'Aktuální vs plánované']
  expect(titles.sort()).toEqual(expected.sort())
}

describe('AdminDiagnosticsPage launcher', () => {
  beforeEach(() => {
    isolateKey(localStorage, languageKey)
    isolateKey(localStorage, LAST_RUN_ID_STORAGE_KEY)
    isolateKey(localStorage, VIEWER_ACTIVE_PRODUCT_RUN_STORAGE_KEY)
    isolateKey(localStorage, VIEWER_ACTIVE_RUN_STORAGE_KEY)
    isolateKey(sessionStorage, 'squash-engine-simulation-monitor-v1')
    isolateKey(sessionStorage, 'squash-engine-simulation-monitor-notices-v1')
    localStorage.setItem(languageKey, 'cs')
    // Neither launcher navigation nor a language change opts in to polling.
    const request = vi.spyOn(globalThis, 'fetch')
    onTestFinished(() => {
      try {
        expect(request).not.toHaveBeenCalled()
      } finally {
        request.mockRestore()
      }
    })
    request.mockRejectedValue(new Error('Unexpected launcher request'))
  })

  it('does not invent a last Run link when there is no remembered Run', () => {
    mount()
    expect(screen.getByRole('link', { name: 'Otevřít runy' })).toHaveAttribute('href', '/admin/runs')
    expectNoLastRunLinks()
  })

  it('renders Czech diagnostics copy and keeps available vs planned separation', () => {
    mount()
    expect(screen.getByText(/ne souhrnné diagnostické prověření/)).toBeInTheDocument()
    expect(screen.getByText('Zobrazeno 6 z 6 diagnostických oblastí')).toBeInTheDocument()
    expectCzechHeadings([...linked, ...planned])
    expect(screen.getByText(/místo předpokladu W01–W61/)).toBeInTheDocument()

    const filter = screen.getByRole('combobox', { name: 'Zobrazit sekce diagnostiky' })
    fireEvent.change(filter, { target: { value: 'available' } })
    expect(screen.getByText('Zobrazeno 3 z 6 diagnostických oblastí')).toBeInTheDocument()
    expectCzechHeadings(linked)
    expect(screen.getByRole('link', { name: 'Talent Preview' })).toHaveAttribute('href', '/admin/world/talent-preview')
    expect(screen.getByRole('link', { name: 'Validace kalendáře' })).toHaveAttribute('href', '/admin/tour-seasons/validation')

    fireEvent.change(filter, { target: { value: 'planned' } })
    expect(screen.getByText('Zobrazeno 3 z 6 diagnostických oblastí')).toBeInTheDocument()
    expectCzechHeadings(planned)
    expect(screen.queryByRole('link', { name: 'Validace kalendáře' })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Otevřít runy' })).toHaveAttribute('href', '/admin/runs')

    fireEvent.change(filter, { target: { value: 'all' } })
    expect(screen.getByText('Zobrazeno 6 z 6 diagnostických oblastí')).toBeInTheDocument()
    expectCzechHeadings([...linked, ...planned])
  })

  it('switches to English without resetting the selected diagnostics filter', () => {
    mount()
    const filter = screen.getByRole('combobox', { name: 'Zobrazit sekce diagnostiky' })
    fireEvent.change(filter, { target: { value: 'planned' } })

    fireEvent.change(screen.getByRole('combobox', { name: 'Language / Jazyk' }), { target: { value: 'en' } })
    expect(screen.getByRole('combobox', { name: 'Show diagnostics sections' })).toHaveValue('planned')
    expect(screen.getByText('Showing 3 of 6 diagnostic areas')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Invalidated Data' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Narrative Locks' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'World Balance' })).not.toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Current vs planned' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Monitor simulations' })).toHaveAttribute('aria-pressed', 'false')
    expect(localStorage.getItem(languageKey)).toBe('en')
  })

  it('escapes the trimmed last Run ID as one route segment in both diagnostic shortcuts and keeps raw ID', () => {
    localStorage.setItem(LAST_RUN_ID_STORAGE_KEY, '  saved A/B?x  ')
    mount()
    const path = '/admin/runs/saved%20A%2FB%3Fx/diagnostics'
    expect(screen.getByRole('link', { name: 'Otevřít diagnostiku posledního runu (saved A/B?x)' })).toHaveAttribute('href', path)
    expect(screen.getByRole('link', { name: 'Diagnostika posledního runu' })).toHaveAttribute('href', path)

    fireEvent.change(screen.getByRole('combobox', { name: 'Language / Jazyk' }), { target: { value: 'en' } })
    expect(screen.getByRole('link', { name: 'Open last run diagnostics (saved A/B?x)' })).toHaveAttribute('href', path)
    expect(screen.getByRole('link', { name: 'Last run diagnostics' })).toHaveAttribute('href', path)
  })

  it('treats a whitespace-only remembered Run ID as absent', () => {
    localStorage.setItem(LAST_RUN_ID_STORAGE_KEY, '   ')
    mount()
    expectNoLastRunLinks()
  })

  it('does not substitute a Viewer selection for an absent remembered Run', () => {
    seedViewerSelection()
    mount()
    expectNoLastRunLinks()
    expectViewerSelectionUnchanged()
    expect(localStorage.getItem(LAST_RUN_ID_STORAGE_KEY)).toBeNull()
  })

  it('keeps the remembered Run distinct from Viewer selection when filtering linked tools', () => {
    localStorage.setItem(LAST_RUN_ID_STORAGE_KEY, 'Číslo %2F#1')
    seedViewerSelection()
    mount()
    const path = '/admin/runs/%C4%8C%C3%ADslo%20%252F%231/diagnostics'
    expect(screen.getByRole('link', { name: 'Diagnostika posledního runu' })).toHaveAttribute('href', path)
    fireEvent.change(screen.getByRole('combobox', { name: 'Zobrazit sekce diagnostiky' }), { target: { value: 'planned' } })
    expect(screen.queryByRole('link', { name: 'Diagnostika posledního runu' })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Otevřít diagnostiku posledního runu (Číslo %2F#1)' })).toHaveAttribute('href', path)
    expectViewerSelectionUnchanged()
    expect(localStorage.getItem(LAST_RUN_ID_STORAGE_KEY)).toBe('Číslo %2F#1')
  })

  it('keeps Runs available without a fallback shortcut when the remembered Run cannot be read', () => {
    seedViewerSelection()
    const original = Storage.prototype.getItem
    const read = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(function (this: Storage, key) {
      if (this === localStorage && key === LAST_RUN_ID_STORAGE_KEY) {
        throw new DOMException('Storage blocked', 'SecurityError')
      }
      return original.call(this, key)
    })
    try {
      mount()
      expect(read).toHaveBeenCalledWith(LAST_RUN_ID_STORAGE_KEY)
      expect(screen.getByRole('link', { name: 'Otevřít runy' })).toHaveAttribute('href', '/admin/runs')
      expectNoLastRunLinks()
      expectViewerSelectionUnchanged()
    } finally {
      read.mockRestore()
    }
  })
})
