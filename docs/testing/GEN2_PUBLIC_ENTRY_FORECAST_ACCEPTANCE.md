# Opt-in public Entry forecast

This experimental policy has no project-wide defaults. A generated owned
Portfolio can explicitly version and freeze a lookback, minimum observed list
count, contribution weights, and minimum scenario admission rate in its Category
source. Every owned Edition of that Portfolio must agree on the exact policy.
Legacy Portfolios do not serialize the absent field or change their source
fingerprint, command vocabulary or decisions. Forecast Portfolios use
`native_entry_portfolio_slot.v2` for decision slots only; Schedule and Draw
retain their v1 contracts.

At a slot boundary a player compares all then-announced open alternatives. For
each Edition the forecast reuses its recorded prior public application lists;
the current decision batch can never be an observation. Historical submissions
retain their signed window, origin and tie-break evidence. The actual field
resolver tests the player's hypothetical application in each observed list
against Official ranking known at the boundary, or the exact edition-specific
Main-close publication once available. The ratio of Main/Q cases is a scenario
hit rate, not a calibrated probability or guaranteed ticket. Historic lists are
not independent statistical samples. A missing or too-small sample retains the
existing baseline willingness and score; it is not treated as rejection.

The expected sporting signal weights the published lowest points of each
projected entry path by its scenario frequency. It is an expected points
*floor proxy*, not a match-win prediction. An explicitly configured policy may
change a provisional preference or the numeric order of alternatives; it does
not force exclusivity, withdraw a confirmed entry, change an actual field,
or impose penalties. The private hashed evidence records the exact public
ranking, earlier slot positions and snapshots and the full canonical menu.
Admin's ordinary published list does not expose decision scores. No historical
package, existing saved career or default RNG/policy changed.

Focused real local acceptance:

```sh
PYTHONPATH=src:. python -m pytest -q \
  tests/api/test_gen2_public_entry_forecast.py \
  tests/domain/tournaments/test_public_entry_forecast.py
```

The generated 72-player control checks wrong-schema refusal, amending no v1
source, zero observations on the first slot, exact prior saved slot provenance
on a later slot, both simultaneous alternatives, and the difference between
then-current and exact Main-close ranking. It plays both W9 fields (12 actual
matches with rallies), publishes, reopens cold and independently replays from
genesis without an anchor. The pure control covers canonical ordering,
scenario-based preference changes, and preserving willingness when information
is missing. No production calibration or large-population throughput claim.

## Backward compatibility and bounded cut measurement

The default generated v1 Category bytes matched exact Phase 10J
`bb9e9e8616efdab5903cd00ef8cfca2a3a6dd320` (source fingerprint
`a0bb1362c0472724c84168bd3901d55ceb455a2aa889d054090f362be3de9fe6`).
An actual 24-player v1 SQLite career created and signed by that exact old tree
through W4 then replayed independently under both old code and forecast-enabled
`10b9e2d8faa0807712153a5a6a2c4d28cf9f164d`: identical head
`gen2-saved-0fd8b253731142c8a1ae579e35432152`, eight revisions, eight steps,
no anchor. The existing full old-v1 two-Edition local acceptance also passed.

An initial controlled Linux prototype measured the cut only, **not** whole-career
or Admin timing. This prototype is distinguished from the subsequent hardened
implementation below.

| Candidates | Applicants per observed list | Current CPU | Cached-cut prototype CPU |
|---:|---:|---:|---:|
| 256 | 154 | 1.078 s | 0.00544 s |
| 1,000 | 600 | 18.746 s | 0.02554 s |

One synthetic Edition and two observations per arm; the entire process peak
was about 51 MiB. All 256 and 1,000 forecast estimate objects matched exactly
against the live reference model. This particular prototype validates each
observed list once, then looks up incumbents and compares a hypothetical new
applicant with the shared field's last Main or Qualification position; it is
not installed in the runtime. A production version should extract the canonical
priority key, retain strict scope/eligibility/uniqueness validations, verify
mixed capacity and zero-capacity boundaries, and add reference fallback.


## Hardened optional cut optimization

Only the explicit forecast call site batches hypothetical calculations. The
ordinary v1 source, default policy, forecast policy version and exact output
schema do not change. The batched path compiles the reference field for each
observed list once and uses the reference ordering key. It checks applicant
models, Editions and ownership; invalid inputs, competing application identities
or non-ranked tie tokens, and unsupported geometries fall back to the full
reference. Zero vacant seats, a zero Main-direct capacity and zero Qualification
capacity are handled explicitly. There is no shared or cross-slot cache.

```sh
PYTHONPATH=src:. python -m pytest -q \
  tests/domain/tournaments/test_public_entry_cut_parity.py \
  tests/domain/tournaments/test_public_entry_forecast.py \
  tests/domain/test_tournament_entry_field.py
PYTHONPATH=src:. python tools/benchmark_gen2_public_entry_forecast_cut.py --repeat 2 256 1000
```

All 34 focused tests passed on the optimization. Seeded varied cases include
ranked and unranked ties, existing applicants, reserves, ineligible/foreign
rows, empty and under-filled fields, and zero Main/Q capacities. The optimized
path produced byte-identical complete estimates and full preference decisions.
A separate 24-player v2 career was actually signed via local HTTP by
`10b9e2d8faa0807712153a5a6a2c4d28cf9f164d` (unoptimized); the optimized engine
independently replayed the same eight steps and revisions from its parentless
root to `gen2-saved-2854002b222344ef87795d8277e50f2a` with no anchor.

| Candidates (rows per observed list) | Reference CPU, AB / BA | Optimized CPU, AB / BA |
|---:|---:|---:|
| 256 (154 each) | 1.228 s / 1.205 s | 0.00726 s / 0.00591 s |
| 1,000 (600 each) | 21.665 s / 20.402 s | 0.02186 s / 0.02359 s |

Identical estimate JSON in both directions. Each configuration uses one
Edition, two frozen scenarios, a single local Python process, a one-candidate
reference warm-up and the same in-memory objects. CPU is process time;
`perf_counter` also reports each arm's wall time. Linux `ru_maxrss` is the
whole-process peak (54,304 KiB for the run), not an RSS difference per arm.
This does not quantify total Preview, Admin or season speed and is not a FAX
throughput claim.
