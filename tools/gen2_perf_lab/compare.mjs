// Offline only. Input order is A1 B1 B2 A2, a separate process per leg.
const required = ["fresh", "inspect", "same", "checkpoint", "history", "preview",
  "confirm", "persistence", "restore", "reopen"];
const phases = ["entry_s", "draw_s", "slot_s", "confirm_s", "transition_s"];
const counts = ["matches", "finals_matches", "rallies", "entries", "draws", "slots",
  "confirmed", "finals_admissions", "finals_draws", "finals_confirmed"];

function check(ok, message) {
  if (!ok) throw new Error(message);
}

function number(x, name, integer = false) {
  check(Number.isFinite(x) && x >= 0 && (!integer || Number.isSafeInteger(x)), name);
  return x;
}

function digest(value) {
  return typeof value === "string" && /^[a-f0-9]{64}$/.test(value);
}

function canonical(x) {
  if (Array.isArray(x)) return "[" + x.map(canonical).join(",") + "]";
  if (x !== null && typeof x === "object") {
    return "{" + Object.keys(x).sort().map(k => JSON.stringify(k) + ":" + canonical(x[k])).join(",") + "}";
  }
  return JSON.stringify(x);
}

function paired(values) {
  check(values.length === 4, "Expected four ordered legs");
  const [a1, b1, b2, a2] = values;
  const a = (a1 + a2) / 2;
  const b = (b1 + b2) / 2;
  const direction = b1 > a1 && b2 > a2 ? "both_higher" :
    b1 < a1 && b2 < a2 ? "both_lower" : "mixed_or_tied";
  return {a, b, delta: b - a, pct: a <= 0 ? null : 100 * (b - a) / a,
    aSpread: Math.abs(a1 - a2), bSpread: Math.abs(b1 - b2), direction};
}

function compare(rows) {
  const keys = Object.keys(rows[0]);
  return Object.fromEntries(keys.map(k => [k, paired(rows.map(row => row[k]))]));
}

function recovery(reports) {
  check(reports.length === 4, "Need A1 B1 B2 A2");
  const rows = recoveryRows(reports, ["time", "time", "time", "time"]);
  return {input: reports[0].identity.input, ordinal: reports[0].identity.source.ordinal, metrics: compare(rows)};
}

function recoveryRows(reports, modes) {
  check(reports.length === modes.length, "Unexpected report count");
  const ref = reports[0].identity;
  const keys = [...required];
  if (ref.replay) keys.push("replay");
  if (ref.fork) keys.push("fork", "fork_open");
  const ioKeys = ["read_bytes", "write_bytes", "rchar", "wchar"];
  const withIO = reports.some(r => Object.values(r.samples).some(s => Object.keys(s.process_io ?? {}).length > 0));
  const rows = reports.map(({identity: id, samples, mode}, i) => {
    check(mode === modes[i] && canonical(id) === canonical(ref), "Diagnostic run or different identity");
    check(digest(id.input) && digest(id.target[1]) && digest(id.audit.fingerprint) &&
      id.audit.fingerprint === id.source.checkpoint && id.audit.revision_id === id.source.head[0],
      "Invalid input or checkpoint audit");
    for (const state of [id.source, id.restored]) {
      check([state.head[1], state.ranking, state.lineage, state.checkpoint, state.tour].every(digest),
        "Incomplete Saved identity");
    }
    if (id.replay) {
      check(id.replay.anchor === "not-used" && id.replay.head === id.source.head[0] &&
        Number.isSafeInteger(id.replay.revisions) && id.replay.revisions > 0, "Invalid Replay");
    }
    if (id.fork) {
      check(digest(id.fork.head[1]) && id.fork.checkpoint === id.restored.checkpoint &&
        id.fork.tour === id.restored.tour && id.fork.ranking === id.restored.ranking, "Invalid Fork");
    }
    check(canonical(Object.keys(samples).sort()) === canonical([...keys].sort()), "Unexpected phases");
    const result = {};
    let peak = 0;
    for (const k of keys) {
      const row = samples[k];
      for (const field of ["wall", "cpu"]) result[k + "_" + field + "_s"] = number(row[field], k);
      if (k === "persistence") continue;
      if (withIO) {
        for (const field of ioKeys) {
          result[k + "_io_" + field] = number(row.process_io?.[field], k + ": " + field, true);
        }
      }
      peak = Math.max(peak, number(row.peak_kib, k, true));
      result[k + "_rss_delta_kib"] = number(row.rss_kib, k, true) - number(row.start_kib, k, true);
    }
    result.ready_wall_s = result.fresh_wall_s + result.inspect_wall_s;
    result.process_peak_kib = peak;
    return result;
  });
  return rows;
}

