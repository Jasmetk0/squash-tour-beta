# Experiment 07 round 7 — H2 context attribution accepted

Run [47059326873](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47059326873), job 144090542980 SUCCESS, [artifact 15697310944](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47059326873/artifacts/15697310944). Measured commit 48c2824cf7f6a285d744444e68bddacc32f1f470, production source tree 3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989. Same 8-player fixture generator (two parallel editions, fixed edition seed 891), Saved v2, locked dependencies, Linux Azure x86_64/Python 3.11.18, frozen original input SHA 485b3eac1ce9814821415b40e39ead4e9b337d784913cf17758fa614cbe0b8e0, manifest c66a08e0a52aa3f586e182346d457cee2159af8734686d4902af2a9efa52f017. Invocation and function counts reconciled, source and fixture guards passed. One diagnostic run, not A/B, not restart.

Scenario wall 45.378449 s, process CPU 42.063995 s, worker wall 12.604 s, worker thread CPU 11.565 s, writer lock 8.116 s, peak process maxrss 685180 KiB; 18 Saved revisions. Reproduce with branch-only workflow at measured commit or frozen input and python scripts/experiments/engine_speed_07_context_attribution.py --clock global --input <fixture> --root <fresh output>.

## H2a: terminal fallback confirmed, defer optimization

Invocation 5: read_prepared fallback 0.944726 s, full_path target_reached 1.929716 s; both plans terminal. Their sum 2.874442 s. Initial read cost is 7.495% of worker wall or 2.082% of measured sequence, at best, before new proof overhead. This is once per successful task terminal boundary; cannot extrapolate to each simulated week. Defer H2a: no trust-boundary change justified for current season-throughput goal. Not rejected as a latency optimization for terminal completion in other workloads. Full writer reauthentication remains required. Do not remove or cache it.

## H2b: recurring avoidable fingerprint work, next isolated hypothesis

Source native_full_simulation.py lines 179–193: in non-fork context, known_fingerprint(checkpoint) returns the exact model's already-computed canonical fingerprint from private _context fingerprints when identity matches; otherwise computes actual value. Immediately afterward service._transition_blockers(state, ctx, session, season=...) is called without _checkpoint_fingerprint. CalendarTourService._transition_blockers (lines 1256 onwards) explicitly supports _checkpoint_fingerprint and otherwise calls cp.fingerprint again. _context has already returned from its global_replay_projection_scope; do not assume that its private fingerprint memo is still active. The existing Admin inspection at 773/778 already passes known checkpoint_fingerprint to the blocker helper. Candidate to test: supply cp_fingerprint only at this exact native_context call site, after the existing exact-identity validation, leaving all other conditions, health, pending edition, prospect-source, ranking, lifecycle and query checks unchanged. No persisted cache or cross-transaction reuse. On the prepared path this can occur on every non-fork invocation, unlike terminal fallback. Check whether checkpoint or nested objects can mutate between known_fingerprint and helper, including get_lifecycle; if not proven safe, reject. Also note _prepare_from_context repeats _transition_blockers on transition; do not bypass these independent checks. 8 worker blocker calls total 1.095 s inclusive; not a measurement of the hash cost alone. First measure exact call-site hash cost and/or narrowly paired candidate, count actual calls, compare unchanged history and cold reopen, run negative tampering/concurrency controls. No candidate or performance claim yet.

