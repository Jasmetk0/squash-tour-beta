import ts from 'typescript'
import { expect } from 'vitest'

import { localActions } from './viewerLocalActions'
import { code, nodes, viewerSource, withoutRanges } from './viewerSource'

const browser = 'ViewerRunBrowserPage.tsx'
const roster = 'ViewerRunPlayersCountriesPage.tsx'

interface LocalForm {
  opening: string
  handler: string
}

const reviewedForms: Record<string, LocalForm> = {
  [browser]: {
    opening: '<form className="stacked-form" onSubmit={submit} role="search" aria-label={t.queryLabel}>',
    handler: 'submit',
  },
  [roster]: { opening: '<form onSubmit={submitJump}>', handler: 'submitJump' },
}

function owner(element: ts.JsxElement): string {
  const declaration = ts.findAncestor(element, ts.isFunctionDeclaration)
  return declaration?.name?.text ?? '<unknown>'
}

function buttonSignature(button: ts.JsxElement): string {
  const attrs = button.openingElement.attributes.properties.map(code)
  const label = button.children.map(code).join(' ').trim()
  return attrs.join(' ') + '>' + label
}

function checkForm(name: string, elements: ts.JsxElement[], buttons: ts.JsxElement[]) {
  const forms = elements.filter(el => code(el.openingElement.tagName) === 'form')
  const submits = buttons.filter(el => buttonSignature(el).startsWith('type="submit"'))
  const expected = reviewedForms[name]
  const openings = expected ? [expected.opening] : []
  expect(forms.map(el => code(el.openingElement)), name).toEqual(openings)
  expect(submits, name).toHaveLength(openings.length)
  if (expected) {
    const parent = ts.findAncestor(submits[0], node =>
      ts.isJsxElement(node) && code(node.openingElement.tagName) === 'form')
    expect(parent === forms[0], `${name} submit must stay inside its local form`).toBe(true)
  }
}

function localHandlers(file: ts.SourceFile, expected: readonly string[]): string[] {
  const names = new Set(expected.map(row => row.split(' → ')[0]))
  const declarations = nodes(file, (node): node is ts.FunctionDeclaration | ts.VariableDeclaration =>
    ts.isFunctionDeclaration(node) || ts.isVariableDeclaration(node))
  return declarations.filter(node => names.has(node.name?.getText() ?? '')).map(node => {
    const calls = nodes(node, ts.isCallExpression).map(call => code(call.expression))
    return node.name?.getText() + ' → ' + calls.join(', ')
  })
}

