# Experiment 06 / round 3 — indexed terminal sporting roster projection

**DO NOT MERGE.** Baseline `be945627247998984b065050d9f473dd9bd172cd`; parent `8ba323e576b9fa03bbd1d1d3279f08c54a9a17a4`. The actual changed file is byte-identical to the common baseline before this change. Round 1 calendar and round 2 ranking hash changes are excluded from this A/B.

## Hypothesis
`CalendarNativeCompetitionCheckpoint.players` projects accepted tournament effects using `terminal_players`. The latter traverses and reconstructs the complete roster tuple for each match, although the accepted match contains just two effects. Complexity of roster traversal is O(P*M). Index player ID -> original roster position once, copy the tuple to a list once, apply each accepted effect sequentially, then return one tuple. Roster order within each match is preserved by sorting the affected indices. Exactly the same model_copy count and three copied fields, same last-effect-wins behavior for duplicate effects, no changes to draws, RNG, match simulation or source validation. Unknown effect IDs still ignored by this projection; this is not a new authorization boundary. Duplicate roster IDs and non-tuple or <3-match batches retain the previous scan implementation. Weekly reset, match ledger, and replay checks are unchanged. Master §17.4 and AGENTS determinism rules apply.

## Own profile and differential check
CPython 3.13.5, Pydantic 2.13.5, Linux x86_64 AMD EPYC 9V74 shared container. Profile: 1040 players, 7 matches, 100 independent calls. Baseline 752,602 calls / 0.128 s, including 728,700 generator calls. Indexed 27,202 calls / 0.018 s. Both 1,400 model_copy calls. cProfile timing separate from uninstrumented timing.

1,152 differential cases passed: 4 population sizes, 6 match counts, 8 seeds, 6 roster/effect variants (reversed/duplicate roster, duplicate/unknown/empty effects plus normal). Compared complete Pydantic JSON outputs and unchanged-player reference sharing, including zero-match original identity. Synthetic rows mirror field layout but are NOT actual PlayerSportingRecord, and effects are SimpleNamespace, not validated match records. No full production checkout because DNS resolution of github.com fails; no native fixture. Added production model differential pytest separately, not run here. Baseline function copied from pinned source verbatim except function name; candidate copied into actual module. No source integrity or Save/restart claim.

## A/B
Five fresh processes per variant per completed case, alternating AB/BA; seed 1986. Fixture generated once per process; each repetition starts with same immutable input roster, not cumulative simulation. Kernel includes index construction and all model_copy calls. Wall/CPU seconds are per process including all repetitions, prep separately; peak RSS process-wide includes fixture and post-timing digest. Digests match across all measured runs. No 10,000-player result claimed: attempted extended matrix hit local command timeout before reporting that case.

| Players | Matches | Reps | Variant | Wall s | CPU s | Prep wall s | Prep CPU s | Total wall incl prep s | RSS MiB |
|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
|1040|1|1000|A|.037281|.037286|.058972|.058974|.099145|99.023438|
|1040|1|1000|B|.039785|.039788|.060386|.060389|.097992|99.027344|
|1040|3|1000|A|.126388|.126393|.050012|.050013|.175507|99.023438|
|1040|3|1000|B|.064450|.064429|.050418|.050405|.115704|99.027344|
|1040|7|500|A|.148148|.148154|.053800|.053803|.202556|99.023438|
|1040|7|500|B|.045635|.045640|.054580|.054571|.102912|99.148438|
|1040|31|150|A|.204887|.204895|.055054|.055046|.257941|99.152344|
|1040|31|150|B|.027091|.027093|.049524|.049526|.076303|99.269531|

Kernel speedups: 3 matches 1.96x (-49.0%); 7 matches 3.25x (-69.2%); 31 matches 7.56x (-86.8%, stress case only; not evidence that native batches are this size). 1 match +6.7% (absolute 2.504 microseconds per call; wrapper and noise); no meaningful RSS reduction, index/list may increase temporary memory. 7-match absolute saving ~0.205 ms per call; if called often in replay, potential savings accumulate but native call count/time share unknown. No claim of whole-engine breakthrough.

Wall samples:
- 1 A .040173,.036933,.037281,.036878,.041451; B .037606,.037351,.040227,.045043,.039785
- 3 A .126388,.128814,.123444,.116361,.128708; B .065269,.064450,.065287,.064268,.064162
- 7 A .147025,.148756,.160370,.147388,.148148; B .045699,.045063,.042626,.048332,.045635
- 31 A .222559,.198170,.204887,.211078,.197879; B .027091,.026890,.026779,.027135,.027769

Output SHA-256:
- 1 eea73ad2eb9721a899e101862fa3f619b2db82b6343b863d56f1d09d98844774
- 3 8775142b5373d6e7ac64381b0c8acd633089ecf7821fa788c2a0fd90a346cab5
- 7 f5c00e520886449758bfe883bd33af388d1aac6a7677bb8a7af878a0b035b4c0
- 31 d965fdf1f8ed861776d204a242197c7f844911062b00d5931e7754712c8cde63

## Reproduction
```bash
H=scripts/benchmark_terminal_roster_experiment.py
python "$H" A --verify
python "$H" A --m 7 --reps 100 --profile
python "$H" B --m 7 --reps 100 --profile
for spec in '1 1000' '3 1000' '7 500' '31 150'; do
  read -r m reps <<< "$spec"
  for i in 1 2 3 4 5; do
    if ((i%2)); then v='A B'; else v='B A'; fi
    for x in $v; do python "$H" "$x" --n 1040 --m "$m" --reps "$reps" --seed 1986; done
  done
done
PYTHONPATH=src python -m pytest tests/domain/test_terminal_roster_experiment.py
```
For production A/B, cherry-pick only this round onto disposable worktree at common baseline. Use same real native checkpoint with v12 competition events, record batch distribution and actual count of terminal_players calls, profile cold/warm projection and full transition, compare player payloads and checkpoint fingerprint, restart from identical Saved SQLite. Do not run nightly matrix. No merge or shared CI changes. If checkout remains unavailable next turn, use independent hypothesis or narrow production-domain proof via retrieved source modules, not repeated synthetic timings.