function weeks(source) {
  const rows = source.trim().split(/\r?\n/).map(line => JSON.parse(line));
  for (const [i, row] of rows.entries()) {
    for (const k of [...counts, "ordinal", "week", "season", "rss_kb", "db_bytes", "wal_bytes", "shm_bytes"])
      number(row[k], k, true);
    for (const k of [...phases, "wall_s", "cpu_total_s", "preview_s", "execute_s", "save_s"])
      number(row[k], k);
    check(typeof row.head_id === "string" && row.head_id.length && digest(row.head_root), "Missing head");
    check(row.week >= 1 && row.week <= 61 && row.ordinal === 61 * row.season + row.week - 1,
      "Expected FAX W61");
    check(i === 0 || row.ordinal === rows[i-1].ordinal + 1, "Duplicate, unordered or missing week");
    check(row.matches + row.finals_matches === 0 ? row.rallies === 0 : row.rallies > 0, "Rally coverage");
    check(row.rss_kb > 0 && row.db_bytes > 0, "Missing RSS or DB sample");
  }
  return rows;
}

function seasonMetrics(rows) {
  const first = rows[0], last = rows.at(-1);
  const sum = k => rows.reduce((v, row) => v + row[k], 0);
  const out = {};
  for (const k of [...counts, ...phases, "wall_s", "cpu_total_s", "preview_s", "execute_s", "save_s"])
    out[k] = sum(k);
  out.other_s = out.wall_s - phases.reduce((total, k) => total + out[k], 0);
  out.played = out.matches + out.finals_matches;
  if (out.played) out.slot_s_per_match = out.slot_s / out.played;
  if (out.rallies) out.slot_s_per_rally = out.slot_s / out.rallies;
  out.writer_bytes = rows.reduce((v, r) => v + number(r.serial_delta.bytes ?? 0, "bytes", true), 0);
  out.writer_calls = rows.reduce((v, r) => v + number(r.serial_delta.calls ?? 0, "calls", true), 0);
  out.writer_fallbacks = rows.reduce((v, r) => v + number(r.serial_delta.fallback ?? 0, "fallback", true), 0);
  out.active_editions_max = Math.max(...rows.map(r => number(r.runtime.active_editions_len, "editions", true)));
  out.rss_end_kib = last.rss_kb;
  out.rss_max_sample_kib = Math.max(...rows.map(r => r.rss_kb));
  out.rss_change_kib = last.rss_kb - first.rss_kb;
  out.db_end_bytes = last.db_bytes;
  out.wal_end_bytes = last.wal_bytes;
  out.wal_max_bytes = Math.max(...rows.map(r => r.wal_bytes));
  const footprint = r => r.db_bytes + r.wal_bytes + r.shm_bytes;
  out.footprint_end_bytes = footprint(last);
  out.footprint_change_bytes = footprint(last) - footprint(first);
  return out;
}

