// A call budget projects the lab's current call sites onto a workload.
// Only rally_trial.py observes actual calls. No conversion to elapsed time.
const blobs = {A: "3a87967190f86eebe762775d80d6e25c0b0def39", B: "9859d6825c2322a78454c140806f96254f43b11a"};
const natural = x => Number.isSafeInteger(x) && x >= 0;
const positive = x => natural(x) && x > 0;
const digest = x => typeof x === "string" && /^[a-f0-9]{64}$/.test(x);
function check(ok, field) {
  if (!ok) throw new Error("Invalid rally evidence: " + field);
}

function budget(rallies, segments, openings) {
  check(positive(rallies) && natural(openings) && openings <= rallies &&
    natural(segments) && segments >= rallies - openings && segments <= 24 * (rallies - openings),
    "inconsistent control counts");
  const baseline = 2 * rallies + segments;
  check(positive(baseline), "call count");
  return {rallies, segments, openings, baseline, candidate: rallies, avoided: rallies + segments};
}

function projection(report) {
  const {audit_schema_version, source_commit, samples_per_scenario, scenarios, summary} = report;
  check(audit_schema_version === 2 && typeof source_commit === "string" &&
    /^[a-f0-9]{40}$/.test(source_commit) && positive(samples_per_scenario), "audit metadata");
  const names = scenarios.map(s => s[0]);
  check(names.length && new Set(names).size === names.length &&
    names.length === Object.keys(summary).length, "cohorts");
  const cohorts = names.map(name => {
    check(typeof name === "string" && Object.hasOwn(summary, name), "scenario");
    const {matches, rallies, rally_diagnostics: d} = summary[name];
    check(matches === samples_per_scenario && positive(rallies) &&
      d.traced_rallies === rallies && d.trace_coverage === 1, "incomplete traces");
    const paces = ["PATIENT", "BALANCED", "FAST"];
    check(Object.keys(d.pace).length === 3 && paces.every(k => natural(d.pace[k]?.segments)), "pace");
    const segments = paces.reduce((s, k) => s + d.pace[k].segments, 0);
    const counts = ["OPENING_TERMINAL", "NATURAL_TERMINAL", "HARD_SEGMENT_CAP"].map(key => {
      const fraction = d.closure_fractions[key];
      const n = fraction * rallies;
      check(Number.isFinite(fraction) && fraction >= 0 && fraction <= 1 &&
        Math.abs(Math.round(n) - n) < 1e-6, "closure fraction");
      return Math.round(n);
    });
    check(counts[0] + counts[1] + counts[2] === rallies &&
      segments >= counts[1] + 24 * counts[2] && segments <= 23 * counts[1] + 24 * counts[2],
      "closure counts");
    return {name, matches, ...budget(rallies, segments, counts[0])};
  });
  const sum = key => cohorts.reduce((s, c) => s + c[key], 0);
  return {scope: "projected_calls_only", source_commit, cohorts,
    total: {matches: sum("matches"), ...budget(sum("rallies"), sum("segments"), sum("openings"))}};
}

function validate(row, label) {
  const {environment: env, witness: w, observer: obs, samples} = row;
  check(row.schema === "lab.rally.v1" && row.leg === label && row.engine_blob === blobs[label[0]],
    "leg or engine");
  check(typeof env.head === "string" && /^[a-f0-9]{40}$/.test(env.head) &&
    [env.python, env.platform].every(s => typeof s === "string" && s.length) &&
    typeof env.word_acceleration === "boolean" && typeof env.native === "boolean" &&
    (env.native ? digest(env.binary) : env.binary === null), "environment");
  check(env.stream.version === "sport-rng.v3" && env.stream.seed === 803 &&
    env.stream.numerics === "sport-math.v3.candidate.1", "stream");
  check(digest(w.digest) && Array.isArray(w.logs) && w.logs.length === 6 &&
    w.logs.every(v => Array.isArray(v) && v.length === 3 && v.every(positive)), "full logs");
  const counts = budget(w.logs.reduce((s, v) => s + v[0], 0), w.segments, w.openings);
  check(obs.calls === (label[0] === "A" ? counts.baseline : counts.candidate), "observed calls");
  const fallback = obs.python_hits + obs.python_misses;
  check(natural(obs.python_hits) && natural(obs.python_misses) &&
    (env.native ? fallback <= obs.calls : fallback === obs.calls), "Python log counters");
  check(Array.isArray(samples) && samples.length === 3 &&
    samples.every(s => positive(s.elapsed_ns) && positive(s.cpu_ns)), "timing");
  return counts;
}

function rally(reports) {
  if (reports.length === 1) return projection(reports[0]);
  const order = ["A1", "B1", "B2", "A2"];
  check(reports.length === 4, "expected A1 B1 B2 A2");
  const {environment, witness} = reports[0];
  const [calls] = reports.map((r, i) => validate(r, order[i]));
  // The producer always emits sorted keys. Refuse mismatched or reordered inputs.
  check(reports.every(r => JSON.stringify(r.environment) === JSON.stringify(environment) &&
    JSON.stringify(r.witness) === JSON.stringify(witness)), "runtime or output drift");
  function timing(key) {
    const legs = reports.map(r => r.samples.map(s => s[key]).sort((a, b) => a - b));
    const medians_ns = legs.map(v => v[1]);
    const [a1, b1, b2, a2] = medians_ns;
    return {medians_ns, ranges_ns: legs.map(v => [v[0], v[2]]),
      paired_pct: [100 * (b1 - a1) / a1, 100 * (b2 - a2) / a2],
      a_spread_ns: Math.abs(a1 - a2), b_spread_ns: Math.abs(b1 - b2)};
  }
  return {scope: "paired_six_match_trials", order, environment, witness, calls,
    warmup: reports.map(r => r.observer), wall: timing("elapsed_ns"), cpu: timing("cpu_ns")};
}

export {rally};
