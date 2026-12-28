// Static witness from assertions in the existing L5 test. No Python execution,
// production read model, SQLite access, or validation of a real Saved receipt.
import { readFileSync } from "node:fs"

export function witness(source) {
  const name = "test_l5_post_draw_post_q_lucky_loser_and_late_main_bye_through_finals"
  const scenario = source.split("def " + name + "(")
  if (scenario.length !== 2) throw Error("Expected one L5 scenario")
  const body = scenario[1].split("\ndef ")[0]
  const parts = body.split(/^\s*tour\.save\(\)\s*$/m)
  const commands = ["ll_res", "bye_res"]
  const history = [{ version: 1, sequences: [] }]
  let next = 1
  const seen = new Set()
  for (const [i, target] of commands.entries()) {
    const part = parts[i] ?? ""
    const matches = [...part.matchAll(/(\w+) = tour\.step\(\s*"resolve-live-entry",\s*"([^"]+)"/g)]
    if (matches.length !== 1 || matches[0][1] !== target || !parts[i+1]) throw Error("Expected separate repair and Save")
    const command = matches[0][2]
    if (seen.has(command)) throw Error("Repeated command")
    seen.add(command)
    const prefix = "assert " + target + '["entry"]'
    if (!part.includes(prefix + '["outcome"] == "repaired"')) throw Error("Missing repair outcome")
    const kinds = JSON.parse(part.split(prefix + '["repair_kinds"] == ')[1]?.split("\n")[0] ?? "null")
    const ordinal = part.split(prefix + '["ordinal"] == ')[1]?.split("\n")[0]?.trim()
    let sequences
    if (target === "ll_res") {
      const pairs = part.match(/\[\(r\["sequence"\], r\["command_id"\]\) for r in ll_res\["post_draw_repair"\]\["revisions"\]\] == \[\s*\((\d+), "([^"]+)"\),\s*\((\d+), "([^"]+)"\),?\s*\]/)
      if (!pairs || pairs[2] !== command || pairs[4] !== command + ":ll-fill" ||
          ordinal !== String(next) || JSON.stringify(kinds) !== '["lucky_loser_vacancy","lucky_loser_fill"]' ||
          !part.includes('assert ll_res["draw"] == ll_res["post_draw_repair"]["revisions"][-1]["successor_draw"]')) {
        throw Error("Incomplete atomic LL evidence")
      }
      sequences = [Number(pairs[1]), Number(pairs[3])]
    } else {
      if (ordinal !== 'bye_rev["sequence"] == ' + next ||
          JSON.stringify(kinds) !== '["frozen_ordinary_fallback"]' ||
          !part.includes('bye_rev = bye_res["post_draw_repair"]["revisions"][0]') ||
          !part.includes('assert bye_res["draw"] == bye_rev["successor_draw"]') ||
          !part.includes('assert bye_rev["main_repair_action"] == "frozen_source_bye"')) {
        throw Error("Incomplete BYE evidence")
      }
      sequences = [next]
    }
    for (const seq of sequences) if (seq !== next++) throw Error("Unexpected sequence")
    history.push({version: history.length+1, command, sequences})
  }
  return history
}

const path = "tests/api/test_gen2_l5_post_draw_repair_e2e.py"
console.log(JSON.stringify(witness(readFileSync(path, "utf8"))))
