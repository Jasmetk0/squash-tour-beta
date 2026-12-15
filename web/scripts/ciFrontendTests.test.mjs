import assert from 'node:assert/strict'
import { execFileSync, spawnSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { cpSync, mkdirSync, mkdtempSync, readFileSync, rmSync, unlinkSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { test } from 'node:test'
import { fileURLToPath } from 'node:url'

import { changes, coverage, eligibleForCredit, intact, reviewedConfiguration, select, sourceFiles, verifyReport } from './ciFrontendTests.mjs'

const web = fileURLToPath(new URL('../', import.meta.url))
const script = join(web, 'scripts/ciFrontendTests.mjs')
const changed = 'web/src/a.ts'
const direct = 'src/a.test.ts'
const indirect = 'src/consumer.test.tsx'
const shared = {
  'src/a.ts': 'export const a = 1',
  'src/a.test.ts': 'it("colocated", () => {})',
  'src/a.test.tsx': 'it("alternate extension", () => {})',
  'src/source.ts': 'export { a } from "./a"',
  'src/barrel/index.ts': 'export * from "../source"; import "../cycle"',
  'src/cycle.ts': 'export * from "./barrel"',
  'src/helper.tsx': 'import {a} from "./barrel"',
  'src/consumer.test.tsx': 'import "./helper"',
  'src/other.test.ts': 'it("unrelated", () => {})',
  'src/test/setup.ts': 'import "@testing-library/jest-dom"',
}

function choose(paths, extra = {}) {
  return select(paths, new Map(Object.entries({ ...shared, ...extra })))
}

test('changed sources, both matching extensions, re-exports, directory resolution, cycles and helpers', () => {
  assert.deepEqual(choose([changed]).files, [direct, 'src/a.test.tsx', indirect])
  assert.deepEqual(choose([changed, 'web/src/other.test.ts']).files, [direct, 'src/a.test.tsx', indirect, 'src/other.test.ts'])
  assert.deepEqual(choose(['web/' + direct]).files, [direct])
})

for (const snippet of [
  'const module = import("./a")', 'require("./a")', 'vi.mock("./a")', 'vi.doMock("./a")',
  'vi.importActual("./a")', 'type A = typeof import("./a")', 'import text from "./a.ts?raw"',
  'import ts from "typescript"; ts.sys.readFile("src/a.ts")',
  'import {sys as host} from "typescript"; host.readFile("src/a.ts")',
  'export {sys as fileSystem} from "typescript"',
  'const ts = require("typescript"); ts.createCompilerHost({}).readFile("src/a.ts")',
  'const {sys} = await import("typescript"); sys.readFile("src/a.ts")',
  'const g = import.meta.glob("./*.tsx")', 'import {readFileSync} from "node:fs"',
  'import * as fs from "fs/promises"', 'new URL("./a.ts", import.meta.url)',
  'const meta = import.meta; new URL("./a.ts", meta.url)', 'vitest.importActual("./a")',
]) {
  test('include consumer of helper containing ' + snippet, () => {
    const plan = choose([changed], { 'src/more.ts': snippet, 'src/more.test.ts': 'import "./more"' })
    assert.equal(plan.mode, 'affected')
    assert.ok(plan.files.includes('src/more.test.ts'))
  })
}

for (const path of [
  'web/src/test/setup.ts', 'web/src/test/factories.ts', 'web/src/layout.css', 'web/src/assets.json',
  'web/src/globals.d.ts', 'web/package.json', 'web/package-lock.json', 'web/tsconfig.json', 'web/vite.config.ts',
  'web/scripts/ciFrontendTests.mjs', '.github/workflows/ci.yml', '.github/workflows/saved-v2-acceptance.yml',
  'config/world_packages/world.json', 'pyproject.toml', 'src/beta_engine/engine.py', 'something.new',
  'web/src/missing.ts',
]) {
  test('mixed PR cannot hide ' + path, () => {
    assert.equal(choose([changed, path]).mode, 'full')
  })
}

for (const code of [
  'import "./absent"', 'import "./a.js"', 'import "./a?url"', 'import "src/a"', 'import "@/a"',
  'const f = import(x)', 'vi.mock(value)', 'import "./broken', 'require(name)',
  'import {vi as v} from "vitest"; v.importActual(path)', 'vi["importActual"]("./a")',
  'const {importActual: load} = vi; load("./a")', 'const alias = vi; alias.mock("./a")',
  'const alias = vi.importActual; alias("./a")', 'process.getBuiltinModule("fs")',
]) {
  test('unresolved syntax or target broadens selection for ' + code, () => {
    assert.equal(choose([changed], { 'src/unrelated.ts': code }).mode, 'full')
  })
}

test('ordinary Vitest cleanup hooks leave a literal loader visible to dependent tests', () => {
  const code = 'import { vi, afterEach } from "vitest"; afterEach(() => vi.restoreAllMocks()); vi.mock("./a")'
  const plan = choose([changed], { 'src/more.ts': code, 'src/more.test.ts': 'import "./more"' })
  assert.equal(plan.mode, 'affected')
  assert.ok(plan.files.includes('src/more.test.ts'))
})

for (const code of [
  'import * as h from "vitest"; export const v = await h["vi"].importActual("./a")',
  'const h = await import("vitest"); export const v = await h["vi"].importActual("./a")',
  'const h = await import("vitest"); const k = "vi"; const m = "importActual"; h[k][m]("./a")',
  'const {["vi"]: v} = await import("vitest"); v.importActual("./a")',
  'const {"vi": v} = await import("vitest"); v.importActual("./a")',
  'const h = require("vitest"); h["vi"]["importActual"]("./a")',
  'export * as tools from "vitest"',
  'import v from "vitest"; v["vi"]["importActual"]("./a")',
  'const name = "importActual"; globalThis["vi"][name]("./a")',
  'globalThis["vi"].importActual("./a")',
  'window["vitest"]["importMock"]("./a")',
  'vi.resetModules().importActual("./a")',
  'const chained = vi.clearAllMocks(); chained["importActual"]("./a")',
  'vi.stubGlobal("flag", true).doMock("./a")',
  'const h = () => vi.restoreAllMocks(); h()["importActual"]("./a")',
  'afterEach(() => vi.clearAllMocks())["importActual"]("./a")',
  'const helper = beforeEach(() => vi.resetAllMocks()); helper["importMock"]("./a")',
  'vi.mock("./b").importActual("./a")',
  'const h = other; h.importMock("./a")',
  'const env = globalThis; env["vi"]["importActual"]("./a")',
  'const env = globalThis, key = "vi", method = "importActual"; env[key][method]("./a")',
  'const tools = Reflect.get(globalThis, "vi"); tools["importActual"]("./a")',
  'const {["vi"]: tools} = globalThis; tools["importActual"]("./a")',
  'const {"vi": tools} = window; tools["importActual"]("./a")',
  'const p = process; p["getBuiltinModule"]("fs").readFileSync("src/a.ts")',
  'globalThis.process["getBuiltinModule"]("node:fs").readFileSync("src/a.ts")',
  'const v = document.defaultView; v["vi"]["importMock"]("./a")',
  'const v = window.parent; v["vitest"].importActual("./a")',
  'const tools = indirectLoader(); tools["importActual"]("./a")',
  'const { ["vi"]: loader } = self; loader[key](path)',
  'readIndirectly(global, "vi", key, path)',
  'loadSources(process, key, path)',
  'vi.spyOn(globalThis, key)',
  'vi.spyOn(window, "fetch", "get")',
  'other.spyOn(globalThis, "confirm")',
  'const {getBuiltinModule: loader} = process; loader("fs").readFileSync("src/a.ts")',
]) {
  test('an ordinary direct test cannot hide a second indirect Vitest loader in ' + code, () => {
    const sources = new Map([
      ['src/a.ts', 'export const a = 1'], ['src/a.test.ts', 'import "./a"'],
      ['src/b.ts', code], ['src/b.test.ts', 'import "./b"'],
    ])
    assert.equal(select([changed], sources).mode, 'full')
  })
}

test('browser observers and their importers are always selected even alongside a direct test', () => {
  const plan = choose([changed], {
    'src/spy.ts': 'vi.spyOn(globalThis, "fetch")',
    'src/additional.test.ts': 'import "./spy"',
    'src/storage.test.ts': 'fireEvent(window, new StorageEvent("storage"))',
    'src/observer.ts': 'vi.spyOn(window, "confirm")',
    'src/pass.ts': 'export * from "./observer"',
    'src/prompt.test.ts': 'import "./pass"',
    'src/typed.ts': 'import ts from "typescript"; const process = 1; typeof window',
  })
  assert.ok(plan.files.includes('src/additional.test.ts'))
  assert.ok(plan.files.includes('src/storage.test.ts'))
  assert.ok(plan.files.includes('src/prompt.test.ts'))
  assert.ok(!plan.files.includes('src/other.test.ts'))
})

test('missing evidence, shared setup dependencies, ambiguous resolutions and unsupported roots run all', () => {
  for (const list of [null, [], ['not-in-web']]) assert.equal(choose(list).mode, 'full')
  for (const extra of [
    { 'src/a.tsx': 'export const a = 2' },
    { 'src/test/setup.ts': 'import "../helper"' },
    { 'src/unhandled.jsx': '' },
    { 'vitest.config.cjs': '' },
    { 'unit/elsewhere.test.ts': '' },
  ]) assert.equal(choose([changed], extra).mode, 'full')
  assert.equal(choose(['web/src/isolated.ts'], { 'src/isolated.ts': '' }).mode, 'full')
})

test('QA doc consumers are tied to the workflow trigger and both available', () => {
  const doc = 'docs/viewer_phase_1_manual_qa.md'
  assert.equal(choose([doc]).mode, 'full')
  const qa = ['src/pages/viewer/ViewerPhase1FinalReleaseGuard.test.ts', 'src/pages/viewer/viewerVisualQaDoc.test.ts']
  const sources = sourceFiles(web)
  for (const path of qa) assert.ok(sources.has(path))
  assert.deepEqual(choose([doc], Object.fromEntries(qa.map(path => [path, '']))).files, qa)
  const workflow = readFileSync(resolve(web, '../.github/workflows/ci.yml'), 'utf8')
  assert.ok(workflow.split('            frontend:\n').at(-1).split('            docs_only:\n')[0].includes(doc))
  const entries = workflow.split('node scripts/ciFrontendTests.mjs ')[1].split('      - name:')[0].match(/src\/[\w./-]+\.test\.tsx?/g)
  assert.equal(entries.length, 14)
  assert.equal(createHash('sha256').update(entries.join('\n')).digest('hex'), 'abc50d50056c95e1b694fe4cdd3ecfef2d9c427581a35907d2ef4b5e83bf0842')
  assert.ok(entries.every(file => sources.has(file)))
  const baseline = JSON.parse(readFileSync(join(web, 'scripts/ciFrontendStable.json'), 'utf8'))
  assert.deepEqual(Object.keys(baseline.files).sort(), entries.sort())
  assert.equal(Object.values(baseline.files).reduce((sum, record) => sum + record.cases, 0), 254)
})

function scratch(t) {
  const dir = mkdtempSync(join(tmpdir(), 'frontend-impact-'))
  t.after(() => rmSync(dir, { recursive: true, force: true }))
  return dir
}

function repository(t, edit) {
  const root = scratch(t)
  const git = (...args) => execFileSync('git', ['-c', 'user.name=Tests', '-c', 'user.email=suite@example.invalid',
    '-c', 'commit.gpgsign=false', ...args], { cwd: root, encoding: 'utf8' }).trim()
  git('init', '-q')
  mkdirSync(join(root, 'web/src'), { recursive: true })
  writeFileSync(join(root, changed), shared['src/a.ts'])
  writeFileSync(join(root, 'web', direct), shared[direct])
  git('add', '--', 'web')
  git('commit', '-qm', 'base')
  const base = git('rev-parse', 'HEAD')
  if (edit) edit(root)
  else writeFileSync(join(root, changed), 'export const a = 2')
  git('add', '--', 'web')
  git('commit', '-qm', 'modified')
  const head = git('rev-parse', 'HEAD')
  const checkout = git('commit-tree', git('rev-parse', 'HEAD^{tree}'), '-p', base, '-p', head, '-m', 'simulated PR')
  git('checkout', '-q', '--detach', checkout)
  return { root, git, pins: { base, head, checkout, count: '1' } }
}

test('validate both parents and changed-file count against the actual checkout', t => {
  const { root, git, pins } = repository(t)
  assert.ok(intact(root, pins))
  assert.ok(intact(root, { ...pins, count: 'unavailable' }))
  assert.deepEqual(changes(root, pins), [changed])
  for (const delta of [
    { count: '3001' }, { count: 1 }, { count: true }, { count: '2' }, { count: '0' }, { count: '1x' }, { base: 'a'.repeat(40) }, { base: 'HEAD' },
    { head: pins.base }, { checkout: pins.head }, { head: undefined },
  ]) assert.equal(changes(root, { ...pins, ...delta }), null)
  git('checkout', '-q', '--detach', pins.head)
  assert.equal(changes(root, pins), null)
  assert.equal(changes(scratch(t), pins), null)
})

test('additions include the exact path, deletions and renames require full coverage', t => {
  const extra = 'web/src/new.ts'
  const added = repository(t, root => writeFileSync(join(root, extra), 'export {}'))
  assert.deepEqual(changes(added.root, added.pins), [extra])
  const removed = repository(t, root => unlinkSync(join(root, changed)))
  assert.equal(changes(removed.root, removed.pins), null)
  const moved = repository(t, root => {
    cpSync(join(root, changed), join(root, extra))
    unlinkSync(join(root, changed))
  })
  assert.equal(changes(moved.root, moved.pins), null)
  assert.equal(changes(moved.root, { ...moved.pins, count: '2' }), null)
})

for (const flag of [null, '--assume-unchanged', '--skip-worktree']) {
  test('incomplete or dirty checkout is rejected even with flag ' + flag, t => {
    const { root, git, pins } = repository(t)
    if (flag) git('update-index', flag, changed)
    writeFileSync(join(root, changed), 'hidden')
    assert.equal(intact(root, pins), false)
    assert.equal(changes(root, pins), null)
    unlinkSync(join(root, changed))
    assert.equal(changes(root, pins), null)
  })
}

test('module resolution changes invalidate the reviewed configuration', t => {
  const root = scratch(t)
  mkdirSync(join(root, 'src/test'), { recursive: true })
  for (const file of ['package.json', 'package-lock.json', 'tsconfig.json', 'vite.config.ts',
    'src/test/nodeRuntime.d.ts', 'tsconfig.node.json']) {
    cpSync(join(web, file), join(root, file))
  }
  assert.equal(reviewedConfiguration(root), true)
  for (const file of ['.env.test', 'vite.config.js', 'vitest.config.mts', 'tsconfig.app.json']) {
    writeFileSync(join(root, file), '')
    assert.equal(reviewedConfiguration(root), false)
    unlinkSync(join(root, file))
  }
  writeFileSync(join(root, 'vite.config.ts'), 'export default {}')
  assert.equal(reviewedConfiguration(root), false)
})

test('only the existing node:test convention is excluded from discovery outside src', t => {
  const { root, git } = repository(t)
  const dir = join(root, 'web')
  mkdirSync(join(dir, 'scripts'))
  for (const [file, mode] of [
    ['scripts/automation.test.mjs', 'affected'],
    ['scripts/new.test.ts', 'full'],
    ['other.spec.tsx', 'full'],
    ['vitest.config.cts', 'full'],
    ['vite.config.js', 'full'],
    ['vite.config.mts', 'full'],
    ['.env.test', 'full'],
    ['tsconfig.app.json', 'full'],
    ['src/tsconfig.json', 'full'],
    ['src/module.d.ts', 'full'],
    ['src/package.json', 'full'],
  ]) {
    writeFileSync(join(dir, file), 'import "../src/a"')
    git('add', '--', 'web/' + file)
    assert.equal(select([changed], sourceFiles(dir)).mode, mode)
    git('restore', '--staged', '--', 'web/' + file)
  }
})

function report() {
  const result = () => ({ status: 'passed', fullName: 'same parameter display', failureMessages: [] })
  return {
    success: true, numTotalTestSuites: 1, numPassedTestSuites: 1, numFailedTestSuites: 0, numPendingTestSuites: 0,
    numTotalTests: 2, numPassedTests: 2, numFailedTests: 0, numPendingTests: 0, numTodoTests: 0,
    testResults: [{ name: join(web, direct), status: 'passed', assertionResults: [result(), result()] }],
  }
}

test('count distinct rows with the same display name, restrict same-job credit to requested successes', () => {
  const verified = verifyReport(report(), [direct], web)
  assert.deepEqual([...verified], [direct])
  verified.add(indirect)
  const plan = { mode: 'affected', files: [direct, indirect] }
  assert.deepEqual(coverage(plan, [direct], verified), { credit: [direct], remaining: [indirect] })
  assert.deepEqual(coverage({ ...plan, mode: 'full' }, [direct], verified).credit, [])
})

test('a shorter or renamed stable suite cannot authorize reuse even with consistent passing totals', () => {
  const data = report()
  const names = ['ranking > eligible', 'ranking > eligible']
  const baseline = { [direct]: {
    cases: 2, namesSha256: createHash('sha256').update(JSON.stringify(names)).digest('hex'),
  } }
  const entries = data.testResults[0].assertionResults
  for (const entry of entries) Object.assign(entry, { ancestorTitles: ['ranking'], title: 'eligible' })
  assert.deepEqual([...eligibleForCredit(data, web, baseline)], [direct])
  entries[1].title = 'changed'
  assert.deepEqual([...eligibleForCredit(data, web, baseline)], [])
  entries.pop()
  data.numPassedTests = data.numTotalTests = 1
  verifyReport(data, [direct], web)
  assert.deepEqual([...eligibleForCredit(data, web, baseline)], [])
})

test('missing, duplicate, skipped or contradictory assertions cannot authorize credit', () => {
  for (const mutate of [
    data => { data.success = false },
    data => { data.testResults.length = 0 },
    data => { data.testResults[0].name = join(web, indirect) },
    data => { data.testResults[0].status = 'failed' },
    data => { data.snapshot = { failure: true } },
    data => { data.testResults[0].assertionResults[0].fullName = {} },
    data => { data.testResults.push(data.testResults[0]) },
    data => { data.testResults[0].assertionResults.pop() },
    data => { data.numFailedTests = 1 },
    data => { data.numTotalTestSuites = undefined },
    data => { data.numPendingTestSuites = 1 },
    data => { data.testResults[0].assertionResults[0].failureMessages.push('error') },
    ...['failed', 'skipped', 'pending', 'todo'].map(status => data => { data.testResults[0].assertionResults[0].status = status }),
  ]) {
    const data = report()
    mutate(data)
    assert.throws(() => verifyReport(data, [direct], web))
  }
})

test('empty baseline or a failed Vitest command cannot turn into a green selector', t => {
  const root = scratch(t)
  const entries = Array.from({ length: 14 }, (_, index) => 'src/example' + index + '.test.ts')
  for (const args of [[], entries, [...entries, entries[0]]]) {
    const child = spawnSync(process.execPath, [script, ...args], { cwd: root, encoding: 'utf8',
      env: { ...process.env, RUNNER_TEMP: root, PATH: root } })
    assert.notEqual(child.status, 0)
    assert.match(child.stderr, args.length === 14 ? /ENOENT/ : /Invalid stable frontend baseline/)
  }
})
