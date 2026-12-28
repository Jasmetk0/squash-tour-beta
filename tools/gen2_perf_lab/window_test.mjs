import {readFileSync} from "node:fs";
import {windows} from "./window.mjs";

function windowTests(entry,recovery) {
  let passed = 0;
  function expect(ok) {
    if (!ok) throw new Error("Window check failed " + (passed+1));
    passed++;
  }
  const copy = x => JSON.parse(JSON.stringify(x));
  function reject(args, edit) {
    const pair = copy(args);
    edit(...pair);
    try { windows(...pair); } catch (e) {
      expect(e.message.startsWith("Window evidence mismatch"));
      return;
    }
    throw new Error("Accepted inconsistent window evidence");
  }
  const {rows} = windows(entry,recovery);
  expect(rows.length === 2);
  expect(rows.map(r => r.window).join() === "31,71");
  expect(rows.every(r => r.entry.stages.map(s => s.blobs).join() === "8,0,22"));
  expect(rows.map(r => r.entry.peak_through_draw_kib).join() === "293448,474550");
  expect(rows.map(r => r.recovery.same.delta_kib).join() === "156726,321290");
  expect(rows[1].recovery.restore.cumulative_peak_kib === 1405238);
  for (const edit of [
    e => e.windows[1].source.reverse(),
    e => e.windows[2].branch = "wrong",
    e => e.windows.push(e.windows[1]),
    e => e.windows[1].timing.B02.samples[2].delta.bytes++,
    e => e.windows[1].timing.B01.samples[0].head.reverse(),
    e => e.windows[2].timing.B02.samples[0].profile = {},
    (_,r) => r.series.extra.legs["72-42"].B1.same.start_kib = 0,
    (_,r) => r.series.extra.legs["72-42"].B1.same.peak_kib = 20,
  ]) reject([entry,recovery],edit);

  // Synthetic counts only. No engine measurements in these reports.
  const hash = "b".repeat(64);
  const head = (n,o) => ["rev-00000"+n, hash, hash, hash, o];
  const initial = {closed:1, window:2, saved_window:2, retired:false, saved_is_working:true,
    live:["event","match","result","rally","timeline","stamina"], digests:1,
    memo_entries:0,memo_bytes:0,memo_present:false};
  const probe = {observer:true,start:head(1,8),sample_index:2,initial,steps:[],
    binary:hash,input:hash,python:"test",run:"test",branch:"test",
    settings:{SQUASH_GEN2_SLOT_WORKERS:"1",SQUASH_GEN2_MATCH_WORKERS:"0"}};
  let state = initial;
  for (const [i,action] of ["next-slot","transition","transition"].entries()) {
    const before = i ? probe.steps[i-1].after : probe.start;
    const row = {action,command:"cmd"+i,before,after:head(i+2,8+i),phases:{}};
    if (!i) row.played = true;
    for (const phase of ["preview","execute","save"]) {
      state = copy(state);
      const metrics = {};
      if (!i && phase === "preview") {
        for (const name of ["played_continuations","week_events","calendar_global_slots.group_resolved_matches"])
          metrics[name] = {calls:2,items:7,max_items:4,inclusive_ns:30};
      }
      if (phase === "execute") {
        state.saved_is_working = false;
        if (i === 1) Object.assign(state,{retired:true,closed:3,window:1});
      }
      if (phase === "save") {
        state.saved_is_working = true;
        state.saved_window = state.window;
        if (state.retired) state.live = [];
      }
      row.phases[phase] = {state,metrics};
    }
    probe.steps.push(row);
  }
  const control = copy(probe);
  control.observer = false;
  delete control.initial;
  delete control.sample_index;
  for (const row of control.steps) delete row.phases;
  const result = windows(control,probe);
  expect(result.snapshots.length === 10);
  expect(result.retiredAt.step === 1 && result.retiredAt.phase === "execute");
  expect(result.surviving_after_retirement.length === 0);
  expect(result.totals["next-slot/preview/week_events"].items === 7);
  const stillActive = copy(probe);
  for (const row of stillActive.steps) {
    for (const {state:s} of Object.values(row.phases)) {
      Object.assign(s,{closed:1,retired:false,live:initial.live,window:2,saved_window:2});
    }
  }
  expect(windows(control,stillActive).surviving_after_retirement === null);
  const retained = copy(probe);
  for (const row of retained.steps) {
    for (const {state:s} of Object.values(row.phases)) if (!s.live.length) s.live = ["rally"];
  }
  expect(windows(control,retained).surviving_after_retirement.join() === "rally");
  for (const edit of [
    c => c.input = "a".repeat(64),
    c => c.settings.SQUASH_GEN2_SLOT_WORKERS = "2",
    c => c.steps[0].after[1] = "c".repeat(64),
    c => c.steps.pop(),
    c => c.steps[1].phases = {},
    (c,p) => p.steps[2].phases.save.state.live.push("event"),
    (c,p) => p.steps[0].phases.preview.metrics.week_events.items = 9,
    (c,p) => delete p.steps[0].phases.preview.metrics.played_continuations,
    (c,p) => p.steps[1].phases.save.state.retired = false,
    (c,p) => p.steps[1].phases.execute.state.saved_window = 0,
    (c,p) => p.steps[0].phases.preview.state.memo_bytes = 12,
    (c,p) => p.sample_index = 3,
    (c,p) => p.steps[1].phases.execute.state.digests = -1,
    (c,p) => { for (const leg of [c,p]) leg.steps[1].before[2] = "d".repeat(64); },
    (c,p) => { for (const leg of [c,p]) leg.steps[2].command = "cmd0"; },
    (c,p) => { for (const leg of [c,p]) leg.steps[0].played = false; },
  ]) reject([control,probe],edit);
  return passed;
}

const fixture = name => JSON.parse(readFileSync(new URL("../../docs/testing/results/"+name+".json",import.meta.url),"utf8"));
console.log(windowTests(fixture("gen2_entry_draw_2345"),fixture("gen2_recovery_2348")), "window checks passed");
