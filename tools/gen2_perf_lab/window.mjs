import {memory} from "./memory.mjs";

function check(ok, field) {
  if (!ok) throw new Error("Window evidence mismatch: " + field);
}

const count = n => Number.isSafeInteger(n) && n >= 0;
const hash = s => typeof s === "string" && /^[0-9a-f]{64}$/.test(s);
const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
const mean = xs => xs.reduce((a,b) => a+b, 0) / xs.length;

function archive(entry, recovery) {
  check(entry.candidate === "0afaadc580cdb680911600511470b3b31c66028e" &&
    same(entry.order, ["A01","B01","B02","A02"]), "entry build");
  const history = memory([recovery]);
  const rows = history.w61_72.map(({ordinal, window, closed, input}) => {
    const matches = entry.windows.filter(w => w.input === input);
    const id = recovery.identities["72-" + ordinal];
    const w = matches[0];
    check(matches.length === 1 && hash(input) && w.run === id.run && w.branch === id.branch &&
      w.players === 72 && w.ordinal === ordinal && w.editions === 11 && w.closed["cp.events"] === closed &&
      same(w.source,id.source.head) && w.saved.rows.length === 3 && count(w.prior_slots), "source");
    const timing = [w.timing.B01,w.timing.B02];
    const stages = timing.map(leg => {
      check(same(leg.samples.map(s => s.stage), ["decide","decide","draw"]) &&
        same(leg.samples.at(-1).head,w.saved.head), "stages");
      return leg.samples.map((s,i) => {
        check(hash(s.head[1]) && same(s.head,timing[0].samples[i].head) &&
          count(s.peak_kib) && s.peak_kib > 0 && !s.profile && !s.sql, "command evidence");
        const values = [s.delta.bytes_read ?? 0,s.delta.blobs_read ?? 0,s.delta.bytes,s.delta.calls];
        check(values.every(count), "entry volume");
        return values;
      });
    });
    check(same(...stages), "entry counter drift");
    const group = recovery.series[ordinal === 22 ? "final" : "extra"].legs["72-" + ordinal];
    const legs = [group.B1,group.B2];
    const phases = {};
    const prevPeak = [0,0];
    for (const phase of ["fresh","inspect","same","restore","reopen"]) {
      const pair = legs.map(l => l[phase]);
      check(pair.every(p => [p.start_kib,p.rss_kib,p.peak_kib].every(n => count(n) && n > 0)),
        "RSS samples");
      const peak = mean(pair.map(p => p.peak_kib));
      for (const [i,p] of pair.entries()) {
        check(p.peak_kib >= prevPeak[i], "cumulative peak");
        prevPeak[i] = p.peak_kib;
      }
      phases[phase] = {start_kib: mean(pair.map(p => p.start_kib)),
        end_kib: mean(pair.map(p => p.rss_kib)), cumulative_peak_kib: peak,
        delta_kib: mean(pair.map(p => p.rss_kib - p.start_kib))};
    }
    return {ordinal, input, window, closed, prior_slots: w.prior_slots,
      entry: {peak_through_draw_kib: mean(timing.map(l => Math.max(...l.samples.map(s => s.peak_kib)))),
        stages: stages[0].map(([read_bytes,blobs,writer_bytes,calls],i) =>
          ({stage: timing[0].samples[i].stage,read_bytes,blobs,writer_bytes,calls}))},
      recovery: phases};
  });
  return {scope: "historical_same_inputs_separate_processes", entry: entry.candidate,
    recovery: history.source, rows};
}

const objects = ["event","match","result","rally","timeline","stamina"];
const names = ["played_continuations","week_events",
  ...["calendar_global_slot_service","calendar_global_slots","calendar_groups"]
    .map(x => x+".group_resolved_matches")];

