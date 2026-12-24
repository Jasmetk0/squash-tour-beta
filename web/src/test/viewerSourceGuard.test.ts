import { describe, expect, it } from 'vitest'

import { expectViewerControls, sourceImports, stringAndJsxText, withoutLocalUrlParamDeletes } from './viewerSourceGuard'

describe('Viewer source guard controls and reader proof', () => {
  const local = { forms: true, localFormSubmit: 'submit', readers: ['getViewerPlayers'] }
  const routeForm = (markup: string, handler = 'e.preventDefault(); updateLocalPage()') => `
    function submit(e) { ${handler} }
    const form = <form onSubmit={submit}>${markup}</form>
  `

  it('accepts a named read, explicit retry, and local submit which suppresses browser default', () => {
    const code = `import { getViewerPlayers as read } from '../api/client'
      ${routeForm('<button type="submit">Search</button><button type="button" onClick={retry}>Retry read</button>')}`
    expect(() => expectViewerControls(code, 'local fixture', local)).not.toThrow()
  })

  it.each([
    "import { createPlayer as read } from '../api/client'",
    "import * as read from '../api/client'",
    "import read from '../api/client'",
    "import('../api/client')",
    "import(readModuleName)",
    "require('../api/' + 'client')",
    "import read = require('../api/client')",
    "export { createPlayer as read } from '../api/client'",
    "export * from '../api/client'",
    "<form action='/api/admin/players' method='post'><button>Send</button></form>",
    "<button type='button' {...unknownProps}>Send</button>",
    "<button type='submit'>Outside of form</button>",
    routeForm("<button type='submit' formAction='/api/admin/players'>Send</button>"),
    routeForm("<button type='submit'>Send</button>", 'updateLocalPage()'),
  ])('rejects unsafe or unreviewed sources: %s', (code) => {
    expect(() => expectViewerControls(code, 'negative fixture', local)).toThrow()
  })

  it('does not mistake explanatory comments for nav labels but keeps visible text', () => {
    const code = "const link = <a aria-label='Open Admin'>Commissioner</a> // affecting Admin."
    expect(stringAndJsxText(code)).toEqual(['Open Admin', 'Commissioner'])
  })

  it('only removes deletion on a directly proven local URLSearchParams, not an API or shadow parameter', () => {
    const code = `function a(previous) {
      const next = new URLSearchParams(previous)
      next.delete('page')
      forEach(next => next.delete('world'))
      api.delete('season')
    }`
    const checked = withoutLocalUrlParamDeletes(code)
    expect(checked).not.toContain("next.delete('page')")
    expect(checked).toContain("next.delete('world')")
    expect(checked).toContain("api.delete('season')")
  })

  it('identifies both import and re-export without trusting lookalike comments', () => {
    expect(sourceImports(`
      // import { X } from './ignored'
      import X from './rankings/pureHelper'
      export { Y } from './rankings/ViewerRunSnapshotsPage'
    `)).toEqual(['./rankings/pureHelper', './rankings/ViewerRunSnapshotsPage'])
  })
})