function endurance(sources) {
  check([1, 4].includes(sources.length), "Need one JSONL stream or four ordered streams");
  const data = sources.map(weeks);
  const first = data[0];
  const fields = ["ordinal", "head_id", "head_root", ...counts];
  for (const leg of data.slice(1)) {
    check(leg.length === first.length, "Different week coverage");
    leg.forEach((row, i) => check(fields.every(k => row[k] === first[i][k]),
      "Saved or workload divergence at " + first[i].ordinal));
  }
  const groups = [];
  for (let i = 0; i < first.length;) {
    const start = first[i];
    let end = i + 1;
    while (end < first.length && first[end].season === start.season) end++;
    const rows = data.map(leg => seasonMetrics(leg.slice(i, end)));
    groups.push({season: start.season, from: start.week, through: first[end-1].week,
      full: end - i === 61, metrics: rows.length === 1 ? rows[0] : compare(rows)});
    i = end;
  }
  // S0 is preparation. A partial interval or gap cannot anchor a season trend.
  const trendKeys = ["wall_s", "cpu_total_s", "save_s", "transition_s", "played", "rallies",
    "slot_s_per_rally", "rss_end_kib", "footprint_end_bytes", "writer_bytes"];
  for (let i = 1; i < groups.length; i++) {
    const prev = groups[i-1], curr = groups[i];
    if (!prev.full || !curr.full || prev.season === 0) continue;
    curr.changeFromPrevious = {};
    for (const k of trendKeys) {
      if (!(k in prev.metrics && k in curr.metrics)) continue;
      const from = prev.metrics[k], to = curr.metrics[k];
      curr.changeFromPrevious[k] = data.length === 1 ? to - from : {a: to.a - from.a, b: to.b - from.b};
    }
  }
  return groups;
}

function overview(reports) {
  check(reports.length === 4, "Need A1 B1 B2 A2");
  const ref = reports[0].identity;
  check(digest(ref.input) && digest(ref.source.head[1]) && digest(ref.visible.projection) &&
    number(ref.visible.editions, "editions", true) > 0 && Array.isArray(ref.visible.omitted_counts) &&
    ref.visible.omitted_counts.length === 2, "Incomplete projection identity");
  number(ref.visible.contribution_rows, "contribution rows", true);
  for (const n of ref.visible.omitted_counts) number(n, "omitted", true);
  const indices = reports[1].season_indices;
  check(Array.isArray(indices) && indices.length > 0 && indices.length <= ref.visible.editions &&
    indices.every((n, i) => Number.isSafeInteger(n) && n >= 0 && (!i || n > indices[i-1])) &&
    canonical(indices) === canonical(reports[2].season_indices) &&
    digest(reports[1].catalogue_digest) && reports[1].catalogue_digest === reports[2].catalogue_digest,
    "Changed or invalid season catalogue");
  const details = [];
  const rows = reports.map(({mode, identity, deferred, samples}, i) => {
    check(mode === "overview" && canonical(identity) === canonical(ref), "Different Saved input or visible history");
    check(deferred === (i === 1 || i === 2), "Expected eager, deferred, deferred, eager");
    const seasonKeys = deferred ? indices.map((_, n) => "season_" + n) : [];
    const expected = ["fresh", "inspect", ...seasonKeys];
    if (deferred) expected.push("repeat_detail");
    check(canonical(Object.keys(samples).sort()) === canonical(expected.sort()), "Incomplete overview timings");
    const seasons = seasonKeys.map(k => samples[k]);
    const initial = [samples.fresh, samples.inspect];
    const expanded = [...initial, ...seasons];
    const sum = (parts, field) => parts.reduce((v, sample) => v + number(sample[field], field), 0);
    const traffic = parts => parts.reduce((v, sample) =>
      v + number(sample.counters.bytes_read ?? 0, "L5 bytes", true), 0);
    if (deferred) {
      details.push({first_detail_s: sum(seasons.slice(0, 1), "wall"),
        all_details_s: sum(seasons, "wall"), repeat_detail_s: sum([samples.repeat_detail], "wall"),
        detail_read_bytes: traffic(seasons)});
    }
    return {
      open_s: sum([samples.fresh], "wall"), overview_s: sum([samples.inspect], "wall"),
      ready_s: sum(initial, "wall"), expanded_s: sum(expanded, "wall"),
      ready_cpu_s: sum(initial, "cpu"), expanded_cpu_s: sum(expanded, "cpu"),
      overview_read_bytes: traffic([samples.inspect]), expanded_read_bytes: traffic(expanded),
    };
  });
  return {input: ref.input, projection: ref.visible.projection, editions: ref.visible.editions,
    seasons: indices, metrics: compare(rows), deferred_details: details};
}

