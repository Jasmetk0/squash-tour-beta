# Experiment 06 / round 9 — boundary survival of round 8 attribute sharing

**DO NOT MERGE. Evidence only; no runtime change.** Parent `88bffab0067192b0d9dd83e386ae2db09896255f`. Common baseline `be945627247998984b065050d9f473dd9bd172cd`, isolated B = only round 8 kernel change. Hypothesis: the memory reduction may survive normal copy boundaries but not serialization. This round is intended to falsify the assumption of durable RSS reduction, not repeat the prior retained-history benchmark.

## Production path inspection

At the pinned baseline, calendar_native_sporting_intake.py / CalendarNativeSportingBirthAdvance stores four complete rosters (completed/developed/recovered/target), and verifies roster/identity consistency. project_native_sporting_birth_advance passes existing records into that model. calendar_prospect_birth.py / project_native_birth_sporting_roster retains old checkpoint.players in a sorted tuple with newborns. calendar_native_sporting_checkpoint.py / CalendarNativeSportingCheckpoint holds native_weeks and serializes the whole model to calculate prefix fingerprints. append_native_sporting_week constructs the ledger, and the v12 path model_copy appends events. Thus sharing can survive in-memory construction; the actual fraction of lifetime spent in that representation is unknown. calendar_sporting_week.py / append_sporting_week explicitly reconstructs its checkpoint via model_validate_json(model_dump_json()) on the historical path. No assumption that the native v11/v12 path does a full JSON roundtrip each week.

## Method

Reused local source-exact round 8 kernel and PlayerSportingRecord definitions, common baseline dependency excerpts, fixture and calendar methods. Python 3.13.5, Pydantic 2.13.5, Linux. No complete clone or real fixture, no real SQLite persistence. New synthetic FrozenInput Stage/History models deliberately model only the four roster fields; no Signed birth, authority, real checkpoint hash or actual ledger validation. New script imports repository code directly for reproduction; local benchmark used the existing source excerpts.

Three fresh processes per variant per mode, alternating AB/BA; 256 players, six weeks, W61, seed 1986, mixed-age fixture from round 8, both variants identical inputs. Retain all four roster references per week. In deepcopy mode deeply copy the entire synthetic history each week (actual PlayerSportingRecord.__deepcopy__). In weekly_json mode serialize and validate full synthetic history each week. Each subsequent development consumes the last target roster. After timed loop, gc.collect then record current Linux VmRSS and process high-water ru_maxrss BEFORE object census/serialization. Linux RSS readings from these two APIs may differ slightly. Census counts unique live pair/tuple identities. Then serialize entire history, compute digest, release history references, GC and validate JSON again; report post-reload current RSS and process peak. This is same-process rehydration, not an actual fresh-process restart; allocator history and previous peak can persist. Reload wall includes serialization/hash/release/GC/revalidation, not just parsing. Fixture preparation excluded, not separately timed.

## Results (medians, three fresh processes per cell)

| Mode | A wall s | B wall s | A CPU s | B CPU s | A peak MiB | B peak MiB | A live pairs | B live pairs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| retain | .123743 | .105567 | .123433 | .105562 | 104.269531 | 99.152344 | 89148 | 14741 |
| deepcopy | .189759 | .164488 | .189765 | .164312 | 108.273438 | 103.007812 | 89148 | 14741 |
| weekly_json | 1.405504 | 1.120472 | 1.405310 | 1.119900 | 287.480469 | 286.644531 | 350208 | 350208 |

| Mode | Current RSS A/B MiB | Live tuples A/B | After reload current RSS A/B MiB | After reload peak A/B MiB |
|---|---|---|---|---|
| retain | 104.476562 / 99.343750 | 1564 / 383 | 259.503906 / 259.511719 | 259.292969 / 259.343750 |
| deepcopy | 108.441406 / 103.187500 | 1564 / 383 | 259.507812 / 259.515625 | 259.359375 / 259.359375 |
| weekly_json | 268.992188 / 265.191406 | 6144 / 6144 | 260.816406 / 260.820312 | 287.480469 / 286.644531 |

After final rehydration **every mode/variant has 350208 distinct pairs and 6144 distinct attribute tuples** (6*4*256*57 and 6*4*256). All 18 processes produced exact same complete history SHA-256 `414adae0881e3ec4c422598310276f2406e3dbadfd2547d5bc9230b44fddbbf8`; each restored payload digest also matched. No canonical payload change.

Wall samples:
- retain A .133147,.123743,.118279; B .117591,.105487,.105567
- deepcopy A .189759,.206974,.188012; B .195015,.164488,.144607
- weekly_json A 1.405504,1.188811,1.460899; B 1.041122,1.120472,1.160453

Median reload wall A/B (s): retain .559648/.466289; deepcopy .448586/.499484; weekly_json .368014/.368396. Reload CPU A/B (s): retain .556972/.465660; deepcopy .443856/.499494; weekly_json .366119/.368396. Reload code identical; do not attribute noisy timing variation to candidate. No durable speedup claim.

Exploratory larger retain case, one run per variant (512 players, 8 weeks), not a replicated measurement: before reload A/B peak 119.511719 / 106.007812 MiB, live pairs 225663 / 29541, after reload pairs 933888 for both, current RSS 514.820313 / 514.804688 MiB. Digest equal `b4cc0adc1303677eba4c5aa2b617221707b3fb1ad3ce1eef4c04366a86c49a48`.

## Conclusion and decision

Sharing survives ordinary deep copy (83.46% fewer live pairs in retain/deepcopy, roughly 5 MiB lower peak in this small fixture); JSON rehydration entirely destroys the identity benefit. Weekly JSON peak differs only ~0.29%; final reload RSS virtually identical. The previous 24.67% retained-history result must NOT be advertised as a persistent Save/restart RAM improvement. The timing medians are encouraging but short, noisy, and do not establish native benefit. Keep round 8 experimental; do not merge on this evidence. A genuine native heap census must locate which owners retain shared references vs reconstruct them. No production interning/dedup introduced; it would need separate lifecycle and safety evidence.

## Reproduce

Copy this script and benchmark_sporting_attribute_sharing_experiment.py into the same neutral directory. A = baseline, B = only round 8 runtime commit applied to baseline, not all experiment commits.
```bash
H=/absolute/path/benchmark_sporting_attribute_boundaries_experiment.py
for mode in retain deepcopy weekly_json; do
  for i in 1 2 3; do
    if ((i%2)); then v='A B'; else v='B A'; fi
    for x in $v; do
      PYTHONPATH="/path/to/$x/src" python "$H" "$mode" --n 256 --weeks 6
    done
  done
done
```
Next: if true fixture accessible, measure the real v11/v12 ownership and serialization boundaries; otherwise open a new independent hypothesis rather than rerun these synthetic boundaries. Draft open, no shared baseline/CI mutation.