function live(control, probe) {
  const clean = ({observer,initial,sample_index,steps,...context}) =>
    ({context, steps: steps.map(({phases,...header}) => header)});
  check(control.observer === false && probe.observer === true && same(clean(control),clean(probe)) &&
    control.steps.every(s => !s.phases) && hash(probe.input) && hash(probe.binary) &&
    probe.settings.SQUASH_GEN2_SLOT_WORKERS === "1" && probe.settings.SQUASH_GEN2_MATCH_WORKERS === "0",
    "control or Saved history");
  const valid = id => id.length === 5 && /^rev-[0-9]{6}$/.test(id[0]) && id.slice(1,4).every(hash);
  let head = probe.start;
  const index = probe.sample_index;
  check(valid(head) && head[4] === 8 && count(index) && probe.initial.closed <= index &&
    probe.initial.closed + probe.initial.window > index && same(probe.initial.live, objects),
    "source witness");
  check(typeof probe.run === "string" && probe.run.length && typeof probe.branch === "string" &&
    probe.branch.length && probe.python && probe.initial.saved_is_working, "environment");
  let previous = probe.initial;
  let retiredAt = null;
  const totals = {}, snapshots = [];
  function sample(state, step, phase) {
    check([state.closed,state.window,state.saved_window,state.digests,state.memo_entries,state.memo_bytes]
      .every(count) && state.closed >= previous.closed && state.retired === (state.closed > index) &&
      typeof state.memo_present === "boolean" && (state.memo_present || !(state.memo_bytes || state.memo_entries)) &&
      typeof state.saved_is_working === "boolean" &&
      (!state.saved_is_working || state.window === state.saved_window) &&
      (phase === "execute" || state.saved_is_working) &&
      state.live.every(k => previous.live.includes(k)) && new Set(state.live).size === state.live.length,
      "window or lifetime");
    if (state.retired && !retiredAt) retiredAt = {step,phase};
    snapshots.push({step,phase,...state});
    previous = state;
  }
  sample(probe.initial,-1,"initial");
  const commands = new Set();
  for (const [i,row] of probe.steps.entries()) {
    const next = row.after;
    check(same(row.before,head) && valid(next) && Number(next[0].slice(4)) === Number(head[0].slice(4))+1 &&
      next[4] === head[4] + Number(row.action === "transition") && head[4] < 10 &&
      ["resolve-live-entry","next-slot","confirm-result","transition"].includes(row.action) &&
      (row.action === "next-slot" ? typeof row.played === "boolean" : row.played === undefined) &&
      typeof row.command === "string" && row.command.length && !commands.has(row.command), "revision chain");
    commands.add(row.command);
    for (const phase of ["preview","execute","save"]) {
      const {state,metrics} = row.phases[phase];
      check((phase !== "preview" || state.window === previous.window) &&
        (phase === "execute" && row.action === "transition" || state.closed === previous.closed) &&
        (phase !== "execute" || state.saved_window === previous.saved_window) &&
        (phase !== "save" || state.window === previous.window), "step boundary");
      sample(state,i,phase);
      for (const [key,m] of Object.entries(metrics)) {
        check(names.includes(key) && [m.calls,m.items,m.max_items,m.inclusive_ns].every(count) &&
          m.calls > 0 && m.max_items <= m.items && m.items <= m.calls*m.max_items, "projection counts");
        const id = row.action+"/"+phase+"/"+key;
        const t = totals[id] ??= {calls:0,items:0,max_items:0,inclusive_ns:0};
        t.calls += m.calls;
        t.items += m.items;
        t.max_items = Math.max(t.max_items,m.max_items);
        t.inclusive_ns += m.inclusive_ns;
      }
    }
    head = next;
  }
  check(head[4] === 10 && probe.steps.some(s => s.played) &&
    names.slice(0,2).every(name => totals["next-slot/preview/"+name]?.items > 0) &&
    Object.keys(totals).some(k => k.startsWith("next-slot/") && k.endsWith("group_resolved_matches")),
    "missing slot coverage");
  return {scope:"same_fixture_diagnostic", input:probe.input, head, totals, snapshots,
    retiredAt, surviving_after_retirement: retiredAt ? previous.live : null};
}

function windows(a,b) {
  return a.windows ? archive(a,b) : live(a,b);
}

export {windows};
