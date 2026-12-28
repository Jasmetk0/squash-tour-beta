// tools.rng_v3.career_trial. Pinned to COHORT_SPORT in test_gen2_sport_rng_v3.py.
const sports = {
  52: "e40ca881f7bb952a61cd7b5cc473d692cc25bca685affbcf7578fb5d9159339b",
  61: "aacbed46a8cb92d1844630c1f1028d6cb0c6da8a7c6317d0cf306baf00be68ad",
};
const columns = ["count", "total_wall_s", "total_cpu_s", "process_peak_KiB"];

function checkCup(ok, field) {
  if (!ok) throw new Error("Invalid Cup report: " + field);
}

function leg(row) {
  const {width, steps, sport, end, players, bytes, native_rng, native_math, worker_matches} = row;
  checkCup([52, 61].includes(width) && (steps === 15 || steps === width + 7), "width or replay length");
  checkCup(sport === sports[width] && typeof end === "string" && /^[a-f0-9]{64}$/.test(end), "identity");
  checkCup([players, bytes].every(n => Number.isSafeInteger(n) && n > 0), "players or bytes");
  checkCup(typeof native_rng === "boolean" && native_rng === native_math, "mixed acceleration");
  checkCup(worker_matches === 0 || (native_rng && Number.isInteger(worker_matches) &&
    worker_matches > 0 && worker_matches <= 3), "worker matches");
  const mode = worker_matches ? "workers" : native_rng ? "native" : "python";
  const saves = steps - 7;
  const counts = {opening_through_birth: 1, cold: 1, draw_week: 1, slots: 2,
    save: saves, weekly: saves - 3, root_replay: 1};
  const phases = {};
  for (const [phase, count] of Object.entries(counts)) {
    const data = row[phase];
    checkCup(Array.isArray(data) && data.length === 4 && data[0] === count, phase + " work");
    const [, wall_s, cpu_s, process_peak_kib] = data;
    checkCup(Number.isFinite(wall_s) && wall_s > 0 && Number.isFinite(cpu_s) && cpu_s >= 0 &&
      Number.isSafeInteger(process_peak_kib) && process_peak_kib > 0, phase + " telemetry");
    phases[phase] = {count, wall_s, wall_per_call_s: wall_s / count, cpu_s, process_peak_kib};
  }
  return {identity: {width, steps, sport, end, players}, mode, worker_matches, bytes, phases};
}

function group(rows, archive) {
  checkCup(rows.length > 0, "missing width");
  const legs = rows.map(leg);
  const identity = legs[0].identity;
  checkCup(legs.every(l => JSON.stringify(l.identity) === JSON.stringify(identity)), "workload mismatch");
  const modes = legs.map(l => l.mode).join(",");
  const result = {identity, legs, child_cpu_and_rss_included: false};
  if (archive || legs.length === 2) {
    checkCup(["python,native", "python,native,workers"].includes(modes), "incomplete pair");
    return {...result, scope: "single_samples"};
  }
  checkCup(["python,native,native,python", "native,workers,workers,native"].includes(modes), "ABBA");
  checkCup(legs[1].worker_matches === legs[2].worker_matches, "worker count changed");
  const paired_wall_pct = {};
  for (const name of Object.keys(legs[0].phases)) {
    const [a1, b1, b2, a2] = legs.map(l => l.phases[name].wall_s);
    paired_wall_pct[name] = [100 * (b1 - a1) / a1, 100 * (b2 - a2) / a2];
  }
  return {...result, scope: "ABBA", paired_wall_pct};
}

function cup(text) {
  const raw = text.trim();
  if (raw.startsWith("{")) {
    let report;
    try { report = JSON.parse(raw); } catch { /* Multiple JSONL records below. */ }
    if (report) {
      checkCup(JSON.stringify(report.columns) === JSON.stringify(columns) &&
        Array.isArray(report.cup) && report.cup.length === 5, "archive");
      const groups = [52, 61].map(width => group(report.cup.filter(r => r.width === width), true));
      checkCup(groups[0].legs.length === 2 && groups[1].legs.length === 3 &&
        groups.every(g => g.identity.steps === g.identity.width + 7), "archive horizon or mode");
      return {platform: report.platform, groups};
    }
  }
  const rows = raw.split(/\r?\n/).map(line => JSON.parse(line));
  checkCup(rows.length === 2 || rows.length === 4, "expected two or four rows");
  return {groups: [group(rows, false)]};
}

export {cup};
