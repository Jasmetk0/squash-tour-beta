import {recovery} from "./compare.mjs";

function check(ok, field) {
  if (!ok) throw new Error("Invalid memory evidence: " + field);
}

const count = n => Number.isSafeInteger(n) && n >= 0;
const positive = n => count(n) && n > 0;
const hash = v => typeof v === "string" && /^[a-f0-9]{64}$/.test(v);
const equal = (a, b) => JSON.stringify(a) === JSON.stringify(b);

function archive(book) {
  check(book.sources.final.commit === "fef139a58e0b465b76a5b03f97e88ba1737f4462" &&
    book.order.join() === "A1,B1,B2,A2", "expected #2348");
  function series(players, ordinals) {
    const run = book.identities[players + "-" + ordinals[0]].run;
    return ordinals.map(ordinal => {
      const key = players + "-" + ordinal;
      const id = book.identities[key];
      const group = players === 160 ? "wide" : [42, 114].includes(ordinal) ? "extra" : "final";
      check(id.run === run && id.players === players && id.source.ordinal === ordinal &&
        id.events.length === 2 && id.events.every(count) && id.audit.events === id.events[0] + id.events[1] &&
        positive(id.size) && book.series[group].B === "final", "mixed archive input");
      const legs = book.series[group].legs[key];
      // The archive stores one agreed identity per input. Reuse its timing validation.
      const {metrics} = recovery(book.order.map(leg => ({mode: "time", samples: legs[leg], identity: id})));
      const rss = {};
      for (const phase of ["fresh", "inspect", "restore", "reopen"]) {
        rss[phase] = [legs.B1, legs.B2].map(leg => leg[phase].rss_kib);
      }
      const result = {ordinal, input: id.input, db_bytes: id.size, closed: id.events[0],
        window: id.events[1], clean_rss_kib: rss, mean_process_peak_kib: metrics.process_peak_kib.b};
      if (key === "72-22" || key === "72-166") {
        const profile = book.diagnostics.alloc[key].B;
        result.alloc = {};
        for (const phase of ["fresh", "inspect", "checkpoint", "restore", "reopen"]) {
          const row = profile[phase];
          const pair = row.live_peak_bytes;
          check(Array.isArray(pair) && pair.length === 2 && pair.every(count) && pair[1] >= pair[0],
            "allocation sample");
          for (const field of ["bytes_read", "blobs_read", "bytes", "calls"]) {
            const n = row.counters[field] ?? 0;
            check(count(n) && [legs.B1, legs.B2].every(l => (l[phase].counters[field] ?? 0) === n),
              "allocation workload");
          }
          result.alloc[phase] = {live_bytes: pair[0], peak_bytes: pair[1], peak_minus_live_bytes: pair[1]-pair[0]};
        }
      }
      return result;
    });
  }
  return {scope: "historical_final_B", source: book.sources.final.commit,
    w52_72: series(72, [10,62,114,166]), w52_160: series(160, [10,62,114,166]),
    w61_72: series(72, [22,42])};
}

const watched = ["runtime", "store", "checkpoint", "tour", "last_event", "match_result",
  "rally_log", "timeline_log", "stamina_log"];
const traceKeys = ["traced_start_bytes", "traced_open_bytes", "traced_closed_bytes",
  "traced_after_gc_bytes", "traced_peak_bytes", "tracer_bytes"];

function lifetimes(row) {
  const available = [], atClose = [], afterGC = [], atEnd = [];
  for (const [i, name] of watched.entries()) {
    const status = row.lifetime[name];
    if (i >= 4 && ["absent", "unsupported"].includes(status)) {
      available.push(status);
      continue;
    }
    check(Array.isArray(status) && status.length === 3 && status.every(x => typeof x === "boolean") &&
      (!status[1] || status[0]) && (!status[2] || status[1]), "invalid lifetime: " + name);
    available.push("watched");
    if (status[0]) atClose.push(name);
    if (status[1]) afterGC.push(name);
    if (status[2]) atEnd.push(name);
  }
  return {available, atClose, afterGC, atEnd};
}

