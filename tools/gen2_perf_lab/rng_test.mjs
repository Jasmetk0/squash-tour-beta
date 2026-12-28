import {readFileSync} from "node:fs";
import {rng} from "./rng.mjs";

function rngTests(mixed, paired) {
  let passed = 0;
  function expect(ok) {
    if (!ok) throw new Error("RNG assertion " + (passed + 1));
    passed++;
  }
  function bad(report, change) {
    const copy = JSON.parse(JSON.stringify(report));
    change(copy);
    try { rng(copy); } catch (e) { expect(e.message.startsWith("Invalid RNG report")); return; }
    throw new Error("Bad RNG evidence accepted");
  }
  const old = rng(mixed);
  expect(!old.comparable && old.identity[0].rallies === 353 && old.identity[1].rallies === 315);
  for (const metrics of Object.values(old.backends)) {
    for (const row of Object.values(metrics)) expect(Object.keys(row).join() === "median_ns");
  }
  expect(old.single_match_control.witness.rallies === 68);
  const current = rng(paired);
  const {native, python} = current.backends;
  expect(current.rounds === 6 && current.comparable);
  expect(native.matches.lower_pairs === 5 && python.matches.lower_pairs === 4);
  expect(native.matches.paired_pct.toFixed(2) === "-3.52");
  expect(native.matches.first_a_pct.toFixed(2) === "-2.20");
  expect(native.matches.first_b_pct.toFixed(2) === "-4.83");
  expect(native.derive.paired_pct.toFixed(2) === "-48.74");
  expect(python.derive.lower_pairs === 6 && native.derive.lower_pairs === 6);
  expect(!native.integer.order_signs_agree);
  for (const metric of Object.values(native)) {
    const leaveOut = metric.pairs_pct.map((_, i, a) => a.filter((v, j) => j !== i).sort((a,b) => a-b)[2]);
    expect(metric.leave_one_out_pct[0] === Math.min(...leaveOut) &&
      metric.leave_one_out_pct[1] === Math.max(...leaveOut));
  }
  const only = {...paired};
  delete only.native;
  expect(!("native" in rng(only).backends));
  bad(mixed, r => r.order[0] = "previous_v3");
  bad(mixed, r => r.accelerated_vs_reference[1].rallies++);
  bad(mixed, r => r.native.matches[0].digest = "a".repeat(64));
  bad(paired, r => r.order.reverse());
  bad(paired, r => r.python.matches[0].elapsed_ns.pop());
  bad(paired, r => r.native.matches[0].rallies++);
  bad(paired, r => r.native.matches[0].digest = "b".repeat(64));
  bad(paired, r => r.python.unit.elapsed_ns[0][0] = 0);
  bad(paired, r => r.python.unit.elapsed_ns[1].pop());
  bad(paired, r => r.python.integer.calls_per_sample++);
  bad(paired, r => r.python.integer.median_calls_per_s[1]++);
  bad(paired, r => r.native.matches[0].median_matches_per_s++);
  bad(paired, r => r.native.matches[1].median_us_per_rally++);
  bad(paired, r => r.word_acceleration = "false");

  // Synthetic dispatch file only exercises parsing and the paired arithmetic.
  const sample = {
    schema: "lab.match_dispatch.v1", python_version: "test", system: "test", machine: "test",
    word_acceleration: false, binary_sha256: "f".repeat(64), cpp_canonical: "off",
    stream: {version: "sport-rng.v3", seed: 803, numerics: "sport-math.v3.candidate.1"},
    cases: [1000, 8919, 16838, 24757, 32676, 40595].map((seed,i) => ["bench-"+i, i === 4 ? 3 : 5, seed]),
    witness: {digest: "b".repeat(64), logs: Array(6).fill([55, 60, 120])},
    pairs: [50, 80, 110, 150, 100, 40].map((v,i) => ({
      order: i % 2 ? ["native", "python"] : ["python", "native"],
      samples: {python: {elapsed_ns: 100, cpu_ns: 200}, native: {elapsed_ns: v, cpu_ns: 200}},
    })),
  };
  const out = rng(sample);
  expect(out.rallies === 330 && out.wall.paired_pct === -10);
  expect(out.wall.first_a_pct === 0 && out.wall.first_b_pct === -20);
  expect(out.cpu.tied_pairs === 6 && out.cpu.paired_pct === 0);
  bad(sample, r => r.pairs[1].order.reverse());
  bad(sample, r => r.pairs.pop());
  bad(sample, r => r.pairs[3].samples.python.cpu_ns = -1);
  bad(sample, r => r.stream.seed++);
  bad(sample, r => r.cpp_canonical = "on");
  bad(sample, r => r.cases[4][1] = 5);
  bad(sample, r => r.witness.logs[2][2] = 0);
  bad(sample, r => r.witness.digest = "oops");
  bad(sample, r => r.binary_sha256 = "");
  bad(sample, r => r.schema = "unknown");
  return passed;
}

const path = name => new URL("../../docs/testing/GEN2_PORTABLE_MATCH_RNG_V3" + name + "_20261225.json", import.meta.url);
const fixture = suffix => JSON.parse(readFileSync(path(suffix), "utf8"));
console.log(rngTests(fixture(""), fixture("_PAIRED")), "RNG checks passed");
