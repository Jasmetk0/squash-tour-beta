# Experiment 07 round 18 — H3 measured, rejected for current workload

[Run 47073920168](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47073920168), job 144140082754 SUCCESS. [Artifact 15702873970](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47073920168/artifacts/15702873970), ZIP SHA-256 ec2e0ac43f32085cb5e3994031c68d7f0e659e4d5b9832fb4cb729382920c8c8. Measured commit eeadc55fadfe8304c6d58a9949b888ac0df27bdc; original unchanged source tree 3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989, no H2b patch. Linux Azure x86_64/Python 3.11.18, locked Fast CI dependencies, saved_v2, fixed 32-player fixture, two four-player editions, two native next-slot children, Week Transition to W5, explicit Saves, 18 Saved revisions, 5 worker invocations. Command and immutable input preparation in pinned workflow; python scripts/experiments/engine_speed_07_lifecycle_attribution.py --clock global --input <frozen fixture> --root <fresh output>. Scenario 52.057265317 s, process CPU 49.682688545 s, max RSS 681716 KiB, worker 14.098 s. Timing includes diagnostics; no A/B or speedup claim.

Seven _context_from_saved calls, 31 captured and 31 matched second live-row decodes (4,4,4,4,5,5,5), zero differing observed ORM row payload/fingerprint values. Exact observed scope/week/raw payload/fingerprint comparison within one context, not independent proof of physical DB bytes or permission to skip re-read. Total measured second matching decode wall 0.010945214 s (0.0776366% worker), versus predeclared 5% triage threshold. Even removing all measured second decode time gives a negligible upper bound for this scenario. CPU sum 0.010956929999996534 s. Entire capture lifecycle 24.893 ms/7 calls, live lifecycle 19.722 ms/9 calls, signed lifecycle decode 11.808 ms/7, get_lifecycle 7.912 ms/12, verify lifecycle/Entry 10.816 ms/9. Those are inclusive phase measurements, not independently removable work. Context 5.328 s inclusive; most cost elsewhere. Current H3 rejected on this fixture, no cache prototype or new production patch. Long histories and large population not ruled out; would need actual long-history snapshot and measured material share. H2b handoff remains valid and separate.

Next independent hypothesis H4: inspect recurring within-operation preparation of global slots (8 prepare_global_slot calls across two actual native next-slot children plus other internal calls); distinguish planning, execution and independent verification before considering any reuse. Count exact scope and phase, no skipped replay or postwrite verification. Check previous optimizations and supervisor scope for overlap before running anything. If no material repeat, choose another candidate. No production changes; Draft DO NOT MERGE.