// Keep uninstrumented wall samples separate from cProfile calls and writer diagnostics.
function encodingPhase(controls, profile, observed) {
  const count = v => number(v, "Invalid counter", true);
  const counters = profile.counters;
  for (const sample of [...controls, ...(observed ? [observed] : [])]) {
    for (const key of ["bytes_read", "blobs_read", "calls", "bytes", "models", "fallback"]) {
      check(count(sample.counters[key] ?? 0) === count(counters[key] ?? 0), "Traffic changed: " + key);
    }
  }
  const functions = {};
  for (const name of ["model_validate_json", "model_dump", "_decode_event", "validate_event",
      "validate_event_hash", "validate_transition", "validate_rally_log_result", "model_sha256",
      "canonical_sha256", "_event_hash", "_transition_hash"]) {
    const rows = Object.entries(profile.profile).filter(([key]) => key.endsWith(":" + name));
    if (!rows.length) continue;
    // Keep distinct call sites separate. Inclusive times overlap.
    for (const [site, data] of rows) {
      check(Array.isArray(data) && data.length === 3 && count(data[0]) > 0, "Invalid profile");
      functions[site] = {calls: data[0], own_s: number(data[1], site), inclusive_s: number(data[2], site)};
    }
  }
  const result = {clean_wall_s: controls.map(r => number(r.wall, "time")),
    logical_read_bytes: count(counters.bytes_read ?? 0), sqlite_body_bytes: count(profile.packed_bytes ?? 0),
    store_writer_bytes: count(counters.bytes ?? 0), store_writer_calls: count(counters.calls ?? 0), functions};
  if (!observed) return result;
  const e = observed.encoding;
  check(e?.capacity_per_kind === 4096, "Missing or incompatible hash observer");
  for (const kind of ["rally", "timeline", "stamina"]) {
    const h = e.hashes[kind];
    const repeats = count(h.same_phase) + count(h.earlier_phase);
    check(repeats + count(h.evictions) <= count(h.calls), "Impossible repeat count");
  }
  for (const kind of ["model", "generic"]) {
    const w = e.writers[kind];
    const accepted = count(w.attempts) - count(w.misses);
    check(accepted >= 0 && (accepted ? count(w.bytes) >= accepted : count(w.bytes) === 0),
      "Impossible writer traffic");
  }
  const models = count(counters.models ?? 0);
  const {model, generic} = e.writers;
  check(models <= result.store_writer_calls && model.attempts - model.misses >= models &&
    generic.attempts - generic.misses >= result.store_writer_calls - models &&
    generic.misses >= count(counters.fallback ?? 0) && model.bytes + generic.bytes >= result.store_writer_bytes,
    "Store activity missing from process writer probe");
  return {...result, encoding: e};
}

