import {readFileSync} from "node:fs";
import {rally} from "./rally.mjs";

function rallyTests(archive, cup, legacy) {
  let passed = 0;
  function expect(ok) {
    if (!ok) throw new Error("Rally assertion " + (passed + 1));
    passed++;
  }
  function bad(rows, change) {
    const copy = JSON.parse(JSON.stringify(rows));
    change(copy);
    try { rally(copy); } catch (e) { expect(e.message.startsWith("Invalid rally evidence")); return; }
    throw new Error("Invalid rally evidence accepted");
  }
  const {total, cohorts} = rally([archive]);
  expect(cohorts.length === 6 && total.matches === 600);
  expect(total.rallies === 37700 && total.segments === 181563 && total.openings === 2767);
  expect(total.baseline === 256963 && total.candidate === 37700 && total.avoided === 219263);
  expect(cohorts.reduce((sum, c) => sum + c.avoided, 0) === total.avoided);
  bad([archive], r => r[0].scenarios.pop());
  bad([archive], r => r[0].summary.equal_84.rallies++);
  bad([archive], r => r[0].summary.equal_84.rally_diagnostics.traced_rallies--);
  bad([archive], r => r[0].summary.equal_84.rally_diagnostics.pace.FAST.segments = -1);
  bad([archive], r => r[0].summary.equal_84.rally_diagnostics.closure_fractions.OPENING_TERMINAL = 0);

  // Independent expansion of two small real fixtures, with no simulation or timing.
  const traces = [...cup.state.matches, legacy].flatMap(m =>
    m.result.rally_log.events.map(e => e.control_trace));
  const d = {traced_rallies: traces.length, trace_coverage: 1,
    closure_fractions: {OPENING_TERMINAL: 0, NATURAL_TERMINAL: 0, HARD_SEGMENT_CAP: 0},
    pace: {PATIENT: {segments: 0}, BALANCED: {segments: 0}, FAST: {segments: 0}}};
  let calls = 0;
  for (const t of traces) {
    expect(t.segments.length === t.control_segment_count);
    d.closure_fractions[t.closure_reason]++;
    calls++; // Opening
    for (const s of t.segments) {
      d.pace[s.phase_pace].segments++;
      calls++;
    }
    calls++; // Either terminal branch
  }
  for (const key of Object.keys(d.closure_fractions)) d.closure_fractions[key] /= traces.length;
  const tiny = {...archive, scenarios: [["combined"]], samples_per_scenario: 4, summary: {
    combined: {matches: 4, rallies: traces.length, rally_diagnostics: d},
  }};
  const projected = rally([tiny]).total;
  expect(projected.rallies === 12 && projected.segments === 69 && projected.openings === 1);
  expect(calls === 93 && projected.baseline === calls && projected.candidate === traces.length);

  // Synthetic times test comparison and drift rejection only.
  const reports = ["A1", "B1", "B2", "A2"].map((leg, i) => {
    const a = leg[0] === "A";
    const value = [100, 90, 110, 100][i];
    return {schema: "lab.rally.v1", leg,
      engine_blob: a ? "3a87967190f86eebe762775d80d6e25c0b0def39" : "9859d6825c2322a78454c140806f96254f43b11a",
      environment: {head: "a".repeat(40), platform: "test", python: "test", native: false,
        word_acceleration: true, binary: null,
        stream: {version: "sport-rng.v3", seed: 803, numerics: "sport-math.v3.candidate.1"}},
      witness: {digest: "b".repeat(64), logs: Array(6).fill([2, 4, 4]), segments: 69, openings: 1},
      observer: {calls: a ? 93 : 12, python_hits: a ? 81 : 0, python_misses: 12},
      samples: [value + 1, value - 1, value].map(v => ({elapsed_ns: v, cpu_ns: 150})),
    };
  });
  const result = rally(reports);
  expect(result.wall.paired_pct.join() === "-10,10" && result.cpu.paired_pct.join() === "0,0");
  expect(result.wall.b_spread_ns === 20 && result.wall.ranges_ns[0].join() === "99,101");
  bad(reports, r => r.pop());
  bad(reports, r => r.reverse());
  bad(reports, r => r[1].engine_blob = r[0].engine_blob);
  bad(reports, r => r[1].observer.calls++);
  bad(reports, r => r[2].observer.python_misses--);
  bad(reports, r => r[0].samples.pop());
  bad(reports, r => r[3].samples[0].cpu_ns = 0);
  bad(reports, r => r[1].environment.stream.seed++);
  bad(reports, r => r[2].environment.head = "c".repeat(40));
  bad(reports, r => r[1].witness.digest = "a".repeat(64));
  bad(reports, r => r[2].witness.logs[1][2] = 0);
  bad(reports, r => r[2].witness.openings = 12);
  for (const r of reports) {
    r.environment.native = true;
    r.environment.binary = "e".repeat(64);
    r.observer.python_hits = r.observer.python_misses = 0;
  }
  expect(rally(reports).calls.avoided === 81);
  bad(reports, r => r[0].environment.binary = null);
  bad(reports, r => r[3].environment.binary = "f".repeat(64));
  return passed;
}

const fixture = file => JSON.parse(readFileSync(new URL("../../" + file, import.meta.url), "utf8"));
console.log(rallyTests(fixture("docs/rally_diagnostics_v2_600.json"),
  fixture("tests/domain/fixtures/calendar_knockout_v1.json"),
  fixture("tests/fixtures/matches/legacy_engine_v8.json")), "rally checks passed");
