import { readFileSync, readdirSync } from "node:fs"
import { createHash } from "node:crypto"
import { strict as assert } from "node:assert"

// Read-only audit lookup. A source line may be cited by several different MA IDs.
function inspect(master, files, meta, query) {
  const lines = master.replace(/\r\n/g, "\n").split("\n")
  const rows = new Map()
  const reverse = new Map()
  const tally = {rows: 0, prior: 0, review: 0, profiles: 0, time: 0, matches: 0, simulation: 0, tournaments: 0, entries: 0, career: 0, players: 0, scope: 0, countries: 0, generation: 0, forecast: 0, championships: 0, gates: 0, pending: 0, undecidedC: 0, supersededC: 0}
  const chapter = {}
  let n = 0
  for (const [i, line] of lines.entries()) {
    const heading = /^# (\d+)\. (.*)/.exec(line)
    if (heading) n = Number(heading[1])
    chapter[n] ??= {title: heading?.[2] ?? "Preambule", ids: 0, recent: 0, gaps: []}
  }
  function expand(source, id) {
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
        if (!ext) {
          if (!reverse.has(i)) reverse.set(i, new Set())
          reverse.get(i).add(id)
        }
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
      const authority = expand(source, id)
      const original = meta.repo + "/blob/" + meta.audit + "/docs/coordination/master_audit/chapter_" + code + ".md#L" + auditLine
      let evidence = null
      if (review === null) tally.pending++
      else {
        const pin = meta.reviews[review.ref]
        if (!pin || !review.status || !review.key) throw Error("Broken evidence " + id)
        if (["review", "profiles", "time", "matches", "simulation", "tournaments", "entries", "career",
             "players", "scope", "countries", "generation", "forecast", "championships", "gates"].includes(review.ref)) {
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
    if (line.trim() && !/^(?:#|---\s*$)/.test(line) && !reverse.has(i + 1))
      chapter[n].gaps.push(i + 1)
  }
  for (const [key, ids] of Object.entries(meta.related ?? {})) {
    if (!/^[1-9]\d*$/.test(key) || !lines[Number(key) - 1]?.trim() ||
        !Array.isArray(ids) || !ids.length || ids.some(id => !rows.has(id)) || new Set(ids).size !== ids.length)
      throw Error("Invalid related IDs for Master line " + key)
  }
  // This is a cross-reference, not a second set of implementation verdicts.
  const gate = meta.acceptance
  const questions = new Map()
  const gateLines = new Set()
  const idsFor = entry => Array.isArray(entry) ? entry : [...entry.first, ...entry.later]
  let section = false
  for (const [i, text] of lines.entries()) {
    if (/^# \d+\. /.test(text)) section = text.startsWith("# 31. ")
    if (!section || !text.trim() || /^(?:#|---\s*$)/.test(text)) continue
    const line = i + 1
    gateLines.add(line)
    const entry = gate.index[line]
    const split = line >= 6421 && line <= 6426
    if (split ? !(entry?.first?.length && entry?.later?.length &&
        Array.isArray(entry.first) && Array.isArray(entry.later) && text.split("|").length === 4) :
        !Array.isArray(entry)) throw Error("Invalid acceptance entry " + line)
    const ids = idsFor(entry)
    if (new Set(ids).size !== ids.length || ids.some(id => !rows.has(id)))
      throw Error("Invalid acceptance IDs " + line)
    const match = /^(\d+)\. \*\*(PAQ-\d{3}) .*?\[(PA[01])\]\[([A-Z]+)\] – (.*?)\*\*/.exec(text)
    if (match) {
      const [, number, id, priority, kind, title] = match
      if (Number(number) !== questions.size + 1 || id !== "PAQ-" + number.padStart(3, "0") ||
          !ids.length || questions.has(id)) throw Error("Invalid PAQ " + line)
      questions.set(id, {id, line, priority, kind, title})
    }
  }
  if (gateLines.size !== 318 || Object.keys(gate.index).length !== gateLines.size ||
      questions.size !== 157) throw Error("Review section 31 coverage")
  for (const [name, links] of Object.entries({seeAlso: gate.seeAlso, decisions: gate.decisions})) {
    for (const [key, values] of Object.entries(links)) {
      if (!gateLines.has(Number(key)) || !Array.isArray(values) || !values.length ||
          new Set(values).size !== values.length || values.some(v => name === "seeAlso"
            ? (!gateLines.has(v) || v === Number(key)) : !Object.hasOwn(meta.decisions, v)))
        throw Error("Invalid acceptance links " + key)
    }
  }
  const link = line => meta.repo + "/blob/" + meta.master + "/SQUASH_ENGINE_MASTER_VISION.md#L" + line
  const sourceLine = line => ({line, url: link(line), text: lines[line - 1]})
  function acceptance(line) {
    const ids = gate.index[line]
    const seeAlso = (gate.seeAlso[line] ?? []).map(sourceLine)
    const decisions = (gate.decisions[line] ?? []).map(id => ({id, source: meta.decisions[id]}))
    if (Array.isArray(ids)) return {links: ids, seeAlso, decisions}
    const [, first, later] = lines[line - 1].split("|")
    return {
      first: {text: first.trim(), links: ids.first},
      later: {text: later.trim(), links: ids.later},
      seeAlso, decisions,
    }
  }
  // Numbered restatements can carry additional conditions. Preserve their
  // original text and distinguish thematic links from direct authority.
  const summaries = new Map()
  const byLine = new Map()
  const {index, seeAlso, decisions} = meta.summaries
  for (const [section, first, count] of [[28, 5262, 411], [29, 5680, 88]]) {
    for (let i = 0; i < count; i++) {
      const line = first + i
      const key = "S" + section + "." + (i + 1)
      const ids = index[line]
      if (!lines[line - 1]?.startsWith((i + 1) + ". ") ||
          !Array.isArray(ids) || !ids.length || new Set(ids).size !== ids.length ||
          ids.some(id => !rows.has(id)) || [...(reverse.get(line) ?? [])].some(id => !ids.includes(id)))
        throw Error("Invalid summary " + key)
      summaries.set(key, line)
      byLine.set(line, key)
    }
  }
  if (Object.keys(index).length !== summaries.size) throw Error("Unexpected summary source")
  for (const [name, table] of Object.entries({seeAlso, decisions})) {
    for (const [key, values] of Object.entries(table)) {
      if (String(Number(key)) !== key || !byLine.has(Number(key)) ||
          !Array.isArray(values) || !values.length || new Set(values).size !== values.length ||
          values.some(v => name === "seeAlso"
            ? (!Number.isInteger(v) || v === Number(key) || !lines[v - 1]?.trim())
            : (typeof v !== "string" || !Object.hasOwn(meta.decisions, v))))
        throw Error("Invalid summary context " + key)
    }
  }
  function summary(line) {
    return {
      key: byLine.get(line), ...sourceLine(line),
      direct: [...(reverse.get(line) ?? [])].sort(),
      links: index[line],
      seeAlso: (seeAlso[line] ?? []).map(sourceLine),
      decisions: (decisions[line] ?? []).map(id => ({id, source: meta.decisions[id]})),
    }
  }
  // OQ is a topic, not a verdict on each individual requirement.
  const topics = meta.openQuestions
  const topicsByLine = new Map()
  for (const [i, text] of lines.entries()) {
    const line = i + 1
    if (line < 5781 || line > 5864 || !/^\d+\. /.test(text)) continue
    const n = topicsByLine.size + 1
    const id = "OQ-" + String(n).padStart(3, "0")
    const row = topics[id]
    if (!text.startsWith(n + ". ") || row?.line !== line ||
        !Array.isArray(row.links) || !row.links.length ||
        row.links.some(key => !rows.has(key)) || new Set(row.links).size !== row.links.length ||
        !Array.isArray(row.paq) || row.paq.some(key => !questions.has(key)) ||
        new Set(row.paq).size !== row.paq.length) throw Error("Invalid OQ " + id)
    topicsByLine.set(line, id)
  }
  if (topicsByLine.size !== 69 || Object.keys(topics).length !== 69) throw Error("Invalid OQ count")
  const topic = id => ({id, ...topics[id], ...sourceLine(topics[id].line)})
  const topicsFor = (field, key) => [...topicsByLine.values()].filter(id => topics[id][field].includes(key))
  if (query === "--oq") return [...topicsByLine.values()].map(topic)
  if (Object.hasOwn(topics, query)) {
    const item = topic(query)
    return {...item, records: item.links.map(id => rows.get(id)),
      questions: item.paq.map(id => ({id, ...sourceLine(questions.get(id).line)}))}
  }
  if (query === "--summaries") return [...byLine.keys()].map(summary)
  if (summaries.has(query)) {
    const line = summaries.get(query)
    return {...summary(line), records: index[line].map(id => rows.get(id))}
  }
  if (query === "--paq") return [...questions.values()].map(q => ({
    ...q, url: link(q.line), ...acceptance(q.line),
  }))
  if (questions.has(query)) {
    const q = questions.get(query)
    return {...q, ...sourceLine(q.line), ...acceptance(q.line),
      topics: topicsFor("paq", query),
      records: idsFor(gate.index[q.line]).map(id => rows.get(id))}
  }
  if (typeof query === "string" && /^M\d+$/.test(query)) {
    const line = Number(query.slice(1))
    if (line < 1 || line > lines.length) throw Error("Invalid Master line " + query)
    return {
      line,
      url: meta.repo + "/blob/" + meta.master + "/SQUASH_ENGINE_MASTER_VISION.md#L" + line,
      text: lines[line - 1],
      direct: [...(reverse.get(line) ?? [])].sort(),
      ...(topicsByLine.has(line) ? {topic: topic(topicsByLine.get(line))} : {}),
      ...(byLine.has(line) ? {summary: summary(line)} : {}),
      related: meta.related?.[line] ?? [],
      ...(gateLines.has(line) ? {acceptance: acceptance(line)} : {}),
    }
  }
  if (query === "--gaps") return chapter
  if (query) {
    if (!rows.has(query)) throw Error("Unknown ID " + query)
    const section31 = [...gateLines].filter(line => idsFor(gate.index[line]).includes(query))
    const restatements = [...byLine.keys()].filter(line => index[line].includes(query)).map(summary)
    return {...rows.get(query), section31, restatements, topics: topicsFor("links", query)}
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
assert.deepEqual(result, {rows: 6147, prior: 1001, review: 916, profiles: 471, time: 484, matches: 186, simulation: 259, tournaments: 328, entries: 336, career: 130, players: 919, scope: 93, countries: 162, generation: 542, forecast: 169, championships: 132, gates: 19, pending: 0, undecidedC: 541, supersededC: 9})
const query = process.argv[2]
console.log(JSON.stringify(query ? inspect(master, files, meta, query) : result, null, 2))