## Raw H3 evidence
```json
{
  "by_label": {
    "capture_lifecycle": {
      "calls": 7,
      "cpu_s": 0.01928499599999911,
      "self_wall_s": 0.024893383000005542,
      "wall_s": 0.024893383000005542
    },
    "context_from_saved": {
      "calls": 7,
      "cpu_s": 5.184427012000002,
      "self_wall_s": 5.269779181999965,
      "wall_s": 5.3283428509999595
    },
    "decode_saved_lifecycle": {
      "calls": 7,
      "cpu_s": 0.011739738999998472,
      "self_wall_s": 0.011807768000011265,
      "wall_s": 0.011807768000011265
    },
    "get_lifecycle": {
      "calls": 12,
      "cpu_s": 0.007911550999996853,
      "self_wall_s": 0.007912275000009572,
      "wall_s": 0.007912275000009572
    },
    "live_lifecycle": {
      "calls": 9,
      "cpu_s": 0.01825332499999799,
      "self_wall_s": 0.019722188000031338,
      "wall_s": 0.019722188000031338
    },
    "native_context": {
      "calls": 6,
      "cpu_s": 5.478954013,
      "self_wall_s": 1.7340327999999374,
      "wall_s": 6.230857484999973
    },
    "tour_context": {
      "calls": 7,
      "cpu_s": 6.2003583780000024,
      "self_wall_s": 1.05621958600004,
      "wall_s": 6.384562437
    },
    "verify_lifecycle_entry": {
      "calls": 9,
      "cpu_s": 0.010816096000000885,
      "self_wall_s": 0.010810078999952566,
      "wall_s": 0.010810078999952566
    }
  },
  "contexts": [
    {
      "capture_rows": 4,
      "different_rows": 0,
      "invocation": 1,
      "live_rows": 4,
      "matched_cpu_s": 0.0013808749999999481,
      "matched_rows": 4,
      "matched_wall_s": 0.00137940700000172
    },
    {
      "capture_rows": 4,
      "different_rows": 0,
      "invocation": 2,
      "live_rows": 4,
      "matched_cpu_s": 0.0013267340000000516,
      "matched_rows": 4,
      "matched_wall_s": 0.0013250849999906222
    },
    {
      "capture_rows": 4,
      "different_rows": 0,
      "invocation": 3,
      "live_rows": 4,
      "matched_cpu_s": 0.0013470630000007588,
      "matched_rows": 4,
      "matched_wall_s": 0.0013453720000313751
    },
    {
      "capture_rows": 4,
      "different_rows": 0,
      "invocation": 4,
      "live_rows": 4,
      "matched_cpu_s": 0.001337131999998853,
      "matched_rows": 4,
      "matched_wall_s": 0.0013356520000229466
    },
    {
      "capture_rows": 5,
      "different_rows": 0,
      "invocation": 4,
      "live_rows": 5,
      "matched_cpu_s": 0.0018450999999988227,
      "matched_rows": 5,
      "matched_wall_s": 0.0018436759999929109
    },
    {
      "capture_rows": 5,
      "different_rows": 0,
      "invocation": 5,
      "live_rows": 5,
      "matched_cpu_s": 0.0018175889999998418,
      "matched_rows": 5,
      "matched_wall_s": 0.0018156140000087362
    },
    {
      "capture_rows": 5,
      "different_rows": 0,
      "invocation": 5,
      "live_rows": 5,
      "matched_cpu_s": 0.0019024369999982582,
      "matched_rows": 5,
      "matched_wall_s": 0.001900407999954723
    }
  ],
  "matched_decode_fraction": 0.000776366434955528,
  "matched_decode_wall_s": 0.010945214000003034,
  "records": [
    {
      "cpu_s": 0.0029334890000000113,
      "detail": null,
      "invocation": 1,
      "label": "capture_lifecycle",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "capture_lifecycle"
      ],
      "self_cpu_s": 0.0029334890000000113,
      "self_wall_s": 0.005390800000000695,
      "wall_s": 0.005390800000000695
    },
    {
      "cpu_s": 0.0015524749999999976,
      "detail": null,
      "invocation": 1,
      "label": "decode_saved_lifecycle",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "decode_saved_lifecycle"
      ],
      "self_cpu_s": 0.0015524749999999976,
      "self_wall_s": 0.0015525089999925967,
      "wall_s": 0.0015525089999925967
    },
    {
      "cpu_s": 0.001801078000000067,
      "detail": null,
      "invocation": 1,
      "label": "live_lifecycle",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "live_lifecycle"
      ],
      "self_cpu_s": 0.001801078000000067,
      "self_wall_s": 0.001800830000007636,
      "wall_s": 0.001800830000007636
    },
    {
      "cpu_s": 0.001098507999999998,
      "detail": null,
      "invocation": 1,
      "label": "verify_lifecycle_entry",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "verify_lifecycle_entry"
      ],
      "self_cpu_s": 0.001098507999999998,
      "self_wall_s": 0.0010976619999922832,
      "wall_s": 0.0010976619999922832
    },
    {
      "cpu_s": 0.47270561999999994,
      "detail": null,
      "invocation": 1,
      "label": "context_from_saved",
      "outcome": "ok",
      "parent": "tour_context",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved"
      ],
      "self_cpu_s": 0.46532006999999986,
      "self_wall_s": 0.5700089949999949,
      "wall_s": 0.5798507959999881
    },
    {
      "cpu_s": 0.521540816,
      "detail": null,
      "invocation": 1,
      "label": "tour_context",
      "outcome": "ok",
      "parent": "native_context",
      "path": [
        "native_context",
        "tour_context"
      ],
      "self_cpu_s": 0.04883519600000008,
      "self_wall_s": 0.058539153000012334,
      "wall_s": 0.6383899490000005
    },
    {
      "cpu_s": 0.000624473999999986,
      "detail": null,
      "invocation": 1,
      "label": "get_lifecycle",
      "outcome": "ok",
      "parent": "native_context",
      "path": [
        "native_context",
        "get_lifecycle"
      ],
      "self_cpu_s": 0.000624473999999986,
      "self_wall_s": 0.0006241509999966866,
      "wall_s": 0.0006241509999966866
    },
    {
      "cpu_s": 0.537024664,
      "detail": null,
      "invocation": 1,
      "label": "native_context",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "native_context"
      ],
      "self_cpu_s": 0.014859374000000036,
      "self_wall_s": 0.014954926000001478,
      "wall_s": 0.6539690259999986
    },
    {
      "cpu_s": 0.0007509110000000208,
      "detail": null,
      "invocation": 1,
      "label": "get_lifecycle",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "get_lifecycle"
      ],
      "self_cpu_s": 0.0007509110000000208,
      "self_wall_s": 0.0007505859999952236,
      "wall_s": 0.0007505859999952236
    },
    {
      "cpu_s": 0.0007555890000000565,
      "detail": null,
      "invocation": 1,
      "label": "get_lifecycle",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "get_lifecycle"
      ],
      "self_cpu_s": 0.0007555890000000565,
      "self_wall_s": 0.0007568580000025804,
      "wall_s": 0.0007568580000025804
    },
    {
      "cpu_s": 0.002124190999999609,
      "detail": null,
      "invocation": 1,
      "label": "live_lifecycle",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "live_lifecycle"
      ],
      "self_cpu_s": 0.002124190999999609,
      "self_wall_s": 0.0021251739999996744,
      "wall_s": 0.0021251739999996744
    },
    {
      "cpu_s": 0.0014835060000000233,
      "detail": null,
      "invocation": 1,
      "label": "verify_lifecycle_entry",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "verify_lifecycle_entry"
      ],
      "self_cpu_s": 0.0014835060000000233,
      "self_wall_s": 0.001482668999997827,
      "wall_s": 0.001482668999997827
    },
    {
      "cpu_s": 0.0023515739999999674,
      "detail": null,
      "invocation": 2,
      "label": "capture_lifecycle",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "capture_lifecycle"
      ],
      "self_cpu_s": 0.0023515739999999674,
      "self_wall_s": 0.002352917999999704,
      "wall_s": 0.002352917999999704
    },
    {
      "cpu_s": 0.0014934239999999654,
      "detail": null,
      "invocation": 2,
      "label": "decode_saved_lifecycle",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "decode_saved_lifecycle"
      ],
      "self_cpu_s": 0.0014934239999999654,
      "self_wall_s": 0.0014936290000093777,
      "wall_s": 0.0014936290000093777
    },
    {
      "cpu_s": 0.0017277509999997775,
      "detail": null,
      "invocation": 2,
      "label": "live_lifecycle",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "live_lifecycle"
      ],
      "self_cpu_s": 0.0017277509999997775,
      "self_wall_s": 0.0017276840000022275,
      "wall_s": 0.0017276840000022275
    },
    {
      "cpu_s": 0.0010523120000001107,
      "detail": null,
      "invocation": 2,
      "label": "verify_lifecycle_entry",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "verify_lifecycle_entry"
      ],
      "self_cpu_s": 0.0010523120000001107,
      "self_wall_s": 0.0010518069999960744,
      "wall_s": 0.0010518069999960744
    },
    {
      "cpu_s": 0.512488238,
      "detail": null,
      "invocation": 2,
      "label": "context_from_saved",
      "outcome": "ok",
      "parent": "tour_context",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved"
      ],
      "self_cpu_s": 0.5058631770000002,
      "self_wall_s": 0.5066644349999905,
      "wall_s": 0.5132904729999979
    },
    {
      "cpu_s": 0.589583282,
      "detail": null,
      "invocation": 2,
      "label": "tour_context",
      "outcome": "ok",
      "parent": "native_context",
      "path": [
        "native_context",
        "tour_context"
      ],
      "self_cpu_s": 0.077095044,
      "self_wall_s": 0.07723851299999751,
      "wall_s": 0.5905289859999954
    },
    {
      "cpu_s": 0.0006404240000001948,
      "detail": null,
      "invocation": 2,
      "label": "get_lifecycle",
      "outcome": "ok",
      "parent": "native_context",
      "path": [
        "native_context",
        "get_lifecycle"
      ],
      "self_cpu_s": 0.0006404240000001948,
      "self_wall_s": 0.0006403210000058834,
      "wall_s": 0.0006403210000058834
    },
    {
      "cpu_s": 0.68483575,
      "detail": null,
      "invocation": 2,
      "label": "native_context",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "native_context"
      ],
      "self_cpu_s": 0.09461204399999978,
      "self_wall_s": 0.11165523200000393,
      "wall_s": 0.7028245390000052
    },
    {
      "cpu_s": 0.0007817779999998997,
      "detail": null,
      "invocation": 2,
      "label": "get_lifecycle",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "get_lifecycle"
      ],
      "self_cpu_s": 0.0007817779999998997,
      "self_wall_s": 0.0007816640000015695,
      "wall_s": 0.0007816640000015695
    },
    {
      "cpu_s": 0.0006176810000000366,
      "detail": null,
      "invocation": 2,
      "label": "get_lifecycle",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "get_lifecycle"
      ],
      "self_cpu_s": 0.0006176810000000366,
      "self_wall_s": 0.0006177690000015446,
      "wall_s": 0.0006177690000015446
    },
    {
      "cpu_s": 0.0021289209999997283,
      "detail": null,
      "invocation": 2,
      "label": "live_lifecycle",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "live_lifecycle"
      ],
      "self_cpu_s": 0.0021289209999997283,
      "self_wall_s": 0.003597462000001883,
      "wall_s": 0.003597462000001883
    },
    {
      "cpu_s": 0.001465241000000006,
      "detail": null,
      "invocation": 2,
      "label": "verify_lifecycle_entry",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "verify_lifecycle_entry"
      ],
      "self_cpu_s": 0.001465241000000006,
      "self_wall_s": 0.0014644440000068926,
      "wall_s": 0.0014644440000068926
    },
    {
      "cpu_s": 0.002311459999999599,
      "detail": null,
      "invocation": 3,
      "label": "capture_lifecycle",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "capture_lifecycle"
      ],
      "self_cpu_s": 0.002311459999999599,
      "self_wall_s": 0.0023129340000025422,
      "wall_s": 0.0023129340000025422
    },
    {
      "cpu_s": 0.0014676570000000666,
      "detail": null,
      "invocation": 3,
      "label": "decode_saved_lifecycle",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "decode_saved_lifecycle"
      ],
      "self_cpu_s": 0.0014676570000000666,
      "self_wall_s": 0.0014677500000175314,
      "wall_s": 0.0014677500000175314
    },
    {
      "cpu_s": 0.001729424999999729,
      "detail": null,
      "invocation": 3,
      "label": "live_lifecycle",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "live_lifecycle"
      ],
      "self_cpu_s": 0.001729424999999729,
      "self_wall_s": 0.0017291350000050443,
      "wall_s": 0.0017291350000050443
    },
    {
      "cpu_s": 0.001027145000000118,
      "detail": null,
      "invocation": 3,
      "label": "verify_lifecycle_entry",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "verify_lifecycle_entry"
      ],
      "self_cpu_s": 0.001027145000000118,
      "self_wall_s": 0.0010265960000026553,
      "wall_s": 0.0010265960000026553
    },
    {
      "cpu_s": 0.6074423600000003,
      "detail": null,
      "invocation": 3,
      "label": "context_from_saved",
      "outcome": "ok",
      "parent": "tour_context",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved"
      ],
      "self_cpu_s": 0.6009066730000008,
      "self_wall_s": 0.6018772809999575,
      "wall_s": 0.6084136959999853
    },
    {
      "cpu_s": 0.6992146689999998,
      "detail": null,
      "invocation": 3,
      "label": "tour_context",
      "outcome": "ok",
      "parent": "native_context",
      "path": [
        "native_context",
        "tour_context"
      ],
      "self_cpu_s": 0.09177230899999955,
      "self_wall_s": 0.09498604400002364,
      "wall_s": 0.7033997400000089
    },
    {
      "cpu_s": 0.0006109590000002996,
      "detail": null,
      "invocation": 3,
      "label": "get_lifecycle",
      "outcome": "ok",
      "parent": "native_context",
      "path": [
        "native_context",
        "get_lifecycle"
      ],
      "self_cpu_s": 0.0006109590000002996,
      "self_wall_s": 0.0006107270000086373,
      "wall_s": 0.0006107270000086373
    },
    {
      "cpu_s": 0.8319737630000006,
      "detail": null,
      "invocation": 3,
      "label": "native_context",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "native_context"
      ],
      "self_cpu_s": 0.13214813500000044,
      "self_wall_s": 0.3174220029999901,
      "wall_s": 1.0214324700000077
    },
    {
      "cpu_s": 0.0023212780000001487,
      "detail": null,
      "invocation": 4,
      "label": "capture_lifecycle",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "capture_lifecycle"
      ],
      "self_cpu_s": 0.0023212780000001487,
      "self_wall_s": 0.00232341400001701,
      "wall_s": 0.00232341400001701
    },
    {
      "cpu_s": 0.001494827000000143,
      "detail": null,
      "invocation": 4,
      "label": "decode_saved_lifecycle",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "decode_saved_lifecycle"
      ],
      "self_cpu_s": 0.001494827000000143,
      "self_wall_s": 0.0014950590000069042,
      "wall_s": 0.0014950590000069042
    },
    {
      "cpu_s": 0.001746876999999536,
      "detail": null,
      "invocation": 4,
      "label": "live_lifecycle",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "live_lifecycle"
      ],
      "self_cpu_s": 0.001746876999999536,
      "self_wall_s": 0.0017467549999992116,
      "wall_s": 0.0017467549999992116
    },
    {
      "cpu_s": 0.0010533129999998891,
      "detail": null,
      "invocation": 4,
      "label": "verify_lifecycle_entry",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "verify_lifecycle_entry"
      ],
      "self_cpu_s": 0.0010533129999998891,
      "self_wall_s": 0.0010527109999998174,
      "wall_s": 0.0010527109999998174
    },
    {
      "cpu_s": 0.610038984,
      "detail": null,
      "invocation": 4,
      "label": "context_from_saved",
      "outcome": "ok",
      "parent": "tour_context",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved"
      ],
      "self_cpu_s": 0.6034226890000003,
      "self_wall_s": 0.6044570679999595,
      "wall_s": 0.6110750069999824
    },
    {
      "cpu_s": 0.7059671629999995,
      "detail": null,
      "invocation": 4,
      "label": "tour_context",
      "outcome": "ok",
      "parent": "native_context",
      "path": [
        "native_context",
        "tour_context"
      ],
      "self_cpu_s": 0.0959281789999995,
      "self_wall_s": 0.10652649600001496,
      "wall_s": 0.7176015029999974
    },
    {
      "cpu_s": 0.0006173199999999213,
      "detail": null,
      "invocation": 4,
      "label": "get_lifecycle",
      "outcome": "ok",
      "parent": "native_context",
      "path": [
        "native_context",
        "get_lifecycle"
      ],
      "self_cpu_s": 0.0006173199999999213,
      "self_wall_s": 0.0006170929999882446,
      "wall_s": 0.0006170929999882446
    },
    {
      "cpu_s": 0.8446469189999997,
      "detail": null,
      "invocation": 4,
      "label": "native_context",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "native_context"
      ],
      "self_cpu_s": 0.13806243600000023,
      "self_wall_s": 0.33151982399999724,
      "wall_s": 1.0497384199999829
    },
    {
      "cpu_s": 0.000249544999999074,
      "detail": null,
      "invocation": 4,
      "label": "get_lifecycle",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "get_lifecycle"
      ],
      "self_cpu_s": 0.000249544999999074,
      "self_wall_s": 0.0002507849999915379,
      "wall_s": 0.0002507849999915379
    },
    {
      "cpu_s": 0.0007934589999987196,
      "detail": null,
      "invocation": 4,
      "label": "get_lifecycle",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "get_lifecycle"
      ],
      "self_cpu_s": 0.0007934589999987196,
      "self_wall_s": 0.0007934799999986808,
      "wall_s": 0.0007934799999986808
    },
    {
      "cpu_s": 0.002997087999998982,
      "detail": null,
      "invocation": 4,
      "label": "capture_lifecycle",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "tour_context",
        "context_from_saved",
        "capture_lifecycle"
      ],
      "self_cpu_s": 0.002997087999998982,
      "self_wall_s": 0.003085725999994793,
      "wall_s": 0.003085725999994793
    },
    {
      "cpu_s": 0.0016917840000001405,
      "detail": null,
      "invocation": 4,
      "label": "decode_saved_lifecycle",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "tour_context",
        "context_from_saved",
        "decode_saved_lifecycle"
      ],
      "self_cpu_s": 0.0016917840000001405,
      "self_wall_s": 0.0017590079999934005,
      "wall_s": 0.0017590079999934005
    },
    {
      "cpu_s": 0.0024204030000003485,
      "detail": null,
      "invocation": 4,
      "label": "live_lifecycle",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "tour_context",
        "context_from_saved",
        "live_lifecycle"
      ],
      "self_cpu_s": 0.0024204030000003485,
      "self_wall_s": 0.002420454000002792,
      "wall_s": 0.002420454000002792
    },
    {
      "cpu_s": 0.0014413080000004186,
      "detail": null,
      "invocation": 4,
      "label": "verify_lifecycle_entry",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "tour_context",
        "context_from_saved",
        "verify_lifecycle_entry"
      ],
      "self_cpu_s": 0.0014413080000004186,
      "self_wall_s": 0.0014405979999878582,
      "wall_s": 0.0014405979999878582
    },
    {
      "cpu_s": 1.7586088220000011,
      "detail": null,
      "invocation": 4,
      "label": "context_from_saved",
      "outcome": "ok",
      "parent": "tour_context",
      "path": [
        "tour_context",
        "context_from_saved"
      ],
      "self_cpu_s": 1.7500582390000012,
      "self_wall_s": 1.7678349340000352,
      "wall_s": 1.776540720000014
    },
    {
      "cpu_s": 1.8659639190000004,
      "detail": null,
      "invocation": 4,
      "label": "tour_context",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "tour_context"
      ],
      "self_cpu_s": 0.10735509699999923,
      "self_wall_s": 0.11515816499996845,
      "wall_s": 1.8916988849999825
    },
    {
      "cpu_s": 0.0029972679999996643,
      "detail": null,
      "invocation": 5,
      "label": "capture_lifecycle",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "capture_lifecycle"
      ],
      "self_cpu_s": 0.0029972679999996643,
      "self_wall_s": 0.002999024999979838,
      "wall_s": 0.002999024999979838
    },
    {
      "cpu_s": 0.0020184439999990644,
      "detail": null,
      "invocation": 5,
      "label": "decode_saved_lifecycle",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "decode_saved_lifecycle"
      ],
      "self_cpu_s": 0.0020184439999990644,
      "self_wall_s": 0.002018488999993906,
      "wall_s": 0.002018488999993906
    },
    {
      "cpu_s": 0.0022446949999999077,
      "detail": null,
      "invocation": 5,
      "label": "live_lifecycle",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "live_lifecycle"
      ],
      "self_cpu_s": 0.0022446949999999077,
      "self_wall_s": 0.00224465799999507,
      "wall_s": 0.00224465799999507
    },
    {
      "cpu_s": 0.001093598999998946,
      "detail": null,
      "invocation": 5,
      "label": "verify_lifecycle_entry",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "verify_lifecycle_entry"
      ],
      "self_cpu_s": 0.001093598999998946,
      "self_wall_s": 0.0010929739999880894,
      "wall_s": 0.0010929739999880894
    },
    {
      "cpu_s": 0.6273654850000003,
      "detail": null,
      "invocation": 5,
      "label": "context_from_saved",
      "outcome": "ok",
      "parent": "tour_context",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved"
      ],
      "self_cpu_s": 0.6190114790000028,
      "self_wall_s": 0.6201393310000469,
      "wall_s": 0.6284944770000038
    },
    {
      "cpu_s": 0.7250733370000013,
      "detail": null,
      "invocation": 5,
      "label": "tour_context",
      "outcome": "ok",
      "parent": "native_context",
      "path": [
        "native_context",
        "tour_context"
      ],
      "self_cpu_s": 0.09770785200000098,
      "self_wall_s": 0.101593041000001,
      "wall_s": 0.7300875180000048
    },
    {
      "cpu_s": 0.0007313039999985449,
      "detail": null,
      "invocation": 5,
      "label": "get_lifecycle",
      "outcome": "ok",
      "parent": "native_context",
      "path": [
        "native_context",
        "get_lifecycle"
      ],
      "self_cpu_s": 0.0007313039999985449,
      "self_wall_s": 0.0007311440000137281,
      "wall_s": 0.0007311440000137281
    },
    {
      "cpu_s": 0.8604639719999998,
      "detail": null,
      "invocation": 5,
      "label": "native_context",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "native_context"
      ],
      "self_cpu_s": 0.13465933099999994,
      "self_wall_s": 0.33161975399997345,
      "wall_s": 1.062438415999992
    },
    {
      "cpu_s": 0.003372839000000738,
      "detail": null,
      "invocation": 5,
      "label": "capture_lifecycle",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "capture_lifecycle"
      ],
      "self_cpu_s": 0.003372839000000738,
      "self_wall_s": 0.00642856600001096,
      "wall_s": 0.00642856600001096
    },
    {
      "cpu_s": 0.002021127999999095,
      "detail": null,
      "invocation": 5,
      "label": "decode_saved_lifecycle",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "decode_saved_lifecycle"
      ],
      "self_cpu_s": 0.002021127999999095,
      "self_wall_s": 0.0020213239999975485,
      "wall_s": 0.0020213239999975485
    },
    {
      "cpu_s": 0.0023299839999992855,
      "detail": null,
      "invocation": 5,
      "label": "live_lifecycle",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "live_lifecycle"
      ],
      "self_cpu_s": 0.0023299839999992855,
      "self_wall_s": 0.002330036000017799,
      "wall_s": 0.002330036000017799
    },
    {
      "cpu_s": 0.0011011640000013756,
      "detail": null,
      "invocation": 5,
      "label": "verify_lifecycle_entry",
      "outcome": "ok",
      "parent": "context_from_saved",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved",
        "verify_lifecycle_entry"
      ],
      "self_cpu_s": 0.0011011640000013756,
      "self_wall_s": 0.0011006179999810684,
      "wall_s": 0.0011006179999810684
    },
    {
      "cpu_s": 0.5957775030000008,
      "detail": null,
      "invocation": 5,
      "label": "context_from_saved",
      "outcome": "ok",
      "parent": "tour_context",
      "path": [
        "native_context",
        "tour_context",
        "context_from_saved"
      ],
      "self_cpu_s": 0.5869523880000003,
      "self_wall_s": 0.5987971379999806,
      "wall_s": 0.610677681999988
    },
    {
      "cpu_s": 1.093015192000001,
      "detail": null,
      "invocation": 5,
      "label": "tour_context",
      "outcome": "ok",
      "parent": "native_context",
      "path": [
        "native_context",
        "tour_context"
      ],
      "self_cpu_s": 0.4972376890000003,
      "self_wall_s": 0.5021781740000222,
      "wall_s": 1.1128558560000101
    },
    {
      "cpu_s": 0.0007381070000000989,
      "detail": null,
      "invocation": 5,
      "label": "get_lifecycle",
      "outcome": "ok",
      "parent": "native_context",
      "path": [
        "native_context",
        "get_lifecycle"
      ],
      "self_cpu_s": 0.0007381070000000989,
      "self_wall_s": 0.0007376970000052552,
      "wall_s": 0.0007376970000052552
    },
    {
      "cpu_s": 1.720008945,
      "detail": null,
      "invocation": 5,
      "label": "native_context",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "native_context"
      ],
      "self_cpu_s": 0.6262556459999988,
      "self_wall_s": 0.6268610609999712,
      "wall_s": 1.7404546139999866
    }
  ],
  "source_tree": "3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989",
  "worker_wall_s": 14.098
}
```
