# ATP Earth Phase VI · W52 in managed Gen II

Internal synthetic pilot, HOLD. See [Phase V provenance](ATP_NATIVE_PHASE_V.md) for the combined PRs and [#2458](https://github.com/Jasmetk0/squash-tour-beta/pull/2458) for exact revisions, tested trees and current acceptance. Keep the existing Gen II career format. No change of RNG or production sporting policy.

## Use in Admin

1. Open the managed Admin and start a new Gen II career. Select **ATP Earth · W52 · 2 seasons (synthetic)** or **ATP Earth · W52 · 2 syntetické sezóny** in Czech.
2. Enter a name, preview the request and expand the qualification weeks and Main sizes. Check the ten events, the Entry windows and ranking publication weeks. Confirm the reviewed creation once. The existing managed recovery path retains the command if confirmation is interrupted.
3. Review the portfolio schedule, execute it and explicitly Save. Advance and Save each week, reviewing due applications, Draws, playable slots and results. The selected event controls the detail view. Changing that selection must not write a sporting result.
4. Reopen the same managed career to continue. The calendar has a third season for rollover verification, with no scheduled events after S2. There is no automatic repeating schedule.

Only the exact server profile `synthetic-w52-atp-two-seasons-v1` is used. It is discovered through the existing same-origin profile endpoint. The original server catalogue stays unchanged. A missing, unavailable or rejected optional profile leaves the other careers accessible. The client verifies the revision digest and ten ordered edition IDs. The server compiles a code-owned selection and verifies its fingerprint before admission. No caller path, custom rule, roster, seed or arbitrary package upload. The creation preview and confirmation still use the normal server-owned identity and stale-review check.

### Reading the dates before Confirm

The edition selector keeps its original short label. The week in that label is the start of qualification. The review also shows Main entry, Q close, ranking publication, Draw, Q size, qualifying places and the actual Main weeks. Dates come from the compiled portfolio and use the Run calendar.

* The first large S2 event opens Main applications in **S1 W51**. Main closes and the ranking is published in **S1 W52**. Qualification applications close in S2 W01 and the Draw falls in S2 W03. Play starts with Q in S2 W04, followed by Main in S2 W05. Only administrative work crosses the boundary.
* The final S2 event has 192 Q places and 24 advance. Main runs from S2 W51 through S2 W52. No Main round is played in S3.

The optional `w52_review` metadata uses zero-based Run ordinals. Older profiles without that field keep the original label-only view. A partial set or inconsistent dates or sizes prevent optional profile discovery. The catalogue for other profiles stays available. This display does not supply command inputs or alter the pinned package fingerprint.

## Exact synthetic scope

The reviewed package source is `6daba78f03543e241799c58c0058cf25df75461c30cabf286620c6213f667b77`. The match engine plays squash. It uses a generated pool of 592, seed 802 and a W52 calendar starting in 2030. The independent ten-edition fixture must equal the managed selection, including nominations, availability, component revisions and schedule.

| Field | Count | Q and Main | Planned played matches |
| --- | ---: | --- | ---: |
| Standard large | 7 | 16 sections of 8, Main 128 | 7 × 239 |
| Expanded large | 1 | 24 sections of 8, Main 128 | 295 |
| Small padded | 2 | 2 sections of 3, Main 6 | 2 × 9 |

The eight large events model draw capacity only. Each uses 32 Main seeds. Q starts at W9, W20, W33 and W50 in S1 and W4, W20, W33 and W50 in S2. Main opens the following week. At year end the last three Main rounds are in W52. No edition crosses a Run season. The first S2 large event opens Entry in S1W51 and reads S1W52. Large winner points change from 100 to 111 in S2. These are invented values. The separate [16-to-32 transition](https://github.com/Jasmetk0/squash-tour-beta/pull/2458#issuecomment-8075271560), [Saved LLs](https://github.com/Jasmetk0/squash-tour-beta/pull/2458#issuecomment-8074712071), split ranking dates and Best N changes have separate evidence. Do not assign those features to this campaign.

## Reproduction and evidence

* Run `tests/api/test_gen2_managed_w52.py` with pytest. The explicit browser test requires the built web app, local Chrome, `CHROME_BIN` and `SQUASH_MANAGED_BROWSER=1`. The HTTP probe goes through the first Saved Draw and cold root Replay. The browser test covers preview, confirmation, schedule, manual Save, W2 and a read-only reopen. Neither runs the whole season in Chrome.
* The [staged acceptance](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/51930909545) checks out `a8a2490099536a3e74f534b7651b118b1e593eec`, before the managed adapter and subsequent validation refactors. It uses native Preview and confirmation with the same package input, then separate Saved copies and process restarts. Read the actual step results before assigning credit. A stop at W26 is not a full season.
* With `PYTHONPATH=.:src`, run `python -m tests.support.ordinary_campaign_stage <new-directory>` to start. For each later checkpoint supply a new directory and `--previous <last-complete-directory>`. The new linear stops are 2, 9, 10, 11, 26, 53, 65, 78, 91, 103 and 105. The original boundary weeks 53, 78 and 105 still correspond to S2W1, S2W26 and S3W1. On the first invocation only, append `--managed` to create through the managed Admin, shut the server down and take a private SQLite backup. All later play uses native Gen II on the copy. The initial Admin run stays at W1. No path to an existing managed career is accepted. Keep each SQLite file and manifest private. A replay-ready manifest alone does not certify Replay. If interrupted after the final cold check, use a fresh destination and `--retry-replay <final-directory>` on the same code and package.
* On season boundaries compare match identities, round-level points, the 52-week validity and counted results with the published ranking. Require an anchor-free Replay from the original root to the exact final Saved revision. Do not combine independent partial careers into a single pass.

## Integration limits

Keep the native opening ranking review and carry evidence when composing with #2462. Preserve #2465 imported-career restrictions and distinguish the new-run profile from a portable import. Separate patch comparisons do not prove combined gameplay. The [coverage map](https://github.com/Jasmetk0/squash-tour-beta/pull/2422) remains an offline review instrument. The pilot neither approves a historical edition nor grants redistribution rights. Historical ATP 2000, the full 2000–2026 campaign, a general import UI and further replacement windows remain open.
