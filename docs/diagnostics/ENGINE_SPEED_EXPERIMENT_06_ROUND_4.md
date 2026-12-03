# Experiment 06 / round 4 — stronger source-exact evidence for round 3

**DO NOT MERGE. No new runtime optimization.** Parent and measured candidate `6e8f5b64d39b45fd491666756101866670dfc8e9`; baseline `be945627247998984b065050d9f473dd9bd172cd`. This round removes surrogate player/effect classes from round 3's benchmark, rather than collecting another weak microbenchmark.

## Retrieval and evidence boundary

Local `git ls-remote https://github.com/Jasmetk0/squash-tour-beta.git HEAD` failed with "Could not resolve host: github.com". Retrieved pinned source via the GitHub connector, copied exact definitions into an isolated executable file, and checked their source lengths and FNV-1a fingerprints against connector text before executing each fragment. All checks passed:

| Source fragment | Ref | Characters | FNV-1a |
|---|---|---:|---|
| FrozenInput | baseline | 101 | 6a1e20b4 |
| DevelopmentTiming + copy helper | baseline | 1001 | 96df5524 |
| canonical attribute catalog | baseline | 1743 | 8395dd3f |
| PlayerSportingRecord | baseline | 2394 | e49c115f |
| CalendarMatchEffect | baseline | 482 | cb291d7b |
| terminal_players | baseline | 726 | c14688cd |
| scan + indexed terminal_players | round 3 head | 1750 | f11947af |

These are exact copied definitions, NOT imported production modules. No mock replacement of the player model or its validator; actual field constraints and all 57 canonical attributes are exercised. Synthetic match envelopes are still SimpleNamespace objects and provenance hashes are placeholders. No accepted native ledger, complete checkpoint, real Saved SQLite, authoritative hash chain, or full application test is claimed. FNV plus length is a transcription check, not security authentication. The new script imports repository models directly for reproducibility in a real checkout; this import-based script itself could not be run locally. Local measurement used the verified excerpts, including baseline directly from its pinned source. No calendar or ranking fingerprint code executed.

## Correctness

324 differential cases (3 roster sizes 4/17/1040, 6 match counts 0/1/2/3/7/31, 3 seeds 1986–1988, 6 roster/effect variants). Full canonical JSON equality, unchanged reference sharing, input non-mutation, and **114,642 successful player JSON round-trip validations**. Additionally checked final three state fields against an independently accumulated per-player state for each of the 54 ordinary fixtures. Noncanonical duplicate/reversed rosters and duplicate/unknown/empty effects tested for compatibility with the original projection; this is not source authorization.

Aggregate digest: `209b6d6238a7e26356f1a7d81c4080f660faf96e46e0c671719d8a67e41b14d2`.

## Fresh-process A/B

CPython 3.13.5, Pydantic 2.13.5, Linux container. 1040 players, seed 1986, randomized canonical attributes, valid Pydantic effects with before/delta/after state and repeated participants across matches. Five fresh processes per case/variant, alternating AB/BA. Same immutable input reused for each repetition; includes index construction and all projection work, not fixture creation or digest. RSS sampled after timing, before digest. Preparation includes fixture only, excludes imports, process CPU separately recorded. Median of total per-process times. No candidate-only precomputation.

| Matches | Reps | Variant | Wall s | CPU s | Prep wall s | Prep CPU s | Total s | Peak RSS MiB |
|---:|---:|---|---:|---:|---:|---:|---:|---:|
|1|2000|A|.083494|.083419|.078609|.078611|.163383|99.140625|
|1|2000|B|.078790|.078796|.072369|.072372|.156934|99.148438|
|7|1000|A|.305884|.305860|.073806|.073807|.382612|99.269531|
|7|1000|B|.087625|.087630|.073751|.073712|.162456|99.273438|
|31|300|A|.432570|.432491|.082570|.082572|.503931|99.386719|
|31|300|B|.054542|.054547|.072881|.072710|.126710|99.515625|

7 matches: 0.305884 → 0.087625 ms/call, **3.49x, -71.35%**. 31 matches stress: 1.441901 → 0.181806 ms/call, **7.93x, -87.39%**. Single match 0.041747 → 0.039395 ms/call; noisy overlap, not a proven gain or regression. No meaningful RSS reduction. Absolute seven-match gain only 0.218259 ms per invocation; no native frequency or end-to-end inference.

Wall samples:
- 1 A .085045,.083494,.085131,.082183,.078522; B .078790,.084565,.081122,.077638,.077394
- 7 A .305884,.325618,.296551,.301914,.333537; B .088705,.083027,.083225,.091362,.087625
- 31 A .438291,.407487,.441559,.432570,.426979; B .053702,.054542,.052168,.055005,.055066

All ten digests per match count identical:
- 1 `010dc747f9b4a57fd528ee4b0988115449eaae85b70f16a1db7e45fb231b832e`
- 7 `556a388ec7850fb3d33712d2cfd7a804087dcd7bc2ba53f334e317b0208546ad`
- 31 `f2c25fa853d804e63f4664249fe826f71a682b855e74781c5c928b8a04cd1cc1`

## Reproduction on a full checkout

Use only round 3's runtime change on common baseline plus this benchmark script (no ordinal/hash modifications). The scan body is original baseline, differing only in function name.

```bash
export PYTHONPATH=src
H=scripts/benchmark_terminal_roster_real_models_experiment.py
python "$H" A --verify
for spec in '1 2000' '7 1000' '31 300'; do
  read -r m reps <<< "$spec"
  for i in 1 2 3 4 5; do
    if ((i%2)); then v='A B'; else v='B A'; fi
    for x in $v; do python "$H" "$x" --m "$m" --reps "$reps"; done
  done
done
```

Next: this new correctness evidence completes the source-exact follow-up for round 3. Do not repeat the same test. If real fixture remains inaccessible, pursue a different independent bottleneck or source-exact full candidate verification of round 2. No shared workflow changes; Draft open.
