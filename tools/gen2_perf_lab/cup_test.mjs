import {readFileSync} from "node:fs";
import {cup} from "./cup.mjs";

function cupTests(raw) {
  let passed = 0;
  function expect(ok) {
    if (!ok) throw new Error("Cup assertion " + (passed + 1));
    passed++;
  }
  function fails(text) {
    try { cup(text); } catch (e) { expect(e.message.startsWith("Invalid Cup report")); return; }
    throw new Error("Invalid Cup accepted");
  }
  const {groups} = cup(raw);
  expect(groups.length === 2 && groups[0].identity.width === 52 && groups[1].identity.width === 61);
  expect(groups.every(g => g.scope === "single_samples" && !g.paired_wall_pct));
  expect(groups[1].legs[2].worker_matches === 2);
  expect(groups[1].legs[2].phases.slots.count === 2);
  expect(groups[1].legs[1].phases.save.count === 61);
  expect(groups[0].legs[0].phases.weekly.count === 49);
  const archive = JSON.parse(raw);
  const [x, y, a, b, w] = archive.cup;
  const lines = rows => rows.map(row => JSON.stringify(row)).join("\r\n");
  expect(cup(lines([x, y])).groups[0].scope === "single_samples");
  // Synthetic legs derived from the archive test ordering and arithmetic only.
  const changed = {...b, slots: [2, b.slots[1] / 2, 0, 100]};
  const paired = cup(lines([b, changed, changed, b].map((r,i) =>
    i === 1 || i === 2 ? {...r, worker_matches: 2} : r))).groups[0];
  expect(paired.paired_wall_pct.slots.join() === "-50,-50");
  expect(paired.paired_wall_pct.save.join() === "0,0");
  const short = row => ({...row, steps: 15, save: [8, 1, 0, 10], weekly: [5, 1, 0, 10]});
  expect(cup(lines([a,b,b,a].map(short))).groups[0].identity.steps === 15);
  fails(lines([a,b,b]));
  fails(lines([a,b,a,b]));
  fails(lines([x,y,b,a]));
  fails(lines([a,b,short(b),short(a)]));
  fails(lines([a,w,w,a]));
  fails(lines([b,w,{...w,worker_matches: 1},b]));
  for (const patch of [
    {sport: "a".repeat(64)}, {end: "0".repeat(64)}, {players: b.players+1},
    {native_math: false}, {native_rng: 1}, {steps: 15}, {bytes: -1}, {worker_matches: 4},
    {save: [60, 1, 1, 1]}, {cold: [1, -1, 1, 1]}, {slots: [2, 1, 1, null]},
    {weekly: [58, 1, "1", 1]}, {root_replay: undefined},
  ]) fails(lines([a,{...b,...patch}]));
  fails(JSON.stringify({...archive, columns: [...archive.columns].reverse()}));
  fails(JSON.stringify({...archive, cup: [x,y,a,b]}));
  fails(JSON.stringify({...archive, cup: archive.cup.map(short)}));
  return passed;
}

const path = new URL("../../docs/testing/GEN2_RNG_V3_LOCAL_20261225.json", import.meta.url);
console.log(cupTests(readFileSync(path, "utf8")), "Cup checks passed");
