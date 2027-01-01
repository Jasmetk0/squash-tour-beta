// FAX5 main-file deltas, before checkpoint, in bytes. No career access.
function capacity(fax) {
  function check(test) {
    if (!test) throw new Error("unexpected FAX5 aggregate");
  }
  check(fax.schema === "u.fax.v1" && fax.wrapper === "FAIL" &&
    fax.engine === "836e2281ea38ac667b2d9be35febacff4c8d0d9d" &&
    fax.artifact === 18282813937 && fax.rows.length === 6 &&
    fax.rows.every((r, i) => r.season === i && r.complete === (i > 0)));
  const base = fax.rows[5].db_bytes;
  const delta = fax.rows.slice(2).map((r, i) => r.db_bytes - fax.rows[i+1].db_bytes);
  const sum = delta.reduce((a, b) => a+b, 0);
  check(base === 4011352064 && sum === 3159597056 &&
    delta.every((d,i) => d === fax.observed_deltas_bytes[i]));
  const gib = bytes => Math.round(bytes / 2**30 * 1000) / 1000;
  const rows = [];
  for (const seasons of [5, 25, 50, 100]) {
    for (const [growth, tails] of [[1,1], [1.5,1], [1,3], [1.5,3]]) {
      // S5 shared once. Independent post-S5 tails, no historical dedup assumption.
      const k = (seasons - 5) * growth * tails;
      const stock = base + k * sum / 4;
      const cold = base + k * sum / 4 * 0.75;
      if (growth === 1 && tails === 1 && seasons > 5)
        check(stock / 2**30 === fax.linear_sensitivity_gib[seasons][1]);
      rows.push({seasons, growth, tails, stock: gib(stock),
        low: gib(base + k*Math.min(...delta)), high: gib(base + k*Math.max(...delta)),
        cold25: gib(cold), originalPlusBackup: gib(2*stock),
        withColdStage: gib(2*stock + cold), withStockProof: gib(3*stock + cold)});
    }
  }
  return {schema: "u2.capacity.1", units: "GiB", source: fax.artifact,
    overall: fax.wrapper, measuredDeltas: delta, hypothetical: true, rows};
}

if (require.main === module) {
  const fax = require("../phase2_u_lossless_footprint/evidence/fax.json");
  process.stdout.write(JSON.stringify(capacity(fax), null, 2) + "\n");
}
module.exports = capacity;
