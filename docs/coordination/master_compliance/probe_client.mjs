// Static audit of client-side validation and lock filtering. Extract only the pinned TS functions.
import { readFileSync } from "node:fs"
import { createHash } from "node:crypto"

function check(saved, page, match, tournament, panel) {
  function lines(text, a, b) { return text.split("\n").slice(a - 1, b).join("\n") }
  const body = lines(saved, 6, 11) + "\n" + lines(saved, 21, 83)
  const js = body.replace("export ", "")
    .replaceAll(": unknown", "").replaceAll(": string", "").replaceAll(": number", "")
    .replace(/\): value is (string|number)( \| null)? =>/g, ") =>")
    .replace(": ViewerPlayers | null", "").replace(/ as Partial<ViewerPlayers?>/g, "")
    .replace(" as ViewerPlayers", "").replace("new Set<string>", "new Set")
  const validate = Function("payload", "run", "source", js +
    "\nconst validated = verifiedViewerPlayers(payload, run, source.branch)\n" + lines(page, 156, 158))
  const row = {
    player_id: "A", name: "Player", country_code: "CZE", age: 24, status: "active",
    identity_source: "initial_world", tour_entry_season_index: 1, tour_entry_week: 1,
    current_ovr: null, potential_ovr: null, current_form: null, match_sharpness: null,
    long_term_fatigue: null,
  }
  let allowed = 0, rejected = 0, batchAllowed = 0, batchRejected = 0
  for (let week = 1; week <= 61; week++) {
    const source = {week, branch: "B"}
    const payload = {schema_version: "viewer_players.v1", product_run_id: "R", viewer_branch_id: "B",
      season_index: 1, week, player_count: 1, active_player_count: 1, retired_player_count: 0, players: [row]}
    const expect = (data, valid) => {
      if (Boolean(validate(data, "R", source)) !== valid) throw Error("week " + week)
      if (valid) allowed++
      else rejected++
    }
    expect(payload, true)
    expect({...payload, players: [{...row, tour_entry_season_index: null, tour_entry_week: null}]}, true)
    for (const patch of [{product_run_id:"X"}, {viewer_branch_id:"X"}, {week:week % 61 + 1},
      {player_count:2}, {active_player_count:0}, {schema_version:"other"}]) {
      expect({...payload, ...patch}, false)
    }
    for (const patch of [{current_ovr:0}, {potential_ovr:0}, {current_form:0}, {match_sharpness:0},
      {long_term_fatigue:0}, {diagnosis:"unknown"}, {tour_entry_season_index:2},
      {tour_entry_week:null}, {tour_entry_week:week + 1}]) {
      expect({...payload, players:[{...row, ...patch}]}, false)
    }
  }
  for (const src of [lines(match, 47, 57), lines(tournament, 33, 49)]) {
    const parse = Function(src.replace("(value: string, cs: boolean): number[]", "(value, cs)") +
      "\nreturn parseSeeds")()
    for (const cs of [true, false]) {
      const hundred = Array.from({length: 100}, (_, i) => i)
      for (const [value, expected] of [["", []], [" +7, -3, 0 ", [7,-3,0]], [hundred.join(","), hundred],
        ["9007199254740991", [9007199254740991]]]) {
        if (JSON.stringify(parse(value, cs)) !== JSON.stringify(expected)) throw Error(value)
        batchAllowed++
      }
      for (const value of ["1,+01","-0,0","1,","1.5","2e3","9007199254740992",hundred.join(",") + ",100"]) {
        try { parse(value, cs) } catch (e) { if (!e.message) throw e; batchRejected++; continue }
        throw Error(value)
      }
    }
  }
  const lockFilter = Function("previous", "retained", "return " +
    lines(panel, 298, 299).trim().replace("const nextLocks = orderedPreviewFieldLocks(", "").slice(0, -1))
  const ids = ["A","B","C","D"]
  let kept = 0, dropped = 0
  for (let mask = 1; mask < 15; mask++) {
    const retained = ids.filter((id, i) => mask & (1 << i))
    for (const id of ids) {
      const locks = [{player_id:id, field:"height"}]
      const filtered = lockFilter({field_locks:locks}, retained)
      if (filtered.length !== Number(retained.includes(id))) throw Error("lock filter")
      if (filtered.length) kept++
      else dropped++
    }
  }
  return {allowed, rejected, batchAllowed, batchRejected, kept, dropped}
}

function read(path, expected) {
  const data = readFileSync(path)
  const id = createHash("sha1").update("blob " + data.length + "\0").update(data).digest("hex")
  if (id !== expected) throw Error("Use unmodified 0cd7334f with LF for " + path)
  return data.toString("utf8")
}

console.log(check(
  read("web/src/pages/viewer/people/viewerPlayerDirectory.ts", "3cf47d5fe117e55d9d4182a4aabe5ed1de7bd7cf"),
  read("web/src/pages/viewer/explore/ViewerPublicComparisonPage.tsx", "71444b08c14fa2dda6c1b6d564ff82fefb13a19b"),
  read("web/src/pages/MatchTestLabPage.tsx", "ca443a3ee81b7a75ebdecf81150759fb2dfa12c4"),
  read("web/src/pages/TournamentTestLabPage.tsx", "021ae88ab977a93400d19c1bcc0aaaeebf22e7de"),
  read("web/src/components/RunInitialWorldSetupPanel.tsx", "b67507a34d888c64525f528647c974e324858155")
))
