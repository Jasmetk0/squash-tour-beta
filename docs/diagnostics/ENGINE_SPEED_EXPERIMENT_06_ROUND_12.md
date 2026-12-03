# Experiment 06 / round 12 — reuse the unchanged v12 source fingerprint within a bracket

**DO NOT MERGE.** Parent `4589b3ee68ddc75f2e80ce24a13fe718112e7d0f`, shared baseline `be945627247998984b065050d9f473dd9bd172cd`. The whole play_native_tournament function is identical at both pinned refs before the patch; round 3 changes another function in the same file. A/B models only the source hash reuse, without earlier optimizations.

## Source and hypothesis

In play_native_tournament, the unchanged checkpoint fingerprint is read in inner_command, then in the round baseline hash once per round, and again in the final event constructor. Four reads for a 4-entrant bracket (2 rounds), five for an 8-entrant bracket (3 rounds). The v12 property's implementation is canonical_hash(self.model_dump(mode="json")), so this repeatedly serializes the whole historical owner. The tournament reads the initial checkpoint and replaces prior_players at round boundaries; the successor is a new model_copy after the event. Reuse the initial fingerprint only for the exact CalendarNativeCompetitionCheckpoint class and only within one invocation. ForkCompetitionView, v11 and other/subclass inputs retain later recomputations. The first hash is still evaluated at the inner_command stage, before any match. No persistent cache, no altered hash format, no replacement of per-round player or authority fingerprints, no skipped event validation.

The guard does not prove deep immutability of every nested object; production verification must confirm the synchronous reducer and its callees do not mutate the source, including nested metadata, and no concurrent external mutation is supported. Local measurement does not establish that property across the full reducer. Existing real-domain fixture is targeted by new regression test.

## Measured evidence and boundary

Executed local Python 3.13.5 / Pydantic 2.13.5, Linux, synthetic frozen Checkpoint/Stage/Row models with 57 artificial attributes and 4 stored rosters per week. Exact canonical_hash expression and v12 fingerprint property body transcribed from baseline. Kernel models the exact count of source-hash reads and three per-round canonical hashes; synthetic round/slot values and same terminal roster used each round, no actual matches or full reducer. No original or candidate production function executed locally. DNS still blocks git checkout ("Could not resolve host: github.com"). New repository regression test is **unrun**. The benchmark script itself is standalone and uses no repository imports. No actual v12 payload or native replay claim.

72 differential cases: 1/17/64 players, 0/1/4/12 weeks, seeds 1986–1988, 2/3 rounds; identical ordered hash lists, unchanged source payload. All benchmark digests equal across both variants per size.

cProfile, 128 players, 4 weeks, 3 rounds: 5 -> 1 source fingerprint calls, 8 -> 4 total canonical_hash calls, 389 -> 385 model_dump calls (384 per-round row dumps unchanged); cumulative .428 -> .121 s, separate from ordinary samples.

## A/B measurements

128 players, seed 1986, three rounds, three fresh processes per variant/scene alternating AB/BA. Wall/CPU includes all modeled fingerprint reads and round hashes, excludes fixture creation and final digest. Peak RSS process-wide includes fixture/imports. All values medians.

| Weeks | Variant | Wall s | CPU s | Prep wall s | Prep CPU s | Peak MiB |
|---:|---|---:|---:|---:|---:|---:|
|1|A|.132167|.131932|.005024|.005023|99.902344|
|1|B|.070222|.070227|.005721|.005720|99.640625|
|4|A|.378175|.378172|.009962|.009602|114.519531|
|4|B|.161631|.161592|.009652|.009653|113.632812|
|12|A|.894004|.894000|.068904|.067522|143.890625|
|12|B|.186989|.186987|.060329|.060330|143.890625|

12 weeks: 4.78x / -79.08% modeled kernel wall; unchanged peak RSS. 4 weeks: 2.34x; 1 week: 1.88x. No inference to tournament, transition, Save or whole-season speed. Per-round state changes, other hashes, health, match simulation and validation are not timed. No significant RAM saving. Absolute gains depend on historical payload size and number of actual v12 tournament invocations; profile actual native path before any integration.

Wall samples:
- 1 A .127308,.132167,.195160; B .086759,.067263,.070222
- 4 A .378175,.405673,.351000; B .184095,.161631,.151043
- 12 A .894004,.908278,.846547; B .171752,.188447,.186989

Aggregate SHA-256 per size:
- 1 09e9af2091ff349587afb80ae59f78577347238eed14e4375460617b3ff65113
- 4 eb3f84c9e693a1e1f5b8533216ecc687a52f66700ef164882b27b2958bc94971
- 12 cc5c7c1efd0cd8c64af2b71af648784263dda85479361710ab41fc7534b62180

## Reproduce

```bash
H=scripts/benchmark_v12_source_fingerprint_experiment.py
python "$H" A --verify
for w in 1 4 12; do
  for i in 1 2 3; do
    if ((i%2)); then v='A B'; else v='B A'; fi
    for x in $v; do python "$H" "$x" --weeks "$w"; done
  done
done
python "$H" A --profile --weeks 4
python "$H" B --profile --weeks 4
PYTHONPATH=src python -m pytest tests/domain/test_v12_source_fingerprint_experiment.py tests/domain/test_calendar_native_competition.py
```

For real A/B use disposable worktrees on common baseline and only this round runtime patch (no round 3 changes). Use genuine v12 saved history with 4/8-entrant native bracket authority; record source/round hash calls, event/match/successor complete payloads, restart/authoritative replay and wall/CPU/peak RSS. Confirm actual call-path use (global-slot execution may be separate). Do not merge before this. Next if fixture inaccessible: another independent hypothesis or a concrete integration verification path, not repetition of synthetic hash measurements. No shared workflow/base edits.