function adminEncoding(book, admin) {
  check(book.sources.final.src === admin.sources.A.src &&
    admin.sources.B.commit === "e9a7f92daa49483af54d4f27fdf0ce587c1f0cdc", "Expected #2350");
  const cases = ["career166", "wide166"].map(key => {
    const id = admin.identities[key];
    check(id.ordinal === 166 && id.players === (key === "career166" ? 72 : 160) &&
      digest(id.input) && id.input === book.identities[id.players + "-166"].input, "Input drift");
    const {legs} = admin.series.final[key];
    const stages = {};
    for (const phase of ["first", "repeat", "reopened", "restored"]) {
      const [status, bytes, body, projection] = id.responses[phase];
      check(status === 200 && number(bytes, phase, true) > 0 && digest(body) && digest(projection),
        "Incomplete HTTP witness");
      const sample = arm => encodingPhase([legs[arm+"1"].samples[phase], legs[arm+"2"].samples[phase]],
        admin.diagnostics["prof"+arm+"-"+key][phase]);
      const a = sample("A"), b = sample("B");
      stages[phase] = {a, b, wall: paired([a.clean_wall_s[0], ...b.clean_wall_s, a.clean_wall_s[1]])};
    }
    return {input: id.input, players: id.players, stages};
  });
  return {scope: "archived_HTTP_shared_identity", a: admin.sources.A.commit, b: admin.sources.B.commit, cases};
}

function encoding(reports) {
  if (reports.length === 2 && reports[0].sources) return adminEncoding(...reports);
  if (reports.length === 1) {
    // #2348 stores one common identity per input. The first profile also ran
    // Replay before Restore. Use only the earlier phases common to all depths.
    const book = reports[0];
    const commit = book.sources.final.commit;
    check(commit === "fef139a58e0b465b76a5b03f97e88ba1737f4462" &&
      book.series.final.B === "final" && book.order.join() === "A1,B1,B2,A2", "Expected #2348 final");
    const cases = [10, 62, 166].map(ordinal => {
      const key = "72-" + ordinal;
      const id = book.identities[key];
      const legs = book.series.final.legs[key];
      check(id.source.ordinal === ordinal && id.players === 72 &&
        id.run === book.identities["72-10"].run, "Mixed career");
      const controls = [legs.B1, legs.B2];
      recoveryRows(controls.map(samples => ({mode: "time", identity: id, samples})), ["time", "time"]);
      const profile = book.diagnostics.profile[key].B;
      const stages = {};
      for (const phase of ["fresh", "inspect", "same", "checkpoint", "history"]) {
        stages[phase] = encodingPhase(controls.map(c => c[phase]), profile[phase]);
      }
      return {ordinal, input: id.input, db_bytes: number(id.size, "DB size", true), closed_events: number(id.events[0], "closed events", true), stages};
    });
    return {scope: "archived_W52_shared_identity", commit, cases};
  }
  recoveryRows(reports, ["time", "profile", "encoding"]);
  const [clean, profile, probe] = reports;
  const context = clean.writer_context;
  check(digest(context?.binary) && typeof context.python === "string" && context.python.length &&
    [context.models, context.verify, context.deferred].every(v => typeof v === "boolean") &&
    reports.every(r => canonical(r.writer_context) === canonical(context)), "Inconsistent writer context");
  const stages = {};
  // Python writes sorted keys. Replay precedes Restore. Persistence is nested.
  const order = ["fresh", "inspect", "same", "checkpoint", "history", "replay",
    "preview", "confirm", "restore", "reopen", "fork", "fork_open"];
  const sizes = {rally: 0, timeline: 0, stamina: 0};
  for (const key of order) {
    if (!Object.hasOwn(clean.samples, key)) continue;
    stages[key] = encodingPhase([clean.samples[key]], profile.samples[key], probe.samples[key]);
    const e = stages[key].encoding;
    for (const kind of Object.keys(sizes)) {
      const h = e.hashes[kind];
      const added = h.calls - h.same_phase - h.earlier_phase;
      const total = sizes[kind] + added;
      check(h.earlier_phase <= sizes[kind] && h.evictions === Math.max(0, total - e.capacity_per_kind),
        "Inconsistent observer history");
      sizes[kind] = total - h.evictions;
    }
  }
  return {scope: "recovery_diagnostics", writer_context: context, input: clean.identity.input, ordinal: clean.identity.source.ordinal, stages};
}

export {encoding, endurance, overview, recovery};