// A positive list covers only the reviewed JSX. Apply the original raw control
// checks everywhere else. Never hide the JSX from checks on labels or writes.
export function expectLocalViewerActions(file: ts.SourceFile): void {
  const { fileName: name, text: source } = file
  const plan = localActions[name]
  if (!plan) {
    expect(source, name).not.toMatch(/<button|<form\b|type\s*=\s*['"]submit['"]/i)
    return
  }
  const elements = nodes(file, ts.isJsxElement)
  const buttons = elements.filter(el => code(el.openingElement.tagName) === 'button')
  const actual: Record<string, string[]> = {}
  for (const button of buttons) (actual[owner(button)] ??= []).push(buttonSignature(button))
  expect(actual, `${name} local button, handler and copy`).toEqual(plan.buttons)
  checkForm(name, elements, buttons)
  checkInputs(file)
  checkExtraEvents(file, buttons)

  const rest = withoutRanges(source, buttons.map(node => ({ pos: node.getStart(), end: node.end })))
  expect(rest, name).not.toMatch(/<button|type\s*=\s*['"]submit['"]|\bformAction\s*=|<form\b[^>]*\/>/i)
  const imports = nodes(file, ts.isImportDeclaration).filter(node => code(node.moduleSpecifier).includes('/api/client'))
  expect(imports.map(code), `${name} GET readers`).toEqual([plan.readers])
  expect(localHandlers(file, plan.handlers), `${name} local handler calls`).toEqual(plan.handlers)
  expect(source, name).not.toMatch(/\b(?:fetch|request|mutate(?:Async)?|(?:post|put|patch|delete|save)[A-Z]\w*)\s*\(/)
  expect(source, name).not.toMatch(/\.(?:post|put|patch|save)\s*\(|\bmethod\s*:\s*['"](?:POST|PUT|PATCH|DELETE)['"]/i)
}

function isInput(node: ts.Node): node is ts.JsxOpeningLikeElement {
  return (ts.isJsxOpeningElement(node) || ts.isJsxSelfClosingElement(node)) && code(node.tagName) === 'input'
}

function checkInputs(file: ts.SourceFile) {
  for (const input of nodes(file, isInput)) {
    const fields = input.attributes.properties
    expect(fields.some(ts.isJsxSpreadAttribute), file.fileName).toBe(false)
    const types = fields.filter(ts.isJsxAttribute).filter(attr => attr.name.getText() === 'type')
    for (const type of types) expect(code(type), file.fileName).toMatch(/^type="(?:search|checkbox)"$/)
  }
}

function checkExtraEvents(file: ts.SourceFile, buttons: ts.JsxElement[]) {
  const attrs = nodes(file, ts.isJsxAttribute)
  const click = attrs.filter(attr => attr.name.getText() === 'onClick')
  const form = reviewedForms[file.fileName]
  const submitCount = Number(Boolean(form))
  expect(click.length, file.fileName).toBe(buttons.length - submitCount)
  expect(attrs.filter(attr => attr.name.getText() === 'onSubmit').length, file.fileName).toBe(submitCount)
  if (!form) return
  const declaration = nodes(file, ts.isFunctionDeclaration).find(node => node.name?.text === form.handler)
  const first = declaration?.body?.statements[0]
  expect(first && code(first), file.fileName).toBe('event.preventDefault()')
}

const localQuery = 'const next = new URLSearchParams(previous)'
const editBlocks: Record<string, readonly string[]> = {
  [browser]: [
    `{ ${localQuery} if (nextQuery) next.set(QUERY_KEY, nextQuery) else next.delete(QUERY_KEY) ` +
      'if (nextPage !== null && nextPage > 1) next.set(PAGE_KEY, String(nextPage)) else next.delete(PAGE_KEY) return next }',
  ],
  [roster]: [
    '{ const next = new URLSearchParams(params) runPlayerKeys.forEach(key => next.delete(key)) ' +
      'if (next.toString() !== params.toString()) setParams(next, { replace: true }) }',
    `{ ${localQuery} if (changed) runPlayerKeys.forEach(k => next.delete(k)) next.delete('vpPage') ` +
      "if (key === 'vpCountry') next.delete('country') if (value === fallback) next.delete(key) else next.set(key, value) return next }",
    `{ ${localQuery} runPlayerKeys.forEach(key => next.delete(key)) return next }`,
    `{ ${localQuery} if (n === 1) next.delete('vpPage') else next.set('vpPage', String(n)) return next }`,
    `{ ${localQuery} if (n === 1) next.delete('vcPlayerPage') else next.set('vcPlayerPage', String(n)) return next }`,
  ],
}

// Only exempt the member token inside a reviewed URL edit block. Reject
// shadowing of the constructor, extra statements and receiver replacement.
export function sourceForWriteCheck(file: ts.SourceFile): string {
  const { fileName: name, text: source } = file
  const edits = editBlocks[name]
  if (!edits) return source
  for (const id of nodes(file, ts.isIdentifier).filter(node => node.text === 'URLSearchParams')) {
    expect(ts.isNewExpression(id.parent) && id.parent.expression === id, name).toBe(true)
  }
  const calls = nodes(file, ts.isCallExpression).filter(call => code(call.expression) === 'next.delete')
  const blocks = new Set(calls.map(call => ts.findAncestor(call, ts.isBlock)))
  expect([...blocks].map(block => block && code(block)), `${name} local query edits`).toEqual(edits)
  const tokens = calls.map(call => {
    if (!ts.isPropertyAccessExpression(call.expression)) throw new Error('Expected next.delete')
    return call.expression.name
  })
  const checked = withoutRanges(source, tokens)
  expect(checked, name).not.toMatch(/\.\s*delete\s*\(/i)
  return checked
}

// Only a real syntax comment is excluded from the label check. A string,
// template, JSX copy or destination with the same words is still inspected.
export function navigationCopy(name: string, source: string): string {
  if (name !== 'ViewerTopbar.tsx') return source
  const file = viewerSource(name, source)
  const ranges = nodes(file, ts.isExpressionStatement).flatMap(node =>
    ts.getLeadingCommentRanges(source, node.pos) ?? [])
  return withoutRanges(source, ranges.filter(({ pos, end }) =>
    source.slice(pos, end) === '// navbar search, without adding another search page or affecting Admin.'))
}
