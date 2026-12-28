import {readFileSync} from "node:fs";
import {endurance, overview, recovery} from "./compare.mjs";

function regressionTests(archive) {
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
  return passed;
}

const path = new URL("../../docs/testing/results/gen2_recovery_2348.json", import.meta.url);
console.log(regressionTests(JSON.parse(readFileSync(path, "utf8"))), "checks passed");
