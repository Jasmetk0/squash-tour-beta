/** Additive Fast CI selection for Vitest. The browser selectors and release suite are independent. */
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { appendFileSync, mkdtempSync, readdirSync, readFileSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, posix, relative, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import ts from 'typescript'

const DOC = 'docs/viewer_phase_1_manual_qa.md'
const QA = ['src/pages/viewer/ViewerPhase1FinalReleaseGuard.test.ts', 'src/pages/viewer/viewerVisualQaDoc.test.ts']
const TEST = /\.(?:test|spec)\.tsx?$/
const SOURCE = /^src\/[A-Za-z0-9_./-]+\.tsx?$/
const full = reason => ({ mode: 'full', reason, files: [] })

function gitAt(root) {
  return (...args) => execFileSync('git', ['--no-replace-objects', ...args], {
    cwd: root, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'], maxBuffer: 8 * 1024 * 1024, timeout: 30000,
  })
}

// Missing diff evidence can broaden the run. A mutated or incomplete checkout
// still cannot certify this PR, even if a later full run succeeds.
export function intact(root, { base, head, checkout }) {
  const sha = value => typeof value === 'string' && /^[0-9a-f]{40}$/.test(value)
  if (![base, head, checkout].every(sha)) return false
  const git = gitAt(root)
  try {
    if (git('rev-parse', '--verify', 'HEAD').trim() !== checkout) return false
    const commit = git('cat-file', 'commit', checkout).split('\n\n', 1)[0]
    const parents = commit.split('\n').filter(line => line.startsWith('parent '))
    if (parents.join('\n') !== 'parent ' + base + '\nparent ' + head) return false
    const tracked = git('ls-files', '-v', '-z').split('\0')
    if (tracked.pop() !== '' || !tracked.length || tracked.some(row => !row.startsWith('H '))) return false
    return !git('status', '--porcelain', '-z', '--untracked-files=normal')
  } catch {
    return false
  }
}

// Never interpret failing git, a truncated diff, a stale checkout or a rename as an empty test list.
export function changes(root, pins) {
  const { base, checkout, count } = pins
  if (typeof count !== 'string' || !/^[1-9]\d*$/.test(count) || Number(count) > 3000) return null
  if (!intact(root, pins)) return null
  const git = gitAt(root)
  try {
    if (git('rev-parse', '--is-shallow-repository').trim() === 'true') {
      // A depth-two Actions checkout has both commit objects. Depth one cannot prove the input diff.
      git('cat-file', '-e', base + '^{commit}')
      git('cat-file', '-e', pins.head + '^{commit}')
    }
    const raw = git('diff', '--no-ext-diff', '--no-renames', '--name-status', '-z', base, checkout, '--')
    const fields = raw.split('\0')
    if (fields.pop() !== '' || fields.length !== 2 * Number(count)) return null
    const files = new Set()
    for (let i = 0; i < fields.length; i += 2) {
      if (!['M', 'A'].includes(fields[i]) || !/^[A-Za-z0-9_./-]+$/.test(fields[i + 1])) return null
      files.add(fields[i + 1])
    }
    return files.size === Number(count) ? [...files].sort() : null
  } catch {
    return null
  }
}

function resolveRelative(source, specifier, sources) {
  const clean = specifier.replace(/\?raw$/, '')
  const name = posix.join(posix.dirname(source), clean)
  const choices = [name, name + '.ts', name + '.tsx', name + '/index.ts', name + '/index.tsx']
  const matches = choices.filter(path => sources.has(path))
  return matches.length === 1 ? matches[0] : null
}

// Only bare specifiers with a known external owner are outside this source graph.
const EXTERNAL = new Set([
  'react', 'react-dom/client', 'react-router-dom', 'vitest', '@tanstack/react-query',
  '@testing-library/react', '@testing-library/jest-dom', '@testing-library/user-event', 'path', 'node:path',
])
const MODULE_METHODS = new Set(['mock', 'doMock', 'unmock', 'doUnmock', 'importActual', 'importMock'])
const VITEST_BINDINGS = new Set(['vi', 'vitest'])
const VITEST_UTILITIES = new Set(['fn', 'hoisted', 'spyOn', 'mocked', 'isMockFunction'])
const VITEST_MUTATORS = new Set(['clearAllMocks', 'restoreAllMocks', 'resetAllMocks', 'stubGlobal', 'unstubAllGlobals'])
const GLOBALS = new Set(['globalThis', 'global', 'self', 'window', 'process'])

function directCall(node) {
  return ts.isCallExpression(node.parent) && node.parent.expression === node
}

function ignoredHookResult(arrow) {
  if (!ts.isArrowFunction(arrow)) return false
  const hook = arrow.parent
  if (!ts.isCallExpression(hook) || hook.arguments[0] !== arrow || !ts.isIdentifier(hook.expression)) return false
  return ['beforeEach', 'afterEach', 'beforeAll', 'afterAll'].includes(hook.expression.text)
    && ts.isExpressionStatement(hook.parent)
}

function unsupportedVitestAccess(node) {
  const name = node.name.text
  const direct = ts.isIdentifier(node.expression) && VITEST_BINDINGS.has(node.expression.text)
  if (!direct) {
    // A mock's .mock.calls is ordinary inspection. Unknown loader receivers
    // (including resetModules() chains) cannot establish a static source edge.
    return MODULE_METHODS.has(name) && (name !== 'mock' || directCall(node))
  }
  if (VITEST_UTILITIES.has(name)) return false
  if (!directCall(node)) return true
  if (name === 'importActual' || name === 'importMock') return false
  // Other loaders and these mutators can return the Vitest object itself.
  if (!MODULE_METHODS.has(name) && !VITEST_MUTATORS.has(name)) return true
  const owner = node.parent.parent
  return !ts.isExpressionStatement(owner) && !ignoredHookResult(owner)
}

function unsupportedVitestImport(node) {
  if (node.moduleSpecifier?.text !== 'vitest') return false
  if (!ts.isImportDeclaration(node)) return true
  const clause = node.importClause
  if (!clause) return false
  return !!clause.name || !clause.namedBindings || ts.isNamespaceImport(clause.namedBindings)
}

function globalObservation(node) {
  if (!ts.isIdentifier(node) || !GLOBALS.has(node.text)) return false
  const call = node.parent
  if (!ts.isCallExpression(call) || call.arguments[0] !== node) return false
  const {expression: fn} = call
  if (ts.isIdentifier(fn)) return fn.text === 'fireEvent' && node.text === 'window'
  if (!ts.isPropertyAccessExpression(fn) || fn.name.text !== 'spyOn' || !ts.isIdentifier(fn.expression)) return false
  const field = call.arguments[1]
  return fn.expression.text === 'vi' && call.arguments.length === 2 && ts.isStringLiteral(field)
    && ['fetch', 'confirm'].includes(field.text)
}

function unsupportedBinding(node) {
  const parent = node.parent
  if (ts.isElementAccessExpression(node) && ts.isStringLiteralLike(node.argumentExpression)) {
    const key = node.argumentExpression.text
    if (MODULE_METHODS.has(key) || VITEST_BINDINGS.has(key) || key === 'getBuiltinModule') return true
  }
  if (ts.isImportSpecifier(node) && node.propertyName && VITEST_BINDINGS.has(node.propertyName.text)) return true
  if (!ts.isIdentifier(node)) return false
  if (['getBuiltinModule', 'eval', 'Function'].includes(node.text)) return true
  // A global passed as a value can expose vi, require or the builtin fs loader
  // through a computed key, a destructuring pattern or a later function call.
  if (GLOBALS.has(node.text)) {
    if (ts.isTypeOfExpression(parent)) return false
    if (ts.isVariableDeclaration(parent) && parent.name === node) return false
    return !ts.isPropertyAccessExpression(parent) || parent.expression !== node
  }
  if (node.text === 'require') return !ts.isCallExpression(parent) || parent.expression !== node
  if (!VITEST_BINDINGS.has(node.text)) return false
  if (ts.isImportSpecifier(parent) || ts.isQualifiedName(parent)) return false
  // Bracket access, aliases and destructuring could hide a second module loader.
  return !ts.isPropertyAccessExpression(parent) || parent.expression !== node
}

// Use the project's TypeScript parser, as in ciHybridBrowserImpact. A consumer of raw
// source, a re-export or an import inside a test helper can itself have importers.
function dependencies(path, text, sources) {
  const file = ts.createSourceFile(path, text, ts.ScriptTarget.Latest, true)
  const inputs = new Set()
  let uncertain = !!file.parseDiagnostics.length
  let always = false
  function add(specifier) {
    if (!specifier || !ts.isStringLiteralLike(specifier)) {
      uncertain = true
      return
    }
    const value = specifier.text
    // TypeScript exposes a filesystem through sys and compiler hosts too.
    if (['fs', 'node:fs', 'fs/promises', 'node:fs/promises', 'typescript'].includes(value)) always = true
    else if (value.startsWith('.')) {
      const resolved = resolveRelative(path, value, sources)
      if (resolved) inputs.add(resolved)
      else uncertain = true
    } else if (!EXTERNAL.has(value)) uncertain = true
  }
  function visit(node) {
    // A known browser observation still includes the module and all its importers.
    if (globalObservation(node)) always = true
    else if (unsupportedBinding(node)) uncertain = true
    if (ts.isPropertyAccessExpression(node) && unsupportedVitestAccess(node)) uncertain = true
    if (ts.isMetaProperty(node) && (!ts.isPropertyAccessExpression(node.parent) || node.parent.name.text !== 'env')) {
      always = true
    }
    if (ts.isImportDeclaration(node) || ts.isExportDeclaration(node)) {
      if (unsupportedVitestImport(node)) uncertain = true
      if (node.moduleSpecifier) add(node.moduleSpecifier)
    } else if (ts.isImportTypeNode(node)) {
      add(ts.isLiteralTypeNode(node.argument) ? node.argument.literal : null)
    } else if (ts.isImportEqualsDeclaration(node)) uncertain = true
    else if (ts.isNewExpression(node) && ts.isIdentifier(node.expression)
        && ['Worker', 'SharedWorker'].includes(node.expression.text)) always = true
    else if (ts.isPropertyAccessExpression(node) && ts.isIdentifier(node.expression)
        && VITEST_BINDINGS.has(node.expression.text) && MODULE_METHODS.has(node.name.text)) {
      if (!ts.isCallExpression(node.parent) || node.parent.expression !== node) uncertain = true
      else add(node.parent.arguments[0])
    }
    else if (ts.isCallExpression(node)) {
      const fn = node.expression
      if (fn.kind === ts.SyntaxKind.ImportKeyword || (ts.isIdentifier(fn) && fn.text === 'require')) {
        if (node.arguments[0]?.text === 'vitest') uncertain = true
        add(node.arguments[0])
      } else if (ts.isPropertyAccessExpression(fn) && fn.name.text === 'glob') always = true
    }
    ts.forEachChild(node, visit)
  }
  visit(file)
  return { inputs, uncertain, always }
}

export function select(changed, sources) {
  if (!changed?.length) return full('Missing, stale, deleted, renamed or incomplete Git evidence')
  if (!(sources instanceof Map) || !sources.size) return full('Missing source inventory')
  const paths = changed.filter(path => path.startsWith('web/')).map(path => path.slice(4))
  const qa = changed.includes(DOC)
  if (changed.some(path => !path.startsWith('web/') && path !== DOC)) {
    return full('Shared web or workflow input')
  }
  if (paths.some(path => !SOURCE.test(path) || path.endsWith('.d.ts') || path.startsWith('src/test/')
      || !sources.has(path))) return full('Configuration, dependencies, setup or unrecognized web input')
  if (!paths.length && !qa) return full('No proven frontend scope')
  if (qa && QA.some(path => !sources.has(path))) return full('Missing Viewer document consumer')
  const active = new Set(qa ? [...paths, ...QA] : paths)
  const reverse = new Map()
  for (const [path, text] of sources) {
    if (unreviewedInput(path)) return full('Unreviewed discovery, environment or module configuration')
    if (!SOURCE.test(path)) {
      if (!/\.(css|json)$/.test(path)) return full('Unrecognized source type')
      continue
    }
    const { inputs, uncertain, always } = dependencies(path, text, sources)
    if (uncertain) return full('Unresolved import, parse error or computed module')
    if (always) active.add(path)
    for (const input of inputs) {
      if (!reverse.has(input)) reverse.set(input, new Set())
      reverse.get(input).add(path)
    }
  }
  for (const path of paths) {
    const stem = path.replace(/\.tsx?$/, '')
    for (const ext of ['.test.ts', '.test.tsx', '.spec.ts', '.spec.tsx']) {
      if (sources.has(stem + ext)) active.add(stem + ext)
    }
  }
  // Iterating the growing Set visits the transitive closure exactly once, including cycles.
  for (const path of active) {
    for (const consumer of reverse.get(path) ?? []) active.add(consumer)
  }
  if (active.has('src/test/setup.ts')) return full('Transitive input to shared test setup')
  const files = [...active].filter(path => TEST.test(path)).sort()
  if (!files.length) return full('No affected Vitest file could be verified')
  return { mode: 'affected', reason: 'Changed, colocated, transitive, glob and filesystem consumers', files }
}

function digest(value) {
  return createHash('sha256').update(value).digest('hex')
}

const CONFIG = new Map([
  ['vite.config.ts', 'aec274cb5c9132c421e7abcd949753552208d8d13efc3384ce62232549073141'],
  ['package-lock.json', '343a70d812ac13d05aa368cb5b66c08f8eb33397b809133fd5304a97ecdf1442'],
  ['tsconfig.json', '3febb6a7bf00e3124da7badd9901f88c9513bc9ef1fcd9335a7c50c8fdc3506e'],
  ['package.json', '8f8174ed74b7e17657df192398b8c5d01217354cf909e49ea5ffca5dd18c5b12'],
  ['tsconfig.node.json', '66362d3973b411c9da6f18808a7149f5e1cf0c3e099815a107a61a71db792adc'],
  ['src/test/nodeRuntime.d.ts', '668082374ceb19ad9b0130a9c519e6e2d635de0aa0e52af5ae44e7d8740e62b3'],
])

function unreviewedInput(path) {
  if (CONFIG.has(path)) return false
  return /(?:^|\/)(?:vite(?:st)?\.(?:config|workspace)\.|[jt]sconfig(?:\.|$)|package\.json$|\.env(?:\.|$))|\.d\.[cm]?ts$/i.test(path)
}

// New aliases, plugins, test discovery conventions or setup files require review.
export function reviewedConfiguration(root) {
  try {
    if (readdirSync(root).some(unreviewedInput)) return false
    for (const [path, sha] of CONFIG) {
      if (digest(readFileSync(join(root, path))) !== sha) return false
    }
    return true
  } catch {
    return false
  }
}

export function sourceFiles(root) {
  const listed = execFileSync('git', ['ls-files', '-z', '--stage', '--', '.'], {
    cwd: root, encoding: 'utf8', maxBuffer: 8 * 1024 * 1024, timeout: 30000,
  }).split('\0')
  if (listed.pop() !== '' || !listed.length) throw new Error('Empty or incomplete source inventory')
  const sources = new Map()
  for (const entry of listed) {
    const [mode, path, extra] = entry.split('\t')
    if (!path || extra !== undefined || !/^100(?:644|755) [0-9a-f]{40} 0$/.test(mode)) {
      throw new Error('Unsupported tracked frontend entry')
    }
    if (path.startsWith('src/')) sources.set(path, readFileSync(join(root, path), 'utf8'))
    else if (unreviewedInput(path)) sources.set(path, '')
    else if (!/^scripts\/.*\.test\.mjs$/.test(path) && /(?:\.(?:test|spec)\.[^.]+$|(?:^|\/)vitest\.config\.)/.test(path)) {
      // Unreviewed extra discovery roots and Vitest settings disable selective execution.
      sources.set(path, '')
    }
  }
  if (![...sources.keys()].some(path => path.startsWith('src/') && TEST.test(path))) {
    throw new Error('Missing Vitest source inventory')
  }
  return sources
}

export function verifyReport(report, expected, root) {
  if (report.success !== true || report.snapshot?.failure === true || !Array.isArray(report.testResults)) {
    throw new Error('Missing Vitest success evidence')
  }
  const completed = new Set()
  let assertions = 0
  for (const suite of report.testResults) {
    const path = relative(root, suite.name)
    if (!TEST.test(path) || path.startsWith('..') || suite.status !== 'passed' || completed.has(path) || !Array.isArray(suite.assertionResults)
        || !suite.assertionResults.length) throw new Error('Unsuccessful or duplicate Vitest file')
    for (const result of suite.assertionResults) {
      if (result.status !== 'passed' || typeof result.fullName !== 'string' || !result.fullName
          || !Array.isArray(result.failureMessages) || result.failureMessages.length) {
        throw new Error('Missing or unsuccessful Vitest assertion')
      }
      assertions++
    }
    completed.add(path)
  }
  if (!completed.size || expected.some(path => !completed.has(path))) throw new Error('Missing requested Vitest file')
  if (!Number.isSafeInteger(report.numTotalTestSuites) || report.numTotalTests !== assertions || report.numPassedTests !== assertions ||
      report.numPassedTestSuites !== report.numTotalTestSuites || !(report.numTotalTestSuites >= completed.size) ||
      [report.numFailedTests, report.numPendingTests, report.numTodoTests, report.numFailedTestSuites,
        report.numPendingTestSuites].some(n => n !== 0)) throw new Error('Inconsistent Vitest totals')
  return completed
}

// This list is a credit condition only. New or renamed cases still execute.
// Preserve distinct rows with the same rendered parameter name.
export function eligibleForCredit(report, root, baseline) {
  const eligible = new Set()
  for (const suite of report.testResults) {
    const path = relative(root, suite.name)
    const required = baseline[path]
    if (required?.cases !== suite.assertionResults.length) continue
    const names = suite.assertionResults.map(row => [...row.ancestorTitles, row.title].join(' > ')).sort()
    if (required.namesSha256 === digest(JSON.stringify(names))) eligible.add(path)
  }
  return eligible
}

export function coverage(plan, stable, passed) {
  // A substring match by Vitest must never give credit outside the requested stable list.
  const credit = plan.mode === 'affected' ? plan.files.filter(path => stable.includes(path) && passed.has(path)) : []
  return { credit, remaining: plan.files.filter(path => !credit.includes(path)) }
}

function run(root, files, expected, output, evidence) {
  execFileSync('npm', ['run', 'test', '--', '--no-passWithNoTests', '--reporter=default', '--reporter=json',
    '--outputFile.json=' + output, ...files], { cwd: root, stdio: 'inherit' })
  const report = JSON.parse(readFileSync(output, 'utf8'))
  const completed = verifyReport(report, expected, root)
  const ids = [...report.testResults].sort((a, b) => a.name < b.name ? -1 : 1)
    .flatMap(suite => suite.assertionResults.map((item, index) => [relative(root, suite.name), index + 1, item.fullName]))
  evidence.push({ passed: ids.length, files: [...completed].sort(), idsSha256: digest(JSON.stringify(ids)) })
  return report
}

function main() {
  const root = process.cwd()
  const stable = process.argv.slice(2)
  if (stable.length !== 14 || new Set(stable).size !== 14 || stable.some(x => !TEST.test(x) || !SOURCE.test(x))) {
    throw new Error('Invalid stable frontend baseline')
  }
  const temp = mkdtempSync(join(process.env.RUNNER_TEMP || tmpdir(), 'frontend-ci-'))
  const pins = { base: process.env.BASE_SHA, head: process.env.HEAD_SHA,
    checkout: process.env.GITHUB_SHA, count: process.env.CHANGED_FILES }
  const repo = resolve(root, '..')
  const original = intact(repo, pins)
  const before = changes(repo, pins)
  const results = []
  const baseline = JSON.parse(readFileSync(join(root, 'scripts/ciFrontendStable.json'), 'utf8'))
  const report = run(root, stable, stable, join(temp, 'stable.json'), results)
  const passed = eligibleForCredit(report, root, baseline.files)
  const unchanged = intact(repo, pins)
  const after = changes(repo, pins)
  const sources = sourceFiles(root)
  const verified = original && unchanged && before && after && JSON.stringify(before) === JSON.stringify(after)
  const plan = reviewedConfiguration(root) ? select(verified ? after : null, sources)
    : full('Unreviewed module resolution, discovery or setup configuration')
  // Never reuse a previous job, attempt, checkout or report. Only credit the
  // immediately preceding successful subprocess on the verified checkout.
  const { credit, remaining } = coverage(plan, stable, passed)
  const evidence = { pins, changed: after, stable, ...plan, credit, remaining, results, testsComplete: false,
    runId: process.env.GITHUB_RUN_ID, attempt: process.env.GITHUB_RUN_ATTEMPT }
  const proof = join(process.env.RUNNER_TEMP || temp, 'frontend-selection.json')
  writeFileSync(proof, JSON.stringify(evidence, null, 2) + '\n')
  const message = 'Frontend selection · ' + plan.mode + ' · ' + plan.reason +
    ' · stable overlaps already executed ' + credit.length
  console.log(message)
  if (process.env.GITHUB_STEP_SUMMARY) appendFileSync(process.env.GITHUB_STEP_SUMMARY, message + '\n')
  if (plan.mode === 'full') {
    run(root, [], [...sources.keys()].filter(x => TEST.test(x)), join(temp, 'full.json'), results)
  } else if (remaining.length) {
    run(root, remaining, remaining, join(temp, 'affected.json'), results)
  }
  if (!original || !unchanged || !intact(repo, pins)) throw new Error('Invalid PR checkout or parent evidence')
  if (verified && JSON.stringify(after) !== JSON.stringify(changes(repo, pins))) {
    throw new Error('Checkout changed during frontend tests')
  }
  evidence.testsComplete = true
  writeFileSync(proof, JSON.stringify(evidence, null, 2) + '\n')
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) main()
