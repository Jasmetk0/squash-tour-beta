import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'

// The build's own manifest, not source import guesses or a dev-server graph.
const input = process.argv[2] ?? new URL('../dist/.vite/manifest.json', import.meta.url)
const manifest = JSON.parse(await readFile(input,'utf8'))
const main = 'index.html'
const stock = 'src/App.tsx'
const viewer = 'src/pages/gen2/ManagedViewerEntries.tsx'

function closure(seed, dynamic = false) {
  const members = new Set(), pending = [seed]
  while (pending.length) {
    const key = pending.pop()
    if (members.has(key)) continue
    const node = manifest[key]
    assert.ok(node, 'Build manifest is missing '+key)
    members.add(key)
    pending.push(...(node.imports ?? []), ...(dynamic ? node.dynamicImports ?? [] : []))
  }
  return members
}

assert.equal(manifest[main]?.isEntry,true)
assert.equal(manifest[stock]?.isDynamicEntry,true)
assert.equal(manifest[viewer]?.isDynamicEntry,true)
assert.notEqual(manifest[stock].file,manifest[viewer].file)
const potential = closure(main,true)
assert.ok(potential.has(stock) && potential.has(viewer),'Both lazy routes must remain reachable')
const initial = closure(main)
assert.ok(!initial.has(stock) && !initial.has(viewer),'Route bundles must not be unconditional HTML dependencies')
const directViewer = closure(viewer)
assert.ok(!directViewer.has(stock),'Managed Viewer dependencies pull in the stock App')
const css = Array.from(initial).flatMap(key => manifest[key].css ?? [])
assert.ok(css.some(file => file.endsWith('.css')),'Shared bootstrap lost the stylesheet')
console.log(JSON.stringify({initial:Array.from(initial,key => manifest[key].file),
  viewer:Array.from(directViewer,key => manifest[key].file), stock:manifest[stock].file, css}))
