// Static projection model for MA-11-0113/0114/0127/0128. No match or RNG.
import { readFileSync } from "node:fs"
import { createHash } from "node:crypto"

function inspectProjection(master, catalog, slots) {
  function check(condition, message) {
    if (!condition) throw Error(message)
  }
  const lines = master.replace(/\r\n/g, "\n").split("\n")
  const groups = Object.fromEntries([...catalog.matchAll(/^    "([a-zA-Z]+)": \(\n([^)]+)\),/gm)]
    .map(([, name, body]) => [name, [...body.matchAll(/"([^"]+)"/g)].map(m => m[1])]))
  const expected = Object.fromEntries(lines.slice(1865, 1871).map(line => {
    const [, group, body] = /^- `(\w+)` — (.*)[,.]$/.exec(line)
    return [group, body.split(", ")]
  }))
  const names = Object.values(groups).flat()
  check(names.length === 57 && new Set(names).size === 57, "attribute count")
  check(JSON.stringify(groups) === JSON.stringify(expected), "Master vs catalog")
  check(slots.includes("canonical-57-to-legacy-match-engine.provisional.v1"), "policy")
  // Only for the pinned default scale 0..200 -> 1..99. Python rounds ties to even.
  function round(x) {
    const floor = Math.floor(x)
    return x - floor === 0.5 && floor % 2 === 0 ? floor : Math.round(x)
  }
  function project(high, low) {
    const average = group => {
      const keys = groups[group]
      const sum = keys.reduce((s, key) => s + (key === high ? 200 : key === low ? 0 : 100), 0)
      return 1 + round(sum / keys.length * 98 / 200)
    }
    const a = average("Technical"), b = average("Move"), c = average("Physical")
    const d = average("Mental"), e = average("Tactics"), f = average("Creativity")
    return [a, b, c, d, round((d + e) / 2), round((d + f) / 2), round((c + b) / 2)]
  }
  let sameGroup = 0, otherGroup = 0
  for (const [i, a] of names.entries()) for (const b of names.slice(i + 1)) {
    const same = Object.values(groups).some(keys => keys.includes(a) && keys.includes(b))
    const reverse = project(b, a)
    const equal = project(a, b).every((x, k) => x === reverse[k])
    check(same === equal, a + " / " + b)
    if (same) sameGroup++
    else otherGroup++
  }
  check(sameGroup === 243 && otherGroup === 1353, "unexpected pair counts")
  return {sameGroup, otherGroup, example: project("Forehand", "Drop Shot")}
}

function read(path, expected) {
  const data = readFileSync(path)
  if (expected) {
    const id = createHash("sha1").update("blob " + data.length + "\0").update(data).digest("hex")
    if (id !== expected) throw Error("Use unmodified 0cd7334f with LF for " + path)
  }
  return data.toString("utf8")
}

console.log(inspectProjection(
  read("SQUASH_ENGINE_MASTER_VISION.md"),
  read("src/beta_engine/domain/players/attribute_catalog.py", "5a631798f8e06b976e20876edb228ae4fa254e34"),
  read("src/beta_engine/domain/simulation_slots.py", "7845fc5bf674aa0b49069ef5cfb1de3a39f8202b")
))
