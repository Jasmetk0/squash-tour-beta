// Run with the audited checkout as cwd, using its own locked TypeScript parser.
import { lstatSync, readFileSync, realpathSync } from 'node:fs'
import { createRequire } from 'node:module'
import { isAbsolute, resolve } from 'node:path'

const ts = createRequire(resolve('web/package.json'))('typescript')
const paths = JSON.parse(readFileSync(0, 'utf8'))
const dynamicImports = new Set(['import', 'require', 'vi.importActual', 'vi.importMock'])
const mocks = new Set(['vi.mock', 'vi.doMock'])
const fileReads = new Set(['import.meta.glob', 'readFileSync', 'readdirSync'])

function projectRelative(path) {
  if (isAbsolute(path) || path.includes('\\')) return false
  return !path.split('/').includes('..')
}

function readProjectSource(path) {
  if (!projectRelative(path)) throw Error('Expected a tracked project-relative path')
  if (realpathSync(path) !== resolve(path) || !lstatSync(path).isFile()) {
    throw Error('Expected a regular tracked source file')
  }
  return readFileSync(path, 'utf8')
}

function sourceFile(path) {
  const file = ts.createSourceFile(path, readProjectSource(path), ts.ScriptTarget.Latest, false)
  if (file.parseDiagnostics.length) throw Error(`Invalid TypeScript/JavaScript in ${path}`)
  return file
}

function literalText(value) {
  return value && ts.isStringLiteralLike(value) ? value.text : null
}

function dependency(facts, kind, value, line) {
  const text = literalText(value)
  if (text === null) facts.dynamic.push([kind, line])
  else facts.edges.push([kind, text])
}

function testSite(facts, file, call, line) {
  const {callee, value} = call
  if (callee === 'expect' || /^assert(\.|$)/.test(callee)) {
    facts.assertions.push(line)
  } else if (/^(it|test)(\.(todo|skip|only))?$/.test(callee)) {
    // A node:test call site inside a loop can register many test instances.
    facts.tests.push({line, title: value?.getText(file)})
  }
}

function callSite(facts, file, node, line) {
  const callee = node.expression.getText(file)
  const value = node.arguments[0]
  if (dynamicImports.has(callee)) {
    return dependency(facts, 'dynamic-import', value, line)
  }
  if (mocks.has(callee)) {
    facts.mocks.push(line)
    return dependency(facts, 'mock', value, line)
  }
  if (fileReads.has(callee)) {
    facts.dynamic.push([callee, line, literalText(value) ?? ''])
    return
  }
  testSite(facts, file, {callee, value}, line)
}

function moduleReference(node) {
  if (ts.isImportDeclaration(node)) return true
  return ts.isExportDeclaration(node) && Boolean(node.moduleSpecifier)
}

function sourceReference(node) {
  return ts.isStringLiteralLike(node) && /^(src|\.\.\/docs)\//.test(node.text)
}

function inspect(path) {
  const file = sourceFile(path)
  const facts = {edges: [], assertions: [], tests: [], dynamic: [], mocks: [], files: []}
  const line = node => file.getLineAndCharacterOfPosition(node.getStart(file)).line + 1
  function visit(node) {
    if (sourceReference(node)) {
      facts.files.push(node.text)
    }
    if (moduleReference(node)) {
      dependency(facts, 'import', node.moduleSpecifier, line(node))
    } else if (ts.isCallExpression(node)) {
      callSite(facts, file, node, line(node))
    }
    ts.forEachChild(node, visit)
  }
  visit(file)
  return facts
}

const modules = Object.fromEntries(paths.map(path => [path, inspect(path)]))
process.stdout.write(JSON.stringify({modules, node: process.version, typescript: ts.version}))