function worker(report, traced, released, reference) {
  const r = report.retention;
  check(report.mode === (traced ? "retention" : "retention-rss") && r.schema === "lab.retention.v2" &&
    r.traced === traced && r.release_links === released && positive(r.start_kib) &&
    Array.isArray(r.cycles) && r.cycles.length === 3, "worker order or mode");
  check(equal(report.identity, reference.identity) && equal(r.state, reference.retention.state),
    "environment, saved head or window drift");
  const open = [], closed = [], collected = [], lifetime = [], peaks = [], overhead = [];
  for (const row of r.cycles) {
    const baseline = reference.retention.cycles[0];
    check(count(row.digests) && ["window", "closed"].every(k => count(row[k]) && row[k] === baseline[k]) &&
      row.window === r.state.windows["cp.events"] && count(row.collected) &&
      count(row.frozen_open) && row.frozen_objects === 0, "window or GC state");
    check([row.rss_open_kib, row.rss_closed_kib, row.rss_after_gc_kib].every(positive), "RSS");
    const refs = lifetimes(row);
    check(equal(refs.available, lifetimes(baseline).available), "different observer coverage");
    lifetime.push({atClose: refs.atClose, afterGC: refs.afterGC, atEnd: refs.atEnd});
    check((row.frozen_open > 0) === report.identity.freeze, "GC policy mismatch");
    if (traced) {
      check(positive(row.tracer_bytes) && positive(row.traced_open_bytes) && traceKeys.every(k => count(row[k])) &&
        traceKeys.slice(0, 4).every(k => row[k] <= row.traced_peak_bytes), "trace bounds");
      open.push(row.traced_open_bytes);
      closed.push(row.traced_closed_bytes);
      collected.push(row.traced_after_gc_bytes);
      peaks.push(row.traced_peak_bytes - row.traced_start_bytes);
      overhead.push(row.tracer_bytes);
    } else {
      check(traceKeys.every(k => !Object.hasOwn(row, k)), "traced RSS worker");
      open.push(row.rss_open_kib);
      closed.push(row.rss_closed_kib);
      collected.push(row.rss_after_gc_kib);
    }
  }
  return {unit: traced ? "bytes" : "KiB", open, closed, after_gc: collected, lifetime,
    digest_entries: r.cycles.map(c => c.digests), frozen_open: r.cycles.map(c => c.frozen_open),
    after_gc_cycle3_minus_2: collected[2] - collected[1],
    ...(traced ? {peak_above_start: peaks, tracer_bytes: overhead} : {start: r.start_kib})};
}

function memory(reports) {
  if (reports.length === 1) return archive(reports[0]);
  check([2,4].includes(reports.length), "expected RSS and heap pairs");
  const ref = reports[0];
  const {identity: id, retention: {state}} = ref;
  check([id.input, id.binary, state.head[1], state.checkpoint, state.tour].every(hash) &&
    [id.python, id.system, id.run, id.branch, state.head[0]].every(x => typeof x === "string" && x.length) &&
    positive(id.size) && positive(state.players) && count(state.ordinal) &&
    [id.freeze, state.models, state.verify].every(x => typeof x === "boolean") &&
    Array.isArray(state.head) && state.head.length === 2 &&
    id.settings && Object.hasOwn(id.settings, "G2_CPP_CANONICAL") && Object.values(state.windows).every(count), "worker identity");
  const result = {scope: "post_close", identity: id, state,
    normal: {rss: worker(ref, false, false, ref), heap: worker(reports[1], true, false, ref)}};
  const first = ref.retention.cycles[0];
  result.closed_events = first.closed;
  result.observer = Object.fromEntries(lifetimes(first).available.map((v, i) => [watched[i], v]));
  if (reports.length === 4) {
    result.released = {rss: worker(reports[2], false, true, ref), heap: worker(reports[3], true, true, ref)};
  }
  return result;
}

export {memory};
