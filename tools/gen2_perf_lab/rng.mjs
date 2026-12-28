// Input contracts from tools/rng_v3/benchmark.py and match_dispatch.py.
function requireValue(ok, field) {
  if (!ok) throw new Error("Invalid RNG report: " + field);
}

const positive = x => Number.isSafeInteger(x) && x > 0;
const hash = x => typeof x === "string" && /^[a-f0-9]{64}$/.test(x);
const two = x => Array.isArray(x) && x.length === 2;
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const sorted = xs => [...xs].sort((a, b) => a - b);

function median(xs) {
  const values = sorted(xs);
  return (values[Math.floor((xs.length - 1) / 2)] + values[Math.floor(xs.length / 2)]) / 2;
}

// Candidate relative to reference, paired by repetition. Never pool backends.
function timing(rows, n, comparable) {
  requireValue(two(rows) && rows.every(row => Array.isArray(row) &&
    row.length === n && row.every(positive)), "duration or sample count");
  const median_ns = rows.map(median);
  if (!comparable) return {median_ns};
  const [a, b] = rows;
  const pct = a.map((v, i) => 100 * (b[i] - v) / v);
  const mid = sorted(pct);
  const byOrder = [0, 1].map(parity => median(pct.filter((_, i) => i % 2 === parity)));
  // Removing any one value from an even sample leaves one of the central two.
  return {median_ns, paired_pct: median(pct), first_a_pct: byOrder[0], first_b_pct: byOrder[1],
    order_signs_agree: Math.sign(byOrder[0]) === Math.sign(byOrder[1]),
    leave_one_out_pct: [mid[n / 2 - 1], mid[n / 2]],
    lower_pairs: pct.filter(x => x < 0).length, tied_pairs: pct.filter(x => x === 0).length,
    pairs_pct: pct};
}

function witnesses(matches, comparable) {
  requireValue(two(matches) && matches.every(m => hash(m.digest) && positive(m.rallies)), "witness");
  const records = matches.map(({digest, rallies}) => ({digest, rallies}));
  if (comparable) requireValue(same(...records), "match digest or rally count changed");
  return records;
}

function agrees(value, raw, tolerance) {
  requireValue(Number.isFinite(value) && value > 0 && Math.abs(value - raw) <= tolerance,
    "summary differs from raw timings");
}

function matchTiming(matches, n, comparable, count) {
  const stats = timing(matches.map(m => m.elapsed_ns), n, comparable);
  matches.forEach((m, i) => {
    agrees(m.median_matches_per_s, count * 1e9 / stats.median_ns[i], 0.000500001);
    agrees(m.median_us_per_rally, stats.median_ns[i] / m.rallies / 1000, 0.000500001);
  });
  return stats;
}

function archived(report) {
  const comparable = same(report.order, ["previous_v3", "candidate"]);
  requireValue(comparable || same(report.order, ["legacy", "candidate"]), "variants");
  const n = report.python.matches[0].elapsed_ns.length;
  requireValue(n >= 2 && n % 2 === 0, "uneven pair count");
  const work = {unit: 150000, integer: 50000, derive: 20000, branch_first: 5000, segment_batch: 1000};
  const backends = {};
  const identity = witnesses(report.python.matches, comparable);
  for (const name of ("native" in report ? ["python", "native"] : ["python"])) {
    const backend = report[name];
    requireValue(same(identity, witnesses(backend.matches, comparable)), "Python/native divergence");
    const metrics = {};
    for (const [k, calls] of Object.entries(work)) {
      requireValue(backend[k].calls_per_sample === calls, k + " work");
      metrics[k] = timing(backend[k].elapsed_ns, n, comparable);
      const rates = backend[k].median_calls_per_s;
      requireValue(two(rates), k + " rates");
      rates.forEach((v, i) => agrees(v, calls * 1e9 / metrics[k].median_ns[i], 0.5));
    }
    metrics.matches = matchTiming(backend.matches, n, comparable, 6);
    backends[name] = metrics;
  }
  const output = {scope: "injected_factories", order: report.order, comparable, rounds: n,
    identity, backends};
  if ("accelerated_vs_reference" in report) {
    const records = report.accelerated_vs_reference;
    const witness = witnesses(records, true)[0];
    output.single_match_control = {witness, order: ["default", "pure_word"],
      ...matchTiming(records, 2, true, 1)};
  }
  return output;
}

function dispatch(report) {
  const {stream, pairs, cases, witness} = report;
  requireValue(report.schema === "lab.match_dispatch.v1" && report.cpp_canonical === "off" &&
    hash(report.binary_sha256), "build or policy");
  requireValue(stream.version === "sport-rng.v3" && stream.seed === 803 &&
    stream.numerics === "sport-math.v3.candidate.1", "stream");
  const expected = Array.from({length: 6}, (_, i) => ["bench-" + i, i === 4 ? 3 : 5, 1000 + 7919 * i]);
  requireValue(same(cases, expected), "case IDs, formats or seeds");
  requireValue(hash(witness.digest) && Array.isArray(witness.logs) && witness.logs.length === 6 &&
    witness.logs.every(row => Array.isArray(row) && row.length === 3 && row.every(positive)), "logs");
  const order = ["python", "native"];
  requireValue(Array.isArray(pairs) && pairs.length === 6 && pairs.every((pair, i) =>
    same(pair.order, i % 2 ? ["native", "python"] : order)), "execution order");
  const metric = key => timing(order.map(name => pairs.map(p => p.samples[name][key])), 6, true);
  return {scope: "v3_fixture_dispatch", order, rounds: pairs.length, stream, cases, witness,
    binary_sha256: report.binary_sha256, rallies: witness.logs.reduce((s, row) => s + row[0], 0),
    wall: metric("elapsed_ns"), cpu: metric("cpu_ns")};
}

function rng(report) {
  const {python_version, system, machine, word_acceleration} = report;
  requireValue([python_version, system, machine].every(s => typeof s === "string" && s.trim()) &&
    typeof word_acceleration === "boolean", "environment");
  return {python_version, system, machine, word_acceleration,
    ...("schema" in report ? dispatch(report) : archived(report))};
}

export {rng};
