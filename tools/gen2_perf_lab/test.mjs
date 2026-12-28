import {readFileSync} from "node:fs";
import {encoding, endurance, overview, recovery} from "./compare.mjs";

function regressionTests(archive, admin) {
  let passed = 0;
  function expect(ok) {
    if (!ok) throw new Error("Assertion " + (passed + 1));
    passed++;
  }
  function rejects(fn) {
    try { fn(); } catch { expect(true); return; }
    throw new Error("Expected rejection");
  }
  function clone(x) { return JSON.parse(JSON.stringify(x)); }
  // Old archive has one shared identity per case. This exercises the parser,
  // not independent verification of the original four measurements.
  const cases = [];
  for (const {legs} of Object.values(archive.series)) {
    for (const [key, samples] of Object.entries(legs)) {
      cases.push(archive.order.map(k => ({mode: "time", identity: archive.identities[key], samples: samples[k]})));
    }
  }
  expect(cases.length === 20);
  for (const reports of cases) expect(recovery(reports).metrics.ready_wall_s.b > 0);
  const one = cases[0];
  function bad(edit) {
    const copy = clone(one);
    edit(copy[1]);
    rejects(() => recovery(copy));
  }
  bad(x => { x.identity.target[1] = "0".repeat(64); });
  bad(x => { x.mode = "profile"; });
  bad(x => { delete x.samples.inspect; });
  bad(x => { x.samples.fresh.wall = NaN; });
  bad(x => { x.samples.reopen.cpu = -1; });
  bad(x => { x.samples.fresh.process_io = {rchar: 1}; });
  bad(x => { x.samples.inspect.process_io = {read_bytes: 1}; });
  const extended = clone(one);
  for (const r of extended) {
    r.identity.fork = {...r.identity.restored, head: ["forked", "a".repeat(64)]};
    r.identity.replay = {head: r.identity.source.head[0], revisions: 39, anchor: "not-used"};
    r.samples.fork = r.samples.fork_open = r.samples.replay = r.samples.reopen;
  }
  expect(recovery(extended).metrics.fork_wall_s.a > 0);
  for (const r of extended) r.identity.replay.anchor = "short";
  rejects(() => recovery(extended));

  function week(ordinal) {
    return {ordinal, season: Math.floor(ordinal / 61), week: ordinal % 61 + 1,
      matches: 3, finals_matches: 1, rallies: 222, entries: 0, draws: 0, slots: 1, confirmed: 0,
      finals_admissions: 0, finals_draws: 0, finals_confirmed: 0, head_id: "r" + ordinal,
      head_root: "b".repeat(64), rss_kb: 10 + ordinal, wall_s: 6, cpu_total_s: 4, preview_s: 1,
      execute_s: 2, save_s: 1, entry_s: 0, draw_s: 0, slot_s: 4, confirm_s: 0, transition_s: 1,
      serial_delta: {bytes: 10}, runtime: {active_editions_len: 1},
      db_bytes: 4096, wal_bytes: 1024, shm_bytes: 512};
  }
  const lines = rows => rows.map(x => JSON.stringify(x)).join("\n");
  const stream = lines(Array.from({length: 62}, (_, i) => week(i + 61)));
  const [full, part] = endurance([stream]);
  expect(full.full && !part.full && full.metrics.slot_s_per_match === 1);
  expect(full.metrics.other_s === 61 && full.metrics.rss_change_kib === 60);
  expect(full.metrics.footprint_end_bytes === 5632 && part.metrics.writer_bytes === 10);
  const a = lines([week(1)]);
  const b = lines([{...week(1), save_s: 1.5}]);
  const diff = endurance([a, b, b, a])[0].metrics;
  expect(diff.save_s.pct === 50 && diff.save_s.direction === "both_higher");
  expect(diff.draw_s.pct === null && diff.draw_s.direction === "mixed_or_tied");
  rejects(() => endurance([lines([week(1), week(1)])]));
  rejects(() => endurance([lines([week(1), week(3)])]));
  rejects(() => endurance([a, b, a, stream]));
  rejects(() => endurance([a, b, a, lines([{...week(1), head_root: "c".repeat(64)}])]));
  rejects(() => endurance([lines([{...week(1), rallies: 0}])]));
  const falling = lines([week(1), {...week(2), rss_kb: 9}]);
  expect(endurance([falling, falling, falling, falling])[0].metrics.rss_change_kib.pct === null);
  const history = lines(Array.from({length: 183}, (_, i) => week(i)));
  const [setup, first, next] = endurance([history]);
  expect(!setup.changeFromPrevious && !first.changeFromPrevious && !part.changeFromPrevious);
  expect(next.changeFromPrevious.rss_end_kib === 61);
  expect(endurance([history, history, history, history])[2].changeFromPrevious.rallies.b === 0);
  const panel = one.map(({identity}, i) => {
    const deferred = i === 1 || i === 2;
    const sample = wall => ({wall, cpu: wall, counters: {bytes_read: 10}});
    const samples = {fresh: sample(2), inspect: sample(deferred ? 1 : 7)};
    if (deferred) Object.assign(samples, {season_0: sample(3), season_1: sample(4), repeat_detail: sample(0.5)});
    const visible = {projection: "d".repeat(64), editions: 3, omitted_counts: [5, 1], contribution_rows: 8};
    const catalog = deferred ? {season_indices: [0, 1], catalogue_digest: "a".repeat(64)} : {};
    return {mode: "overview", identity: {...identity, visible}, deferred, samples, ...catalog};
  });
  const result = overview(panel);
  expect(result.metrics.ready_s.a === 9 && result.metrics.ready_s.b === 3);
  expect(result.metrics.expanded_s.b === 10 && result.deferred_details[0].all_details_s === 7);
  expect(result.metrics.expanded_read_bytes.b === 40 && result.deferred_details[1].repeat_detail_s === 0.5);
  rejects(() => overview(panel.slice(0, 3)));
  rejects(() => overview([...panel].sort((a, b) => Number(a.deferred) - Number(b.deferred))));
  for (const edit of [
    r => { r.identity.visible.projection = "0".repeat(64); },
    r => { r.identity.visible.omitted_counts[0]++; },
    r => { delete r.samples.season_1; },
    r => { r.samples.inspect.wall = -1; },
    r => { r.mode = "profile"; },
    r => { r.samples.season_1 = r.samples.season_0; delete r.samples.season_0; },
  ]) {
    const changed = clone(panel);
    edit(changed[1]);
    rejects(() => overview(changed));
  }
  const truncated = clone(panel);
  for (const r of truncated) delete r.samples.season_1;
  rejects(() => overview(truncated));
  const drift = clone(panel);
  drift[2].catalogue_digest = "b".repeat(64);
  rejects(() => overview(drift));
  const invalid = clone(panel);
  for (const r of invalid) r.identity.visible.contribution_rows = -1;
  rejects(() => overview(invalid));
  const depths = encoding([archive]).cases;
  expect(depths.map(r => r.ordinal).join() === "10,62,166");
  expect(depths.map(r => r.stages.inspect.store_writer_bytes).join() === "26616292,52868868,108628405");
  for (const row of depths) {
    const calls = Object.entries(row.stages.inspect.functions)
      .find(([k]) => k.endsWith(":_decode_event"))[1].calls;
    expect(calls === row.closed_events);
    expect(row.stages.inspect.clean_wall_s.length === 2);
    expect(!("restore" in row.stages));
  }
  const http = encoding([archive, admin]).cases;
  expect(http.length === 2);
  for (const {stages} of http) {
    expect(stages.first.wall.direction === "both_lower");
    expect(stages.first.b.store_writer_bytes > stages.first.a.store_writer_bytes);
    expect(stages.first.a.logical_read_bytes === stages.first.b.logical_read_bytes);
    expect(stages.reopened.b.logical_read_bytes > stages.repeat.b.logical_read_bytes);
  }
  const changedAdmin = clone(admin);
  changedAdmin.identities.career166.input = "a".repeat(64);
  rejects(() => encoding([archive, changedAdmin]));
  const drifted = clone(archive);
  drifted.diagnostics.profile["72-62"].B.inspect.counters.bytes++;
  rejects(() => encoding([drifted]));
  // Real controls and profile, synthetic hash counters for the new mode.
  const key = "72-62";
  const legs = archive.series.final.legs[key];
  const triple = ["time", "profile", "encoding"].map((mode, i) => ({
    mode, identity: archive.identities[key],
    writer_context: {models: false, verify: false, deferred: false, python: "test", binary: "f".repeat(64)},
    samples: [legs.B1, archive.diagnostics.profile[key].B, clone(legs.B2)][i],
  }));
  for (const [phase, row] of Object.entries(triple[2].samples)) {
    if (phase === "persistence") continue;
    const hashes = {};
    for (const kind of ["rally", "timeline", "stamina"]) {
      hashes[kind] = {calls: 3, same_phase: 1, earlier_phase: 0, evictions: 0};
    }
    row.encoding = {capacity_per_kind: 4096, hashes, writers: {
      model: {attempts: 1, misses: 1, bytes: 0},
      generic: {attempts: row.counters.calls ?? 0, misses: 0, bytes: row.counters.bytes ?? 0},
    }};
  }
  const output = encoding(triple);
  expect(output.stages.inspect.clean_wall_s[0] === legs.B1.inspect.wall);
  expect(output.stages.fresh.encoding.hashes.rally.calls === 3);
  expect(!("persistence" in output.stages));
  rejects(() => recovery([...triple, triple[0]]));
  rejects(() => encoding(triple.slice(0, 2)));
  rejects(() => encoding([triple[1], triple[0], triple[2]]));
  for (const edit of [
    r => r[2].identity.source.ordinal++,
    r => r[2].writer_context.deferred = true,
    r => r[1].writer_context.binary = "e".repeat(64),
    r => r[1].samples.inspect.counters.bytes_read++,
    r => delete r[2].samples.reopen.encoding,
    r => r[2].samples.fresh.encoding.capacity_per_kind--,
    r => r[2].samples.fresh.encoding.hashes.timeline.same_phase = 4,
    r => r[2].samples.fresh.encoding.hashes.rally.earlier_phase = -1,
    r => r[2].samples.fresh.encoding.hashes.rally.earlier_phase = 1,
    r => r[2].samples.history.encoding.hashes.rally.evictions = 1,
    r => r[2].samples.inspect.encoding.writers.model.misses++,
    r => r[2].samples.inspect.encoding.writers.generic.bytes--,
    r => r[2].samples.inspect.encoding.writers.generic.attempts--,
    r => r.forEach(leg => leg.samples.inspect.counters.models = 1),
    r => r.forEach(leg => leg.samples.inspect.counters.fallback = 1),
    r => r[1].samples.inspect.profile["main.py:472:model_dump"][0] = 0,
  ]) {
    const changed = clone(triple);
    edit(changed);
    rejects(() => encoding(changed));
  }
  return passed;
}

const path = new URL("../../docs/testing/results/gen2_recovery_2348.json", import.meta.url);
const admin = new URL("../../docs/testing/results/gen2_admin_2350.json", import.meta.url);
console.log(regressionTests(...[path, admin].map(p => JSON.parse(readFileSync(p, "utf8")))), "checks passed");
