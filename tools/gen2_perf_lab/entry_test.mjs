import {readFileSync} from "node:fs";
import {entry} from "./entry.mjs";

function entryTests(book) {
  let passed = 0;
  const copy = x => JSON.parse(JSON.stringify(x));
  function expect(ok) {
    if (!ok) throw new Error("Entry check failed "+(passed+1));
    passed++;
  }
  function reject(legs, edit) {
    const data = copy(legs);
    edit(data);
    try { entry(data); } catch (e) {
      expect(e.message.startsWith("Invalid Entry evidence"));
      return;
    }
    throw new Error("Accepted inconsistent Entry evidence");
  }
  const {cases} = entry([book]);
  const fax = cases[3];
  expect(cases.map(r => r.applications).join() === "128,386,716,11966");
  expect(cases.slice(0,3).every(r => r.same_ordered_list));
  expect(cases[1].results["all.wall"].direction === "higher");
  expect(cases[1].followup.direction === "lower");
  expect(fax.profiles.Aprofile.history === 48 && fax.profiles.Bprof.history === 40);
  expect(fax.profiles.Bprof.batches === 24);
  expect(fax.results["draw.bytes"].unavailable);
  expect(fax.results["draw.bytes"].raw_b[0] === 100179896);
  expect(fax.results["draw.bytes_read"].delta === -38110128);
  expect(fax.results["draw.bytes_written"].b === 97504);
  expect(fax.results["draw.execute_s"].delta.toFixed(5) === "-1.06901");
  expect(fax.results["decide.save_s"].direction === "higher");
  for (const edit of [
    ([b]) => b.order.reverse(),
    ([b]) => b.windows.pop(),
    ([b]) => b.windows[0].saved.rows[0].ordered_apps = "",
    ([b]) => b.windows[1].followup_BAAB.B03.samples.pop(),
    ([b]) => b.windows[2].timing.B01.samples[0].head.reverse(),
    ([b]) => b.windows[3].profile.Bprof.samples[0].select = 1e5,
    ([b]) => b.windows[3].saved.rows[3].draw = "short",
    ([b]) => b.windows[3].timing.A02.samples[2].wall = 0,
  ]) reject([book], edit);

  // Repackage one archived window to test validation and arithmetic only.
  const matrix = ["00","10","11","01","01","11","10","00","00","10","11","01","vv"].map((arm,i) => {
    const {profile,timing,saved,input,portfolio,source,ordinal,run,branch,players,editions,closed,active_receipts}
      = copy(book.windows[0]);
    const profiled = i >= 8;
    const leg = profiled ? profile.Bprof : timing.B01;
    const flag = x => x === "v" ? "verify" : x;
    const context = {evidence:flag(arm[0]),prepared:flag(arm[1]),python:"test",system:"test",
      binary:"c".repeat(64),schema:"entry_portfolio_result.v1",settings:{
        SQUASH_GEN2_MAX_READERS:"1",SQUASH_GEN2_ARCHIVE_READERS:"0",SQUASH_GEN2_CPP_CANONICAL:"on",
        SQUASH_GEN2_SLOT_WORKERS:"1",SQUASH_GEN2_MATCH_WORKERS:"0",SQUASH_GEN2_PROFILE:"fast",PYTHONHASHSEED:"0"}};
    for (const row of saved.rows.slice(0,2)) Object.assign(row,
      {changed:0,closed_rows:0,closed_lists:0,schema:context.schema});
    for (const s of leg.samples) {
      if (profiled) Object.assign(s,{prepared:0,fallback:0,facts:{}});
      else s.wall += { "00":5,"10":4,"11":2,"01":3 }[arm];
    }
    return {...leg,saved,input,portfolio,source,ordinal,run,branch,players,editions,closed,active_receipts,
      profiled,worker:String(i).padStart(32,"0"),context};
  });
  matrix[10].samples[0].prepared = 1;
  matrix[10].samples[2].facts.origin = {hits:3,misses:2};
  const result = entry(matrix);
  expect(result.coverage["11"].fact_hits === 3 && result.coverage["11"].fact_misses === 2);
  expect(result.coverage["11"].accepted === 1 && !result.coverage["11"].full_verification);
  expect(result.coverage.vv.full_verification);
  expect(result.runs.length === 8 && Object.keys(result.profiles).length === 5);
  expect(Math.round(result.both["all.wall"].delta) === -9);
  expect(Math.round(result.evidence_alone["all.wall"].delta) === -3);
  expect(Math.round(result.prepared_with_evidence["all.wall"].delta) === -6);
  expect(Math.round(result.evidence_with_prepared["all.wall"].delta) === -3);
  expect(Math.round(result.prepared_alone["all.wall"].delta) === -6);
  expect(!Object.keys(entry(matrix.slice(0,8)).profiles).length);
  for (const edit of [
    v => v.pop(),
    v => v[7].worker = v[0].worker,
    v => v[3].context.prepared = "0",
    v => v[2].input = "a".repeat(64),
    v => v[4].context.binary = "e".repeat(64),
    v => v[0].samples[0].profile = {},
    v => v[8].samples[1].prepared++,
    v => v[8].samples[0].facts.origin = {hits:1,misses:1},
    v => v[9].samples[0].facts.origin = {hits:-1,misses:2},
    v => v[12].context.prepared = "1",
    v => v[6].context.settings.SQUASH_GEN2_MATCH_WORKERS = "1",
    v => v[6].samples[0].delta.bytes_read = -1,
    v => v[6].samples[0].preview_s = 9999,
    v => v[3].saved.rows[0].receipt = "d".repeat(64),
    v => v[3].samples[1].head[1] = "e".repeat(64),
    v => v[10].saved.rows[0].ordered_apps = "d".repeat(64),
    v => v[10].context.schema = "entry_portfolio_result.v2",
    v => v[10].samples[2].stage = "decide",
    v => v.forEach(l => l.saved.rows[0].closed_rows = 5),
    v => v.forEach(l => l.saved.rows[0].changed = 5000),
    v => v.forEach(l => l.saved.rows[1].command = l.saved.rows[0].command),
  ]) reject(matrix,edit);
  const close = copy(matrix);
  for (const leg of close) {
    leg.ordinal = 7;
    leg.context.schema = "entry_portfolio_result.v2";
    leg.samples.pop();
    leg.saved.rows.pop();
    leg.saved.head = leg.samples.at(-1).head;
    leg.saved.rows.forEach((r,i) => Object.assign(r,{schema:leg.context.schema,
      command:"native-portfolio:decide:7:"+(i+1),closed_lists:i ? 0 : 1,closed_rows:i ? 0 : 5}));
  }
  expect(!("draw.wall" in entry(close).both));
  return passed;
}

const fixture = new URL("../../docs/testing/results/gen2_entry_draw_2345.json",import.meta.url);
console.log(entryTests(JSON.parse(readFileSync(fixture,"utf8"))), "entry checks passed");