## Raw H2 attribution from successful log
```json
{
  "records": [
    {
      "cpu_s": 1.570428963,
      "detail": "native_manual_save_required",
      "invocation": 1,
      "label": "install_prepared",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "install_prepared"
      ],
      "self_cpu_s": 0.01008434799999991,
      "self_wall_s": 0.02300050500001305,
      "wall_s": 1.6517748670000003
    },
    {
      "cpu_s": 1.560344615,
      "detail": null,
      "invocation": 1,
      "label": "install_calendar",
      "outcome": "ok",
      "parent": "install_prepared",
      "path": [
        "install_prepared",
        "install_calendar"
      ],
      "self_cpu_s": 0.44417306999999995,
      "self_wall_s": 0.49861016599999175,
      "wall_s": 1.6287743619999873
    },
    {
      "cpu_s": 1.116171545,
      "detail": null,
      "invocation": 1,
      "label": "verify_installed",
      "outcome": "ok",
      "parent": "install_calendar",
      "path": [
        "install_prepared",
        "install_calendar",
        "verify_installed"
      ],
      "self_cpu_s": 1.116171545,
      "self_wall_s": 1.1301641959999955,
      "wall_s": 1.1301641959999955
    },
    {
      "cpu_s": 0.415911968,
      "detail": "child",
      "invocation": 1,
      "label": "read_prepared",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "read_prepared"
      ],
      "self_cpu_s": 0.014389367000000042,
      "self_wall_s": 0.014389507999993612,
      "wall_s": 0.426954061999993
    },
    {
      "cpu_s": 0.40135455,
      "detail": null,
      "invocation": 1,
      "label": "native_context",
      "outcome": "ok",
      "parent": "read_prepared",
      "path": [
        "read_prepared",
        "native_context"
      ],
      "self_cpu_s": 0.005229083999999995,
      "self_wall_s": 0.005468045999990068,
      "wall_s": 0.4123966159999952
    },
    {
      "cpu_s": 0.396125466,
      "detail": null,
      "invocation": 1,
      "label": "tour_context",
      "outcome": "ok",
      "parent": "native_context",
      "path": [
        "read_prepared",
        "native_context",
        "tour_context"
      ],
      "self_cpu_s": 0.03211976799999994,
      "self_wall_s": 0.03313742800000341,
      "wall_s": 0.40692857000000515
    },
    {
      "cpu_s": 0.36400569800000004,
      "detail": null,
      "invocation": 1,
      "label": "context_from_saved",
      "outcome": "ok",
      "parent": "tour_context",
      "path": [
        "read_prepared",
        "native_context",
        "tour_context",
        "context_from_saved"
      ],
      "self_cpu_s": 0.36400569800000004,
      "self_wall_s": 0.37379114200000174,
      "wall_s": 0.37379114200000174
    },
    {
      "cpu_s": 0.0001680510000000024,
      "detail": "child",
      "invocation": 1,
      "label": "plan",
      "outcome": "ok",
      "parent": "read_prepared",
      "path": [
        "read_prepared",
        "plan"
      ],
      "self_cpu_s": 0.0001680510000000024,
      "self_wall_s": 0.00016793800000414194,
      "wall_s": 0.00016793800000414194
    },
    {
      "cpu_s": 2.2077724240000003,
      "detail": "native_manual_save_required",
      "invocation": 2,
      "label": "install_prepared",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "install_prepared"
      ],
      "self_cpu_s": 0.018937187000000577,
      "self_wall_s": 0.08246959000000231,
      "wall_s": 2.3027269399999994
    },
    {
      "cpu_s": 2.1888352369999997,
      "detail": null,
      "invocation": 2,
      "label": "install_calendar",
      "outcome": "ok",
      "parent": "install_prepared",
      "path": [
        "install_prepared",
        "install_calendar"
      ],
      "self_cpu_s": 0.6414671059999999,
      "self_wall_s": 0.6480441780000064,
      "wall_s": 2.220257349999997
    },
    {
      "cpu_s": 1.5473681309999998,
      "detail": null,
      "invocation": 2,
      "label": "verify_installed",
      "outcome": "ok",
      "parent": "install_calendar",
      "path": [
        "install_prepared",
        "install_calendar",
        "verify_installed"
      ],
      "self_cpu_s": 1.5473681309999998,
      "self_wall_s": 1.5722131719999908,
      "wall_s": 1.5722131719999908
    },
    {
      "cpu_s": 0.49509637500000014,
      "detail": "child",
      "invocation": 2,
      "label": "read_prepared",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "read_prepared"
      ],
      "self_cpu_s": 0.016624026000000125,
      "self_wall_s": 0.11153760199999851,
      "wall_s": 0.6052268199999986
    },
    {
      "cpu_s": 0.47823803100000006,
      "detail": null,
      "invocation": 2,
      "label": "native_context",
      "outcome": "ok",
      "parent": "read_prepared",
      "path": [
        "read_prepared",
        "native_context"
      ],
      "self_cpu_s": 0.06161194400000003,
      "self_wall_s": 0.07586128700000927,
      "wall_s": 0.49345501300000194
    },
    {
      "cpu_s": 0.41662608700000003,
      "detail": null,
      "invocation": 2,
      "label": "tour_context",
      "outcome": "ok",
      "parent": "native_context",
      "path": [
        "read_prepared",
        "native_context",
        "tour_context"
      ],
      "self_cpu_s": 0.05134357300000003,
      "self_wall_s": 0.05145261899998843,
      "wall_s": 0.41759372599999267
    },
    {
      "cpu_s": 0.365282514,
      "detail": null,
      "invocation": 2,
      "label": "context_from_saved",
      "outcome": "ok",
      "parent": "tour_context",
      "path": [
        "read_prepared",
        "native_context",
        "tour_context",
        "context_from_saved"
      ],
      "self_cpu_s": 0.365282514,
      "self_wall_s": 0.36614110700000424,
      "wall_s": 0.36614110700000424
    },
    {
      "cpu_s": 0.00023431799999995562,
      "detail": "child",
      "invocation": 2,
      "label": "plan",
      "outcome": "ok",
      "parent": "read_prepared",
      "path": [
        "read_prepared",
        "plan"
      ],
      "self_cpu_s": 0.00023431799999995562,
      "self_wall_s": 0.00023420499999815547,
      "wall_s": 0.00023420499999815547
    },
    {
      "cpu_s": 0.7436665830000004,
      "detail": "progress",
      "invocation": 3,
      "label": "read_prepared",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "read_prepared"
      ],
      "self_cpu_s": 0.0402989120000008,
      "self_wall_s": 0.040925091999994834,
      "wall_s": 0.9166985429999954
    },
    {
      "cpu_s": 0.7031693859999999,
      "detail": null,
      "invocation": 3,
      "label": "native_context",
      "outcome": "ok",
      "parent": "read_prepared",
      "path": [
        "read_prepared",
        "native_context"
      ],
      "self_cpu_s": 0.1145032239999999,
      "self_wall_s": 0.27360532800000215,
      "wall_s": 0.8755751890000028
    },
    {
      "cpu_s": 0.588666162,
      "detail": null,
      "invocation": 3,
      "label": "tour_context",
      "outcome": "ok",
      "parent": "native_context",
      "path": [
        "read_prepared",
        "native_context",
        "tour_context"
      ],
      "self_cpu_s": 0.07145323499999989,
      "self_wall_s": 0.07467029199999331,
      "wall_s": 0.6019698610000006
    },
    {
      "cpu_s": 0.5172129270000001,
      "detail": null,
      "invocation": 3,
      "label": "context_from_saved",
      "outcome": "ok",
      "parent": "tour_context",
      "path": [
        "read_prepared",
        "native_context",
        "tour_context",
        "context_from_saved"
      ],
      "self_cpu_s": 0.5172129270000001,
      "self_wall_s": 0.5272995690000073,
      "wall_s": 0.5272995690000073
    },
    {
      "cpu_s": 0.0001982849999997427,
      "detail": "progress",
      "invocation": 3,
      "label": "plan",
      "outcome": "ok",
      "parent": "read_prepared",
      "path": [
        "read_prepared",
        "plan"
      ],
      "self_cpu_s": 0.0001982849999997427,
      "self_wall_s": 0.00019826199999783967,
      "wall_s": 0.00019826199999783967
    },
    {
      "cpu_s": 1.853978314,
      "detail": "native_manual_save_required",
      "invocation": 4,
      "label": "install_prepared",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "install_prepared"
      ],
      "self_cpu_s": 0.024561608000000845,
      "self_wall_s": 0.1215289439999907,
      "wall_s": 1.9800085029999934
    },
    {
      "cpu_s": 1.829416705999999,
      "detail": null,
      "invocation": 4,
      "label": "install_calendar",
      "outcome": "ok",
      "parent": "install_prepared",
      "path": [
        "install_prepared",
        "install_calendar"
      ],
      "self_cpu_s": 0.2419556509999996,
      "self_wall_s": 0.2441438379999994,
      "wall_s": 1.8584795590000027
    },
    {
      "cpu_s": 1.5874610549999995,
      "detail": null,
      "invocation": 4,
      "label": "verify_installed",
      "outcome": "ok",
      "parent": "install_calendar",
      "path": [
        "install_prepared",
        "install_calendar",
        "verify_installed"
      ],
      "self_cpu_s": 0.00001955000000020135,
      "self_wall_s": 0.000022192000002974055,
      "wall_s": 1.6143357210000033
    },
    {
      "cpu_s": 1.5874415049999993,
      "detail": null,
      "invocation": 4,
      "label": "tour_context",
      "outcome": "ok",
      "parent": "verify_installed",
      "path": [
        "install_prepared",
        "install_calendar",
        "verify_installed",
        "tour_context"
      ],
      "self_cpu_s": 0.09600105599999864,
      "self_wall_s": 0.1042794610000044,
      "wall_s": 1.6143135290000004
    },
    {
      "cpu_s": 1.4914404490000006,
      "detail": null,
      "invocation": 4,
      "label": "context_from_saved",
      "outcome": "ok",
      "parent": "tour_context",
      "path": [
        "install_prepared",
        "install_calendar",
        "verify_installed",
        "tour_context",
        "context_from_saved"
      ],
      "self_cpu_s": 1.4914404490000006,
      "self_wall_s": 1.510034067999996,
      "wall_s": 1.510034067999996
    },
    {
      "cpu_s": 0.8607717500000005,
      "detail": "child",
      "invocation": 4,
      "label": "read_prepared",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "read_prepared"
      ],
      "self_cpu_s": 0.13426576899999976,
      "self_wall_s": 0.13517328000000361,
      "wall_s": 1.0383170489999998
    },
    {
      "cpu_s": 0.7262363790000004,
      "detail": null,
      "invocation": 4,
      "label": "native_context",
      "outcome": "ok",
      "parent": "read_prepared",
      "path": [
        "read_prepared",
        "native_context"
      ],
      "self_cpu_s": 0.12318290100000073,
      "self_wall_s": 0.29075963100000024,
      "wall_s": 0.9028742619999974
    },
    {
      "cpu_s": 0.6030534779999996,
      "detail": null,
      "invocation": 4,
      "label": "tour_context",
      "outcome": "ok",
      "parent": "native_context",
      "path": [
        "read_prepared",
        "native_context",
        "tour_context"
      ],
      "self_cpu_s": 0.07182738300000047,
      "self_wall_s": 0.08006950099999699,
      "wall_s": 0.6121146309999972
    },
    {
      "cpu_s": 0.5312260949999992,
      "detail": null,
      "invocation": 4,
      "label": "context_from_saved",
      "outcome": "ok",
      "parent": "tour_context",
      "path": [
        "read_prepared",
        "native_context",
        "tour_context",
        "context_from_saved"
      ],
      "self_cpu_s": 0.5312260949999992,
      "self_wall_s": 0.5320451300000002,
      "wall_s": 0.5320451300000002
    },
    {
      "cpu_s": 0.0002696020000003685,
      "detail": "child",
      "invocation": 4,
      "label": "plan",
      "outcome": "ok",
      "parent": "read_prepared",
      "path": [
        "read_prepared",
        "plan"
      ],
      "self_cpu_s": 0.0002696020000003685,
      "self_wall_s": 0.0002695069999987254,
      "wall_s": 0.0002695069999987254
    },
    {
      "cpu_s": 1.911792278,
      "detail": "target_reached",
      "invocation": 5,
      "label": "full_path",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "full_path"
      ],
      "self_cpu_s": 0.03843381700000137,
      "self_wall_s": 0.03863441200002171,
      "wall_s": 1.929716421000009
    },
    {
      "cpu_s": 1.872995801,
      "detail": null,
      "invocation": 5,
      "label": "native_context",
      "outcome": "ok",
      "parent": "full_path",
      "path": [
        "full_path",
        "native_context"
      ],
      "self_cpu_s": 0.7516558280000005,
      "self_wall_s": 0.7548178629999995,
      "wall_s": 1.8907194239999967
    },
    {
      "cpu_s": 1.1213399729999995,
      "detail": null,
      "invocation": 5,
      "label": "tour_context",
      "outcome": "ok",
      "parent": "native_context",
      "path": [
        "full_path",
        "native_context",
        "tour_context"
      ],
      "self_cpu_s": 0.6035198429999991,
      "self_wall_s": 0.6078740689999904,
      "wall_s": 1.1359015609999972
    },
    {
      "cpu_s": 0.5178201300000005,
      "detail": null,
      "invocation": 5,
      "label": "context_from_saved",
      "outcome": "ok",
      "parent": "tour_context",
      "path": [
        "full_path",
        "native_context",
        "tour_context",
        "context_from_saved"
      ],
      "self_cpu_s": 0.5178201300000005,
      "self_wall_s": 0.5280274920000068,
      "wall_s": 0.5280274920000068
    },
    {
      "cpu_s": 0.00036265999999862686,
      "detail": "terminal",
      "invocation": 5,
      "label": "plan",
      "outcome": "ok",
      "parent": "full_path",
      "path": [
        "full_path",
        "plan"
      ],
      "self_cpu_s": 0.00036265999999862686,
      "self_wall_s": 0.000362584999990645,
      "wall_s": 0.000362584999990645
    },
    {
      "cpu_s": 0.7693701599999994,
      "detail": "fallback",
      "invocation": 5,
      "label": "read_prepared",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "read_prepared"
      ],
      "self_cpu_s": 0.04234260299999981,
      "self_wall_s": 0.04330646500001478,
      "wall_s": 0.9447256770000081
    },
    {
      "cpu_s": 0.7266883019999995,
      "detail": null,
      "invocation": 5,
      "label": "native_context",
      "outcome": "ok",
      "parent": "read_prepared",
      "path": [
        "read_prepared",
        "native_context"
      ],
      "self_cpu_s": 0.12025071399999909,
      "self_wall_s": 0.29082310399999756,
      "wall_s": 0.9010799819999988
    },
    {
      "cpu_s": 0.6064375880000004,
      "detail": null,
      "invocation": 5,
      "label": "tour_context",
      "outcome": "ok",
      "parent": "native_context",
      "path": [
        "read_prepared",
        "native_context",
        "tour_context"
      ],
      "self_cpu_s": 0.07228278100000018,
      "self_wall_s": 0.07521750799999438,
      "wall_s": 0.6102568780000013
    },
    {
      "cpu_s": 0.5341548070000002,
      "detail": null,
      "invocation": 5,
      "label": "context_from_saved",
      "outcome": "ok",
      "parent": "tour_context",
      "path": [
        "read_prepared",
        "native_context",
        "tour_context",
        "context_from_saved"
      ],
      "self_cpu_s": 0.5341548070000002,
      "self_wall_s": 0.5350393700000069,
      "wall_s": 0.5350393700000069
    },
    {
      "cpu_s": 0.0003392550000000938,
      "detail": "terminal",
      "invocation": 5,
      "label": "plan",
      "outcome": "ok",
      "parent": "read_prepared",
      "path": [
        "read_prepared",
        "plan"
      ],
      "self_cpu_s": 0.0003392550000000938,
      "self_wall_s": 0.00033922999999447256,
      "wall_s": 0.00033922999999447256
    }
  ],
  "source_tree": "3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989",
  "worker_invocations": 5,
  "worker_wall_s": 12.604
}
```

