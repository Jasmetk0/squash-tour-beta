# Experiment 08 — round 8: confirm or reject batch prefetch (DO NOT MERGE)

Start HEAD 91fec58c3c082005418ded3793ff4261717c362b, common base
be945627247998984b065050d9f473dd9bd172cd. Round 7 algorithm unchanged;
new wrapper measures size SQL separately and runs seven reproducibly
randomized adjacent A/B pairs per scenario (seed 1988, window 0 vs 16).
Same actual storage excerpt, SHA256
42dde6d263047b8f870fb5e8a7cea76ad4a62cafcc11cffcddd21823180b441e.
Same generated 128-revision shared and low-sharing fixtures as round 7.
Shared SHA256 c0ea6908ff9d9721a0f9326ed36944cfc931f6d67e5823786a411ce1b5e081e0;
low SHA256 06d8064bf5a1ca695720b7c82e7f973fc07cd7ba923fb25342e04f1a09120367.
Three separate matrices, 42 successful fresh processes. No flush of OS
cache. No new negative suite in this round (round 7 had 16/16); wrapper
only instruments unchanged read algorithm. Exact response SHA identical
within each 14-run matrix, all 128 revisions checked each time, original
fixture hashes unchanged, 4 MiB body cap and existing charge limit checked.
The shared 16 MiB scenario asserts prefetch stops exactly once for each B
run, with cache charge 16,663,271 of 16,777,216 bytes.
No production checkout/native Tour fixture, no real Save, no semantic replay.

## Results

Medians per mode (not the same statistic as median paired relative change).

| Layout / budget | HTTP ms A / B | CPU ms A / B | Process s A / B | RSS KiB A / B | Node SQL A / B | Size SQL time B ms |
|---|---|---|---|---|---|---|
| shared /128 MiB | 184.655 / 208.429 | 182.950 / 209.508 | .8901 / .9522 | 142984 / 139144 | 385 / 50 | 4.948 |
| shared /16 MiB | 161.021 / 169.124 | 161.965 / 169.998 | .8853 / .9499 | 142876 / 140684 | 385 / 152 | 4.446 |
| low /128 MiB | 76.224 / 88.554 | 76.896 / 89.281 | .8108 / .7965 | 136332 / 135308 | 256 / 80 | 7.913 |

Node SQL includes size queries (25,19,40 respectively in B); A size queries 0.
Same fetched body chars in each scenario (17,867,133 shared, 16,888,080 low).
No prefetch stop at 128 MiB. Shared/16 MiB B splits 8 times and stops once.
Same charged cache per A/B in each scenario. Max batch 2,100,026 shared
or 525,440 low. Size-query timing includes execute and fetchall, not
downstream dict construction; not all overhead can be attributed to it.

| Scenario | Median paired HTTP change | CPU change | Process change | RSS change | HTTP B wins |
|---|---:|---:|---:|---:|---:|
| shared/128 | +23.59% | +25.24% | +6.48% | -2.68% | 3/7 |
| shared/16 | -1.70% | -1.73% | +5.37% | -1.59% | 4/7 |
| low/128 | +14.96% | +14.39% | -1.77% | -0.75% | 0/7 |

Individual paired HTTP % changes, in pair order:
shared/128: +47.71, +26.88, +33.11, -19.11, -34.97, +23.59, -10.99.
shared/16: +29.55, -2.87, -4.02, -5.86, +5.31, +8.30, -1.70.
low/128: +12.25, +108.91, +19.19, +8.02, +1.88, +22.89, +14.96.
Variation is large; no formal significance claim. Low-sharing loses all
seven HTTP and CPU pairs. Fewer SQL queries do not imply less latency.
The pressure case has a slightly favorable paired HTTP median but worse
per-mode medians and whole-process paired median. No robust latency win.
RAM decreases modestly in all 21 pairs; this alone is not the goal of this
experiment.

## Reproduction

Linux, Python >=3.11, repository test dependencies. From checkout root:
```sh
tmp="$(mktemp -d)"
python scripts/experiment_rope_confirm.py matrix --budget 134217728 --output "$tmp/shared128"
python scripts/experiment_rope_confirm.py matrix --budget 16777216 --output "$tmp/shared16"
python scripts/experiment_rope_confirm.py matrix --budget 134217728 --layout low --output "$tmp/low128"
```
Actual local commands use the same arguments with
--store saved_v2_excerpt.py in private round8 directory. Compilation passed.
Runner Git blob 1b78a861e655f4330d34f637e37f8238842412d2,
SHA256 1800b6c29e793ed7f9475071859302fee33aa40668863b640cb703231f5e3f9c.
Each results.json contains raw runs and paired effects. Each samples.json
is checkpointed after each process. No new fixture or key committed.

## Decision

Reject the tested eager multi-root batch prefetch family (rounds 5–8) as a
production latency candidate. The stronger repeat matrix fails to confirm
round 7's exploratory wins, despite large reductions in SQLite calls.
Do not spend more rounds tuning window sizes on this generated input.
This does not disprove every possible batch algorithm. No merge or runtime
change. Next separate hypothesis: investigate redundant logical text joins
and hashing on the actual cold history validation path, distinguishing
physical authentication, logical signature and semantic replay. Read actual
call sites before choosing a prototype; only proceed if it changes the
work done without skipping validation. Native fixture and production HTTP
measurement remain blockers for any production claim. Round 2 reproduction
procedure remains available.
