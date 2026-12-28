import {readFileSync} from "node:fs";
import {endurance, overview, recovery} from "./compare.mjs";

const [, , mode, ...paths] = process.argv;
const read = p => readFileSync(p, "utf8");
let output;
if (mode === "recovery") {
  output = recovery(paths.map(p => JSON.parse(read(p))));
} else if (mode === "overview") {
  output = overview(paths.map(p => JSON.parse(read(p))));
} else if (mode === "endurance") {
  output = endurance(paths.map(read));
} else {
  throw new Error("Use recovery or overview A1 B1 B2 A2 or endurance JSONL [B1 B2 A2]");
}
console.log(JSON.stringify(output, null, 2));