## Existing profiler summary (without redundant table hashes)
```json
{
  "label": "exp07-attribution",
  "clock": "global",
  "passed": true,
  "production_source_tree": "3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989",
  "uncommitted_source_changes": false,
  "python": "3.11.18",
  "platform": "Linux-7.0.0-1020-azure-x86_64-with-glibc2.43",
  "scenario_wall_seconds": 45.378449192999994,
  "scenario_process_cpu_seconds": 42.063994727,
  "process_rss_peak_kib_sampled": 676548,
  "process_maxrss_kib": 685180,
  "worker_invocations": 5,
  "worker_wall_seconds": 12.604,
  "worker_thread_cpu_seconds": 11.565,
  "worker_writer_lock_seconds": 8.116,
  "worker_writer_lock_transactions": 19,
  "worker_writer_lock_max_seconds": 2.224,
  "worker_calls": {
    "_apply": 6,
    "_context": 7,
    "_prepare_from_context": 3,
    "_transition_blockers": 8,
    "_transition_candidate": 1,
    "_validated_branch_revision_lineage_in_session": 9,
    "_validated_saved_revision_in_session": 139,
    "authenticate_children": 10,
    "driver._install_calendar_step": 3,
    "driver._install_prepared_step": 3,
    "driver._read_prepared_step": 5,
    "driver._simulate_full_path": 1,
    "native_context": 6,
    "prepare_global_slot": 8,
    "task._finish": 5,
    "validate_native_parent": 16
  },
  "worker_seconds": {
    "_apply": 1.52,
    "_context": 5.399,
    "_prepare_from_context": 0.134,
    "_transition_blockers": 1.095,
    "_transition_candidate": 0.123,
    "_validated_branch_revision_lineage_in_session": 1.089,
    "_validated_saved_revision_in_session": 0.947,
    "authenticate_children": 0.002,
    "driver._install_calendar_step": 5.708,
    "driver._install_prepared_step": 5.935,
    "driver._read_prepared_step": 3.932,
    "driver._simulate_full_path": 1.93,
    "native_context": 5.476,
    "prepare_global_slot": 0.034,
    "task._finish": 0.051,
    "validate_native_parent": 0.612
  },
  "history": {
    "revision_count": 18
  }
}
```
