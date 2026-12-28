import { readFileSync, readdirSync } from "node:fs"
import { createHash } from "node:crypto"
import { strict as assert } from "node:assert"

// Read-only audit lookup. A source line may be cited by several different MA IDs.
function inspect(master, files, meta, query) {
  const lines = master.replace(/\r\n/g, "\n").split("\n")
  const rows = new Map()
  const coverage = new Set()
  const tally = {rows: 0, prior: 0, review: 0, profiles: 0, time: 0, matches: 0, simulation: 0, tournaments: 0, entries: 0, career: 0, players: 0, pending: 0, undecidedC: 0, supersededC: 0}
  const chapter = {}
  let n = 0
  for (const [i, line] of lines.entries()) {
    const heading = /^# (\d+)\. (.*)/.exec(line)
    if (heading) n = Number(heading[1])
    chapter[n] ??= {title: heading?.[2] ?? "Preambule", ids: 0, recent: 0, gaps: []}
  }
  function expand(source) {
    const result = []
    for (const token of source.split(/[ ,/]+/)) {
      if (token === "Q2188") continue
      if (meta.decisions[token]) {
        result.push({decision: meta.decisions[token]})
        if (token !== "D09") continue
      }
      const ext = source.startsWith("Q2188 ") ? meta.external.Q2188 : token === "D09" ? meta.external.D09 : null
      const [a, b = a] = (token === "D09" ? "4758–4766" : token).split("–")
      const lo = Number(a), hi = Number(a.slice(0, Math.max(0, a.length - b.length)) + b)
      if (!Number.isInteger(lo) || lo < 1 || !Number.isInteger(hi) || hi < lo || hi > lines.length)
        throw Error("Invalid locator " + source)
      const excerpt = []
      for (let i = lo; i <= hi; i++) {
        const value = ext ? ext.lines[i] : lines[i - 1]
        if (typeof value !== "string") throw Error("Missing source " + source)
        excerpt.push(value)
        if (!ext) coverage.add(i)
      }
      if (!excerpt.join("").trim()) throw Error("Blank locator " + source)
      const anchor = "#L" + lo + (hi === lo ? "" : "-L" + hi)
      result.push({url: meta.repo + "/blob/" + (ext?.pin ?? meta.master) + "/SQUASH_ENGINE_MASTER_VISION.md" + anchor, excerpt})
    }
    return result
  }
  for (const [file, contents] of Object.entries(files)) {
    const code = file.match(/(\d\d)\.jsonl$/)?.[1]
    if (!code || !chapter[Number(code)]) throw Error("Unexpected file " + file)
    for (const line of contents.trimEnd().split("\n")) {
      const row = JSON.parse(line)
      const {id, source, label, oldC, auditLine, review} = row
      if (!/^MA-\d{2}-\d{4}$/.test(id) || id.slice(3, 5) !== code || rows.has(id))
        throw Error("Duplicate or misplaced ID " + id)
      if (!label || !oldC || !Number.isInteger(auditLine) || auditLine < 1)
        throw Error("Incomplete row " + id)
      const detail = chapter[Number(code)]
      const authority = expand(source)
      const original = meta.repo + "/blob/" + meta.audit + "/docs/coordination/master_audit/chapter_" + code + ".md#L" + auditLine
      let evidence = null
      if (review === null) tally.pending++
      else {
        const pin = meta.reviews[review.ref]
        if (!pin || !review.status || !review.key) throw Error("Broken evidence " + id)
        if (review.ref === "review" || review.ref === "profiles" || review.ref === "time" || review.ref === "matches" || review.ref === "simulation" ||
            review.ref === "tournaments" || review.ref === "entries" || review.ref === "career" || review.ref === "players") {
          if (!review.priority) throw Error("Missing priority " + id)
          tally[review.ref]++
          evidence = {pin, file: review.ref + ".md", group: review.key}
        } else {
          tally.prior++
          evidence = {pin, url: meta.repo + "/issues/2479#issuecomment-" + review.ref}
        }
        detail.recent++
      }
      rows.set(id, {...row, original, authority, evidence})
      tally.rows++
      detail.ids++
      if (oldC === "UNDECIDED") tally.undecidedC++
      if (oldC === "SUPERSEDED") tally.supersededC++
    }
  }
  n = 0
  for (const [i, line] of lines.entries()) {
    const head = /^# (\d+)\. /.exec(line)
    if (head) n = Number(head[1])
    if (line.trim() && !/^(?:#|---\s*$)/.test(line) && !coverage.has(i + 1))
      chapter[n].gaps.push(i + 1)
  }
  if (query === "--gaps") return chapter
  if (query) {
    if (!rows.has(query)) throw Error("Unknown ID " + query)
    return rows.get(query)
  }
  return tally
}

const read = path => readFileSync(new URL(path, import.meta.url), "utf8")
const meta = JSON.parse(read("./sources.json"))
const files = Object.fromEntries(readdirSync(new URL("./rows/", import.meta.url))
  .filter(name => name.endsWith(".jsonl")).sort().map(name => [name, read("./rows/" + name)]))
const master = read("../../../SQUASH_ENGINE_MASTER_VISION.md").replace(/\r\n/g, "\n")
const blob = createHash("sha1").update("blob " + Buffer.byteLength(master) + "\0").update(master).digest("hex")
assert.equal(blob, "d06f5a96c7dde3f322270f3f9d94c0ddfaeed15c", "Master changed; review locators before updating this pin")
const result = inspect(master, files, meta)
assert.deepEqual(result, {rows: 6147, prior: 1001, review: 916, profiles: 471, time: 484, matches: 186, simulation: 259, tournaments: 328, entries: 336, career: 130, players: 919, pending: 1117, undecidedC: 541, supersededC: 9})
const query = process.argv[2]
console.log(JSON.stringify(query ? inspect(master, files, meta, query) : result, null, 2))
