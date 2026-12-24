import ts from 'typescript'
import { expect } from 'vitest'

function parsed(source: string): ts.SourceFile {
  return ts.createSourceFile('viewer-source.tsx', source, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX)
}

function eachNode(root: ts.Node, callback: (node: ts.Node) => void): void {
  callback(root)
  root.forEachChild(child => eachNode(child, callback))
}

function attribute(element: ts.JsxOpeningLikeElement, name: string) {
  return element.attributes.properties.find(
    (prop): prop is ts.JsxAttribute => ts.isJsxAttribute(prop) && prop.name.getText() === name,
  )?.initializer
}

const isClient = (name: string) => /(?:^|\/)api\/client(?:\.[cm]?[jt]sx?)?$/.test(name)

// A Viewer button is not a backend mutation. Approved navigation/filter forms
// must suppress browser submission, and any direct client calls must remain on
// the independently reviewed read-only allowlist.
export function expectViewerControls(
  source: string,
  name: string,
  options: { readers?: readonly string[]; localFormSubmit?: string; forms?: boolean } = {},
): void {
  const file = parsed(source)
  let foundLocalSubmit = false
  eachNode(file, node => {
    if (ts.isImportDeclaration(node) && ts.isStringLiteral(node.moduleSpecifier) && isClient(node.moduleSpecifier.text)) {
      const imports = node.importClause
      if (imports?.isTypeOnly) return
      expect(imports?.name, `${name}: no default client import`).toBeUndefined()
      const bindings = imports?.namedBindings
      expect(bindings && ts.isNamedImports(bindings), `${name}: review every client import`).toBe(true)
      if (!bindings || !ts.isNamedImports(bindings)) return
      for (const specifier of bindings.elements) {
        if (!specifier.isTypeOnly) {
          expect(options.readers ?? [], `${name}: unreviewed API import`).toContain(
            (specifier.propertyName ?? specifier.name).text,
          )
        }
      }
    }
    if (ts.isExportDeclaration(node) && node.moduleSpecifier && ts.isStringLiteral(node.moduleSpecifier)) {
      expect(isClient(node.moduleSpecifier.text), `${name}: no client re-export`).toBe(false)
    }
    if (ts.isImportEqualsDeclaration(node) && ts.isExternalModuleReference(node.moduleReference)) {
      expect(node.moduleReference.expression, `${name}: no opaque require-style client import`).toBeUndefined()
    }
    if (ts.isCallExpression(node) && (node.expression.kind === ts.SyntaxKind.ImportKeyword ||
      (ts.isIdentifier(node.expression) && node.expression.text === 'require'))) {
      const path = node.arguments[0]
      expect(path && ts.isStringLiteralLike(path), `${name}: no computed module import`).toBe(true)
      if (path && ts.isStringLiteralLike(path)) {
        expect(isClient(path.text), `${name}: no unreviewed dynamic client import`).toBe(false)
      }
    }
    if (ts.isFunctionDeclaration(node) && node.name?.text === options.localFormSubmit && node.body) {
      const first = node.body.statements[0]
      const event = node.parameters[0]?.name.getText()
      if (first && event && ts.isExpressionStatement(first) && ts.isCallExpression(first.expression) &&
          first.expression.expression.getText() === `${event}.preventDefault`) foundLocalSubmit = true
    }
    if (!(ts.isJsxOpeningElement(node) || ts.isJsxSelfClosingElement(node))) return
    const tag = node.tagName.getText()
    if (!['form', 'button', 'input'].includes(tag)) return
    const attrs = node.attributes.properties
    const attrNames = attrs.map(prop => ts.isJsxAttribute(prop) ? prop.name.getText().toLowerCase() : '...')
    expect(attrNames, `${name}: no opaque form controls`).not.toContain('...')
    for (const forbidden of ['action', 'method', 'formaction', 'formmethod', 'formtarget', 'form']) {
      expect(attrNames, `${name}: no network submission via ${forbidden}`).not.toContain(forbidden)
    }
    const type = attribute(node, 'type')
    if (tag === 'button') {
      expect(type && ts.isStringLiteral(type) && ['button', 'submit'].includes(type.text), `${name}: explicit button behavior`).toBe(true)
    }
    const submit = type && ts.isStringLiteral(type) && ['submit', 'image'].includes(type.text)
    if (tag === 'form') {
      expect(Boolean(options.forms && options.localFormSubmit), `${name}: unexpected form`).toBe(true)
      const handler = attribute(node, 'onSubmit')
      expect(handler?.getText(), `${name}: form must use its reviewed local handler`).toBe(`{${options.localFormSubmit}}`)
    }
    if (submit) {
      let parent = node.parent
      while (parent && !(ts.isJsxElement(parent) && parent.openingElement.tagName.getText() === 'form')) {
        parent = parent.parent
      }
      expect(parent, `${name}: button must use the reviewed local form`).toBeDefined()
    }
  })
  if (options.localFormSubmit) expect(foundLocalSubmit, `${name}: local submit must prevent native submission`).toBe(true)
}

// Match the local URLSearchParams instance created in the same lexical block,
// not arbitrary .delete() calls. The old guard mistook URL cleanup for I/O.
export function withoutLocalUrlParamDeletes(source: string): string {
  const file = parsed(source)
  const ignore: { start: number; end: number }[] = []
  eachNode(file, node => {
    if (!ts.isCallExpression(node) || !ts.isPropertyAccessExpression(node.expression) ||
        node.expression.name.text !== 'delete' || !ts.isIdentifier(node.expression.expression)) return
    const receiver = node.expression.expression.text
    for (let scope: ts.Node | undefined = node.parent; scope; scope = scope.parent) {
      if (ts.isFunctionLike(scope) && scope.parameters.some(p => p.name.getText() === receiver)) break
      if (!ts.isBlock(scope)) continue
      const bindings = scope.statements.flatMap(stmt => ts.isVariableStatement(stmt) ?
        Array.from(stmt.declarationList.declarations).filter(d => ts.isIdentifier(d.name) && d.name.text === receiver)
          .map(d => ({ declaration: d, constant: Boolean(stmt.declarationList.flags & ts.NodeFlags.Const) })) : [])
      if (!bindings.length) continue
      const [{ declaration, constant }] = bindings
      const init = declaration.initializer
      // Only a direct block's const declaration; no shadowing callback parameter
      // or reassignment can turn this receiver into a client.
      if (constant && bindings.length === 1 && declaration.getStart(file) < node.getStart(file) &&
          init && ts.isNewExpression(init) && init.expression.getText(file) === 'URLSearchParams') {
        ignore.push({ start: node.getStart(file), end: node.end })
      }
      break
    }
  })
  for (const { start, end } of ignore.sort((a, b) => b.start - a.start)) {
    source = source.slice(0, start) + source.slice(end)
  }
  return source
}

export function stringAndJsxText(source: string): string[] {
  const values: string[] = []
  eachNode(parsed(source), node => {
    if (ts.isStringLiteralLike(node) || ts.isJsxText(node)) values.push(node.text)
  })
  return values
}

export function sourceImports(source: string): string[] {
  return parsed(source).statements.flatMap(node => {
    if ((ts.isImportDeclaration(node) || ts.isExportDeclaration(node)) && node.moduleSpecifier &&
        ts.isStringLiteral(node.moduleSpecifier)) return [node.moduleSpecifier.text]
    return []
  })
}
