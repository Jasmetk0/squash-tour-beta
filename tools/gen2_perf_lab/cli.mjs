import {entry} from "./entry.mjs";
import {windows} from "./window.mjs";
import {readFileSync} from "node:fs";
import {encoding, endurance, overview, recovery} from "./compare.mjs";
import {rng} from "./rng.mjs";
import {cup} from "./cup.mjs";
import {memory} from "./memory.mjs";
import {rally} from "./rally.mjs";

const [, , mode, ...paths] = process.argv;
const read = p => readFileSync(p, "utf8");
let output;
if (mode === "entry") {
  output = entry(paths.map(p => JSON.parse(read(p))));
} else if (mode === "window") {
  if (paths.length !== 2) throw new Error("Expected ENTRY RECOVERY or CONTROL OBSERVED");
  output = windows(...paths.map(p => JSON.parse(read(p))));
} else if (mode === "memory") {
  output = memory(paths.map(p => JSON.parse(read(p))));
} else if (mode === "encoding") {
  output = encoding(paths.map(p => JSON.parse(read(p))));
} else if (mode === "rally") {
  output = rally(paths.map(p => JSON.parse(read(p))));
} else if (mode === "rng" || mode === "cup") {
  if (paths.length !== 1) throw new Error("Expected one " + mode + " report");
  const raw = read(paths[0]);
  output = mode === "rng" ? rng(JSON.parse(raw)) : cup(raw);
} else if (mode === "recovery") {
  output = recovery(paths.map(p => JSON.parse(read(p))));
} else if (mode === "overview") {
  output = overview(paths.map(p => JSON.parse(read(p))));
} else if (mode === "endurance") {
  output = endurance(paths.map(read));
} else {
  throw new Error("Use entry ARCHIVE or entry MATRIX, window ENTRY RECOVERY or window CONTROL OBSERVED, memory ARCHIVE or memory RSS HEAP [RSS_RELEASE HEAP_RELEASE], encoding ARCHIVE [ADMIN] or encoding TIME PROFILE PROBE, rng JSON, cup JSON/JSONL, rally AUDIT, rally or recovery or overview A1 B1 B2 A2 or endurance JSONL [B1 B2 A2]");
}
console.log(JSON.stringify(output, null, 2));
