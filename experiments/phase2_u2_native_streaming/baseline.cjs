// Recompute historical U pair statistics from individual observations.
function baseline(load) {
  const valid = test => { if (!test) throw Error("changed CP-005 evidence"); };
  const expected = {52:"8985b3a6ed9d2257ea9be31e099b129a233e16f48ca9e263e1d586f5b65022db",
                    61:"90b526e6d5a7c56ccc0a36ed444b8146ae1b4072be910a7d20f173c9292168ee"};
  const round = x => Math.round(x*1e6)/1e6;
  function summary(xs) {
    valid(xs.every(t => Number.isFinite(t) && t > 0) && xs.length % 2 === 0);
    const sorted = [...xs].sort((a,b) => a-b), n = xs.length;
    const mean = xs.reduce((a,b) => a+b, 0) / n;
    return {n, median: round((sorted[n/2-1] + sorted[n/2])/2),
            variance: round(xs.reduce((a,b) => a + (b-mean)**2, 0)/(n-1))};
  }
  function pairs(rows, member, arm) {
    valid(rows.map(arm).join("") === "AAABBABAAB");
    const control = rows.slice(0,2).map(member);
    const groups = ["A","B"].map(key => rows.slice(2).filter(r => arm(r) === key).map(member));
    const [a,b] = groups.map(summary);
    const ratios = [0,2].map(i => round((groups[1][i]+groups[1][i+1])/(groups[0][i]+groups[0][i+1])));
    return {control: summary(control), a, b, ratioOfMedians: round(b.median/a.median),
            quartetRatios: ratios, deltaTo110pctMs: round(b.median-1.10*a.median)};
  }
  const sizes = {};
  for (const w of [52,61]) {
    const {stock,wide} = load("pages"+w), src = load("w"+w);
    valid(src.main_sha256 === expected[w] && stock.file === src.physical.main_bytes);
    for (const x of [stock,wide]) valid(x.file === x.body+x.other_payload+x.unused+x.overhead);
    const saving = stock.file - wide.file;
    sizes[w] = {stock: stock.file, wide: wide.file, saving, fraction: round(saving/stock.file),
      bodySaving: stock.body-wide.body, pageAndMetadataSaving: saving - stock.body + wide.body,
      extraBytesTo25pct: Math.max(0, wide.file - 0.75*stock.file)};
  }
  const f = load("fast"), q = load("fastquery"), e = load("encoder");
  valid(f.sha256 === expected[61] && f.native && f.encoder && q.native && q.encoder &&
        q.source_sha256 === expected[52] && e.source_sha256 === expected[52]);
  valid(f.observations.every(r => r.exit === 0 && !r.wal_closed_bytes &&
    r.capsule_bytes === sizes[61][r.mode] && r.closed_bytes === r.capsule_bytes &&
    r.restored_bytes === sizes[61].stock && r.one_bytes === 3159225));
  valid(q.modes.wide.runs.every(r => r.slot_bytes === 6959752));
  valid(new Set(e.runs.map(r => r.frame_sha256)).size === 1);
  const result = {};
  for (const clock of ["wall_ms","cpu_ms"]) {
    const series = {};
    for (const k of ["encode","read_one","read_three","decode","reconstruct"]) {
      series["W61_"+k] = pairs(f.observations, r => r.times[k][clock], r => r.arm);
      if (clock === "wall_ms") {
        valid(series["W61_"+k].a.median === round(f.summary.wide_A[k].median));
        valid(series["W61_"+k].b.median === round(f.summary.wide_B[k].median));
      }
    }
    for (const k of ["encode","one","four"])
      series["W52_"+k] = pairs(q.modes.wide.runs, r => r[k][clock], r => r.arm === "stock" ? "A":"B");
    series.W52_pythonVsNative = pairs(e.runs, r => r.time[clock], r => r.native ? "B":"A");
    result[clock] = series;
  }
  return {schema:"u2.derived.1", measuredBy:"U CP-005", u2Runtime:"NOT RUN",
    source:expected, w61Environment:{cpu:f.cpu, python:f.python, sqlite:f.sqlite, zlib:f.zlib,
      cgroup:f.cgroup, kernel:f.kernel}, sizes, ...result};
}
if (require.main === module) {
  const get = name => require("../phase2_u_lossless_footprint/evidence/"+name+".json");
  process.stdout.write(JSON.stringify(baseline(get), null, 2)+"\n");
}
module.exports = baseline;
