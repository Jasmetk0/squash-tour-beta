// Run with the audited checkout as cwd, using its own locked TypeScript parser.
import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { resolve } from 'node:path'

const ts = createRequire(resolve('web/package.json'))('typescript')
const paths = JSON.parse(readFileSync(0, 'utf8'))

function inspect(path) {
  const text = readFileSync(path, 'utf8')
  const file = ts.createSourceFile(path, text, ts.ScriptTarget.Latest, false)
  if (file.parseDiagnostics.length) throw Error(`Invalid TypeScript/JavaScript in ${path}`)

  const edges = [], assertions = [], tests = [], dynamic = [], mocks = [], files = []
  const line = node => file.getLineAndCharacterOfPosition(node.getStart(file)).line + 1
  const dep = (node, value, kind) => {
    if (value && ts.isStringLiteralLike(value)) edges.push([kind, value.text])
    else dynamic.push([kind, line(node)])
  }
  function visit(node) {
    if (ts.isStringLiteralLike(node) && /^(src|\.\.\/docs)\//.test(node.text)) {
      files.push(node.text)
    }
    if (ts.isImportDeclaration(node) || ts.isExportDeclaration(node) && node.moduleSpecifier) {
      dep(node, node.moduleSpecifier, 'import')
    } else if (ts.isCallExpression(node)) {
      const callee = node.expression.getText(file)
      if (['import', 'require', 'vi.importActual', 'vi.importMock'].includes(callee)) {
        dep(node, node.arguments[0], 'dynamic-import')
      } else if (['vi.mock', 'vi.doMock'].includes(callee)) {
        mocks.push(line(node))
        dep(node, node.arguments[0], 'mock')
      } else if (['import.meta.glob', 'readFileSync', 'readdirSync'].includes(callee)) {
        const value = node.arguments[0]
        dynamic.push([callee, line(node), value && ts.isStringLiteralLike(value) ? value.text : ''])
      } else if (callee === 'expect' || /^assert(\.|$)/.test(callee)) {
        assertions.push(line(node))
      } else if (/^(it|test)(\.(todo|skip|only))?$/.test(callee)) {
        // A node:test call site inside a loop can register many test instances.
        tests.push({line: line(node), title: node.arguments[0]?.getText(file)})
      }
    }
    ts.forEachChild(node, visit)
  }
  visit(file)
  return {edges, assertions, tests, dynamic, mocks, files}
}

const modules = Object.fromEntries(paths.map(path => [path, inspect(path)]))
process.stdout.write(JSON.stringify({modules, node: process.version, typescript: ts.version}))
