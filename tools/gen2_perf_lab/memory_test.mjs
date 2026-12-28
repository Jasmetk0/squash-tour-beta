import {readFileSync} from "node:fs";
import {memory} from "./memory.mjs";

function memoryTests(book) {
  let passed = 0;
  function expect(ok) {
    if (!ok) throw new Error("Memory check failed " + (passed + 1));
    passed++;
  }
  function reject(value, edit) {
    const copy = JSON.parse(JSON.stringify(value));
    edit(copy);
    try { memory(copy); } catch (e) { expect(e.message.startsWith("Invalid memory evidence")); return; }
    throw new Error("Accepted inconsistent evidence");
  }
  const {w52_72, w52_160, w61_72} = memory([book]);
  for (const series of [w52_72, w52_160]) {
    expect(series.map(r => r.ordinal).join() === "10,62,114,166");
    expect(series.every(r => r.window === 1));
    expect(series.map(r => r.closed).join() === "22,87,152,217");
  }
  expect(w61_72.map(r => r.window).join() === "31,71");
  expect(w61_72.every(r => r.closed === 7));
  expect(w61_72[1].mean_process_peak_kib === 1405238);
  expect(w52_72[3].alloc.inspect.peak_bytes === 87548504);
  expect(w61_72[0].alloc.restore.live_bytes === 220238837);
  expect(!w52_160[3].alloc);
  reject([book], r => r[0].identities["72-22"].events[0]++);
  reject([book], r => r[0].identities["72-42"].run = "other");
  reject([book], r => r[0].diagnostics.alloc["72-22"].B.fresh.live_peak_bytes.reverse());
  reject([book], r => r[0].diagnostics.alloc["72-166"].B.inspect.counters.bytes++);

  // Synthetic object lifetimes only. No engine measurements in these rows.
  function worker(traced, release) {
    const cycles = [10, 5, 6].map((delta, i) => {
      const owned = [!release, false, false];
      const lifetime = {runtime: owned, store: owned, checkpoint: owned, tour: owned,
        last_event: "unsupported", match_result: "absent", rally_log: "absent",
        timeline_log: "absent", stamina_log: "absent"};
      const row = {lifetime, digests: 2+i, window: 1, closed: 22, frozen_open: 5, frozen_objects: 0,
        rss_open_kib: 500, rss_closed_kib: 450, rss_after_gc_kib: 400+delta, collected: 0};
      if (traced) Object.assign(row, {traced_start_bytes: 20, traced_open_bytes: 250,
        traced_closed_bytes: 230, traced_after_gc_bytes: 30-delta, traced_peak_bytes: 300, tracer_bytes: 50});
      return row;
    });
    const identity = {python: "test", system: "test", size: 100, run: "x", branch: "y", freeze: true,
      input: "a".repeat(64), binary: "b".repeat(64), settings: {G2_CPP_CANONICAL: "on"}};
    const state = {head: ["rev", "c".repeat(64)], checkpoint: "d".repeat(64), tour: "e".repeat(64),
      players: 72, ordinal: 10, windows: {"cp.events": 1}, models: true, verify: false};
    return {mode: traced ? "retention" : "retention-rss", identity, retention: {state,
      schema: "lab.retention.v2", start_kib: 300, cycles, traced, release_links: release}};
  }
  const workers = [worker(false,false), worker(true,false), worker(false,true), worker(true,true)];
  const result = memory(workers);
  expect(result.normal.heap.after_gc_cycle3_minus_2 === -1);
  expect(result.normal.rss.after_gc_cycle3_minus_2 === 1);
  expect(result.normal.heap.peak_above_start.join() === "280,280,280");
  expect(result.normal.heap.digest_entries.join() === "2,3,4");
  expect(result.normal.rss.lifetime[0].atClose.length === 4);
  expect(result.normal.rss.lifetime[0].afterGC.length === 0);
  expect(result.released.heap.lifetime[0].atClose.length === 0);
  expect(result.observer.last_event === "unsupported" && result.observer.match_result === "absent");
  expect(!memory(workers.slice(0,2)).released);
  for (const edit of [
    r => r.reverse(),
    r => r.pop(),
    r => r[2].retention.release_links = false,
    r => r[3].identity.binary = "f".repeat(64),
    r => r[1].identity.settings.G2_CPP_CANONICAL = "verify",
    r => r[0].identity.input = "bad",
    r => r[1].retention.state.tour = "c".repeat(64),
    r => r[3].retention.state.windows["cp.events"]++,
    r => r[0].retention.cycles.pop(),
    r => r[1].retention.cycles[2].window++,
    r => r[1].retention.cycles[1].traced_peak_bytes = 40,
    r => r[0].retention.cycles[0].tracer_bytes = 10,
    r => r[3].retention.cycles[1].frozen_objects++,
    r => r[2].retention.cycles[0].frozen_open = 0,
    r => r[1].retention.cycles[0].lifetime.runtime = [false,true,true],
    r => r[1].retention.cycles[1].lifetime.tour = "absent",
    r => r[2].retention.cycles[0].lifetime.last_event = "absent",
    r => delete r[3].retention.cycles[2].lifetime.store,
  ]) reject(workers, edit);
  workers[1].retention.cycles[0].lifetime.checkpoint = [true, true, true];
  expect(memory(workers).normal.heap.lifetime[0].atEnd.join() === "checkpoint");
  return passed;
}

const input = new URL("../../docs/testing/results/gen2_recovery_2348.json", import.meta.url);
console.log(memoryTests(JSON.parse(readFileSync(input, "utf8"))), "memory checks passed");
