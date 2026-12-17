# Phase 10I · Paired full W52 semantic development RNG witness

**Isolated opt-in test only.** Executable base
`677216f3a91a4ed0599d38fda9d19e51e1cac950` (Phase 10H RNG experiment).
No production module, RNG algorithm, old Saved history, default, or workflow
changed on this proof branch.

| Witness | Arm A | Arm B |
| --- | ---: | ---: |
| Generated players at founding | 64 | 64 |
| Completed reviewed windows / editions | 4 / 8 | 4 / 8 |
| Actual Q/Main matches / rallies | 79 / 4,099 | 79 / 4,099 |
| Cold exact Saved boundary | S2 W1 | S2 W1 |
| Whole anchor-free replay | 90 commands, 74 successor revisions | 90 commands, 74 successor revisions |
| Final SQLite (no drafts) | 14,082,048 B | 14,082,048 B |
| Local elapsed including replay | 167.515 s | 188.171 s |

Both arms retained the **same authenticated parentless genesis**. All 74
new Save IDs per arm were disjoint. Of 53 sampled weeks (initial week and
52 transitions), 52 sampled weekly Save IDs, 49 checkpoint hashes (first
different at S1 W5) and 49 ranking snapshot hashes differed. All 79 match
log anchors differed. All sampled sporting/lifecycle/Health/ranking
**values** matched. Both arms had a signed AI Turn Pro decision at
S1 W24, and one authentic retirement at S2 W1. The final official
ranking had 55 players and 87 counted results. Each full record was
reconstructed and verified under that history's exact own fingerprints.
This distinguishes recurrence of signed sporting behavior from equality
of storage bytes; distinct authenticated histories must not be rewritten
as one.

The separate authenticated archive scan found **zero sporting differences
across all 79 matches**, including timeline, stamina and physical
effects. It also checked that all **15 real Qualification winners** per
arm each played in the corresponding Main draw. The same professional
first appeared in the published official ranking at **S1 W25**, one
week after Turn Pro. Eight focused historical/new development-kernel
controls passed. The first archive reader attempt assumed a three-part
match ID and stopped on the shared four-part qualifier-section format;
the scanner was corrected without resimulating either season and the
final signed scans passed on both untouched stores.

[Compact evidence](evidence/gen2-phase10i-paired-semantic-rng-w52.json)
contains exact silent-boundary and terminal claims, and case-specific
qualification counts.
## What qualifies as equality

Two genuine native opening reviews/confirmations load the same reviewed
generated W52 Package. The runtime sees the same Run, sporting Branch,
player identities, and commands. The harness injects only separate real
Save UUID streams into the loopback Admin's UUID issuer. It never edits an
already Saved row, bypasses validation, joins histories, changes a sporting
RNG, or compares a replay to the other arm's signed bytes.

Every actual Week/Season Transition is explicitly confirmed and Saved.
For the comparison we retain the entire current `PlayerSportingRecord` for
each player, lifecycle player records (including age, professional and
retirement dates, and tie-break tokens), Health player profiles, and
published ranking positions/points and each counted result. In ranking
result rows only the signed `source_fingerprint` is compared separately by
recording the official snapshot hash, not treated as player sport. In Turn
Pro decisions only the signed `source_state_fingerprint` is excluded;
decision kind, effective week, perceived inputs and recorded chance/draw
provenance stay in the comparison. The initial week is included.

A separate read-only history scan uses the validated directory, explicitly
typed authenticated checkpoint events and owners. It confirms the matches
present in the live witness and then compares each match's complete seed,
inputs, result/set scores, scored/non-scored rally values, timeline events,
stamina transitions, and player effect values. The named omissions in the
sport comparison are only the exact hash-chain links
(`input_snapshot_hash`, per-event prior/self hashes, linked rally and
timeline hashes, final log hashes) and the three signed input/result/source
fingerprints on each player effect. The original signed records remain
separate and each independently replays from its own original opening. The
read-only scan checks that none of the signed SQLite bytes changed.

The fields are reviewed explicitly using the shared synthetic campaign
fixture. This is **not automatic player Entry**. The Turn Pro decision,
retirement, ranking changes and actual matches are real Gen II behavior;
the edition-field selection for the experiment is fixture-owned. These are
two trajectories of one complete generated season through cold S2 W1, not
evidence for arbitrary roster births, private FAX, historic ATP, multiple
different seasons under v2, general different branch identity, or default
policy adoption.

## Reproduce

On pinned Linux Python 3.11 in the experimental checkout, generating
disposable SQLite files (fresh output path):

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.paired_semantic_rng --out PATH
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.paired_semantic_saved_results --out PATH
PYTHONPATH=src:. python -m pytest -q tests/domain/test_calendar_sporting_week_kernel_equivalence.py
```

The live comparison names `match_state_effects_sha256` for the *full signed*
effect records, so this value can legitimately differ with different
technical authorities. The supplemental comparison separates those exact
signed links from the before/after physical values and also checks timeline
and stamina details. The compact evidence excludes local paths and SQLite
contents. Use these tools only on the two generated proof copies. They do not
change a runtime default, dispatch CI, or trigger a release.
