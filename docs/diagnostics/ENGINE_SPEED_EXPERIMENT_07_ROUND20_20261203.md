# Experiment 07 round 20 — H4 rejected for measured short workload

[Run 47075916033](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47075916033), job 144146983681 SUCCESS. [Artifact 15702788557](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/47075916033/artifacts/15702788557), ZIP SHA-256 0a400d3e8c3aba32f9ce8cafd7356eb36987afb62eecb49c2057f1daa38297a9. Measured commit 3dca14fe6a6a00f2b48088155ef915da208d5867; original unchanged source tree 3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989, no H2b patch. Linux Azure x86_64/Python 3.11.18, locked Fast CI dependencies, saved_v2, fixed 32-player fixture, two four-player editions, two native next-slot children, Week Transition to W5, explicit Saves, 18 Saved revisions. Command and frozen input preparation in pinned workflow: python scripts/experiments/engine_speed_07_slot_attribution.py --clock global --input <frozen fixture> --root <fresh output>. Scenario 51.449694541 s, CPU 48.678437326 s, RSS 675852 KiB, worker 13.700 s.

Eight actual prepare_global_slot calls; exactly four per native slot child (slots 4 and 5). Public impact fields match within each child (not proof of identical complete inputs). Two initial prepares 17.039 ms; two install/apply prepares 15.370 ms; two independent verifier direct prepares 14.493 ms; two verifier's replay apply prepares 14.674 ms. All six repeats total 44.537 ms or 0.325084% worker wall, below predeclared 5% threshold even if every repeat could be removed (not safe or proposed). Only the two install/apply prepares are the initial prewrite-vs-write candidate, 15.370 ms or 0.1122% worker wall before any reuse overhead. Do not remove independent postwrite preparation or replay. No A/B or speedup claim. H4 closed for this workload; many editions, long history and larger slot sizes not measured. H2b remains separate.

Other inclusive costs observed: verify_installed 5.211 s over three calls (38.0% worker), with its one full Tour context 1.903 s (Week Transition path, to confirm source before hypothesizing). Original read_prepared/Tour context 3.229 s over five calls; terminal full_path/Tour context 1.138 s. Actual accept_slot 0.733 s over two calls (sporting work, not presumed duplicate). Timers overlap. Next H5 investigate repeated pure preparation inside the Week Transition (particularly context/payload reconstruction) without duplicating #1905's incremental next-slot verification or weakening independently read postwrite proof. First inspect actual transition-specific call sites and any overlapping work in supervisor branches; if no bounded candidate, choose another separate hypothesis. No automatic changes beyond isolated experiment, no production changes; Draft DO NOT MERGE.

## Raw H4 evidence
```json
{
  "by_path": {
    "full_path": {
      "calls": 1,
      "cpu_s": 1.3110097340000006,
      "self_wall_s": 0.1811684879999973,
      "wall_s": 1.319646860000006
    },
    "full_path/tour_context": {
      "calls": 1,
      "cpu_s": 1.1304136109999998,
      "self_wall_s": 1.1384783720000087,
      "wall_s": 1.1384783720000087
    },
    "install_calendar": {
      "calls": 3,
      "cpu_s": 6.65025814,
      "self_wall_s": 0.10575454199999967,
      "wall_s": 6.73348915199999
    },
    "install_calendar/apply_tour": {
      "calls": 3,
      "cpu_s": 1.4040670429999995,
      "self_wall_s": 0.22241093200001671,
      "wall_s": 1.417026588000013
    },
    "install_calendar/apply_tour/apply_global_slot": {
      "calls": 2,
      "cpu_s": 1.1861481370000004,
      "self_wall_s": 0.4464335670000139,
      "wall_s": 1.1946156559999963
    },
    "install_calendar/apply_tour/apply_global_slot/accept_slot": {
      "calls": 2,
      "cpu_s": 0.7316374200000002,
      "self_wall_s": 0.7328125599999851,
      "wall_s": 0.7328125599999851
    },
    "install_calendar/apply_tour/apply_global_slot/prepare_global_slot": {
      "calls": 2,
      "cpu_s": 0.015371153999999998,
      "self_wall_s": 0.0043274619999778,
      "wall_s": 0.015369528999997328
    },
    "install_calendar/apply_tour/apply_global_slot/prepare_global_slot/freeze_slot": {
      "calls": 2,
      "cpu_s": 0.011042629999999831,
      "self_wall_s": 0.011042067000019529,
      "wall_s": 0.011042067000019529
    },
    "install_calendar/verify_installed": {
      "calls": 3,
      "cpu_s": 5.143799851,
      "self_wall_s": 2.9615176659999918,
      "wall_s": 5.210708021999977
    },
    "install_calendar/verify_installed/apply_tour": {
      "calls": 2,
      "cpu_s": 0.32363899100000015,
      "self_wall_s": 0.0000672959999832301,
      "wall_s": 0.3319550779999929
    },
    "install_calendar/verify_installed/apply_tour/apply_global_slot": {
      "calls": 2,
      "cpu_s": 0.3235797700000007,
      "self_wall_s": 0.3172134830000317,
      "wall_s": 0.3318877820000097
    },
    "install_calendar/verify_installed/apply_tour/apply_global_slot/prepare_global_slot": {
      "calls": 2,
      "cpu_s": 0.014675923999999618,
      "self_wall_s": 0.00319016099997782,
      "wall_s": 0.014674298999977964
    },
    "install_calendar/verify_installed/apply_tour/apply_global_slot/prepare_global_slot/freeze_slot": {
      "calls": 2,
      "cpu_s": 0.011486628999999748,
      "self_wall_s": 0.011484138000000144,
      "wall_s": 0.011484138000000144
    },
    "install_calendar/verify_installed/prepare_global_slot": {
      "calls": 2,
      "cpu_s": 0.014430278000000296,
      "self_wall_s": 0.0030649589999995897,
      "wall_s": 0.0144927110000026
    },
    "install_calendar/verify_installed/prepare_global_slot/freeze_slot": {
      "calls": 2,
      "cpu_s": 0.011408643999999857,
      "self_wall_s": 0.01142775200000301,
      "wall_s": 0.01142775200000301
    },
    "install_calendar/verify_installed/tour_context": {
      "calls": 1,
      "cpu_s": 1.8713733790000013,
      "self_wall_s": 1.9018035639999766,
      "wall_s": 1.90274256699999
    },
    "install_calendar/verify_installed/tour_context/apply_tour": {
      "calls": 1,
      "cpu_s": 0.0009382019999986113,
      "self_wall_s": 0.000939003000013372,
      "wall_s": 0.000939003000013372
    },
    "read_prepared": {
      "calls": 5,
      "cpu_s": 3.895619354000001,
      "self_wall_s": 1.3467195969999892,
      "wall_s": 4.750640306999998
    },
    "read_prepared/prepare_tour": {
      "calls": 3,
      "cpu_s": 0.17439737900000007,
      "self_wall_s": 0.15763916199999528,
      "wall_s": 0.1746783910000005
    },
    "read_prepared/prepare_tour/prepare_global_slot": {
      "calls": 2,
      "cpu_s": 0.01704028000000002,
      "self_wall_s": 0.005160840000002054,
      "wall_s": 0.017039229000005207
    },
    "read_prepared/prepare_tour/prepare_global_slot/freeze_slot": {
      "calls": 2,
      "cpu_s": 0.011879042000000006,
      "self_wall_s": 0.011878389000003153,
      "wall_s": 0.011878389000003153
    },
    "read_prepared/tour_context": {
      "calls": 5,
      "cpu_s": 3.0894445610000005,
      "self_wall_s": 3.229242319000008,
      "wall_s": 3.229242319000008
    }
  },
  "matching_impact_groups": [
    [
      {
        "cpu_s": 0.008687082000000013,
        "detail": {
          "action": "next-slot",
          "completed": 0,
          "remaining": 4,
          "selected": [
            "parallel-a:sf1",
            "parallel-a:sf2",
            "parallel-b:sf1",
            "parallel-b:sf2"
          ],
          "slot": 4,
          "snapshot": "bcefaaf786d2db42c218eb812259bf3f531a30ce6bfefbc02a5126e7f81aa968"
        },
        "invocation": 1,
        "label": "prepare_global_slot",
        "outcome": "ok",
        "parent": "prepare_tour",
        "path": [
          "read_prepared",
          "prepare_tour",
          "prepare_global_slot"
        ],
        "self_cpu_s": 0.002501541000000107,
        "self_wall_s": 0.002501401999992936,
        "wall_s": 0.00868651800000464
      },
      {
        "cpu_s": 0.007905662999999952,
        "detail": {
          "action": "next-slot",
          "completed": 0,
          "remaining": 4,
          "selected": [
            "parallel-a:sf1",
            "parallel-a:sf2",
            "parallel-b:sf1",
            "parallel-b:sf2"
          ],
          "slot": 4,
          "snapshot": "bcefaaf786d2db42c218eb812259bf3f531a30ce6bfefbc02a5126e7f81aa968"
        },
        "invocation": 1,
        "label": "prepare_global_slot",
        "outcome": "ok",
        "parent": "apply_global_slot",
        "path": [
          "install_calendar",
          "apply_tour",
          "apply_global_slot",
          "prepare_global_slot"
        ],
        "self_cpu_s": 0.002161446999999983,
        "self_wall_s": 0.002160918999990713,
        "wall_s": 0.007904807000002734
      },
      {
        "cpu_s": 0.007610672999999846,
        "detail": {
          "action": "next-slot",
          "completed": 0,
          "remaining": 4,
          "selected": [
            "parallel-a:sf1",
            "parallel-a:sf2",
            "parallel-b:sf1",
            "parallel-b:sf2"
          ],
          "slot": 4,
          "snapshot": "bcefaaf786d2db42c218eb812259bf3f531a30ce6bfefbc02a5126e7f81aa968"
        },
        "invocation": 1,
        "label": "prepare_global_slot",
        "outcome": "ok",
        "parent": "verify_installed",
        "path": [
          "install_calendar",
          "verify_installed",
          "prepare_global_slot"
        ],
        "self_cpu_s": 0.0015512779999999893,
        "self_wall_s": 0.0015920940000029304,
        "wall_s": 0.007671524000002705
      },
      {
        "cpu_s": 0.007634275000000024,
        "detail": {
          "action": "next-slot",
          "completed": 0,
          "remaining": 4,
          "selected": [
            "parallel-a:sf1",
            "parallel-a:sf2",
            "parallel-b:sf1",
            "parallel-b:sf2"
          ],
          "slot": 4,
          "snapshot": "bcefaaf786d2db42c218eb812259bf3f531a30ce6bfefbc02a5126e7f81aa968"
        },
        "invocation": 1,
        "label": "prepare_global_slot",
        "outcome": "ok",
        "parent": "apply_global_slot",
        "path": [
          "install_calendar",
          "verify_installed",
          "apply_tour",
          "apply_global_slot",
          "prepare_global_slot"
        ],
        "self_cpu_s": 0.001596340000000307,
        "self_wall_s": 0.0015967919999866353,
        "wall_s": 0.007633372999990229
      }
    ],
    [
      {
        "cpu_s": 0.008353198000000006,
        "detail": {
          "action": "next-slot",
          "completed": 0,
          "remaining": 2,
          "selected": [
            "parallel-a:final",
            "parallel-b:final"
          ],
          "slot": 5,
          "snapshot": "054c9bd31d0d95e4dd193bfa96dcd9b8837145639ada8207626c8f0dcb09d968"
        },
        "invocation": 2,
        "label": "prepare_global_slot",
        "outcome": "ok",
        "parent": "prepare_tour",
        "path": [
          "read_prepared",
          "prepare_tour",
          "prepare_global_slot"
        ],
        "self_cpu_s": 0.0026596969999999054,
        "self_wall_s": 0.002659438000009118,
        "wall_s": 0.008352711000000568
      },
      {
        "cpu_s": 0.007465491000000046,
        "detail": {
          "action": "next-slot",
          "completed": 0,
          "remaining": 2,
          "selected": [
            "parallel-a:final",
            "parallel-b:final"
          ],
          "slot": 5,
          "snapshot": "054c9bd31d0d95e4dd193bfa96dcd9b8837145639ada8207626c8f0dcb09d968"
        },
        "invocation": 2,
        "label": "prepare_global_slot",
        "outcome": "ok",
        "parent": "apply_global_slot",
        "path": [
          "install_calendar",
          "apply_tour",
          "apply_global_slot",
          "prepare_global_slot"
        ],
        "self_cpu_s": 0.0021670770000001838,
        "self_wall_s": 0.0021665429999870867,
        "wall_s": 0.007464721999994595
      },
      {
        "cpu_s": 0.0068196050000004504,
        "detail": {
          "action": "next-slot",
          "completed": 0,
          "remaining": 2,
          "selected": [
            "parallel-a:final",
            "parallel-b:final"
          ],
          "slot": 5,
          "snapshot": "054c9bd31d0d95e4dd193bfa96dcd9b8837145639ada8207626c8f0dcb09d968"
        },
        "invocation": 2,
        "label": "prepare_global_slot",
        "outcome": "ok",
        "parent": "verify_installed",
        "path": [
          "install_calendar",
          "verify_installed",
          "prepare_global_slot"
        ],
        "self_cpu_s": 0.00147035600000045,
        "self_wall_s": 0.0014728649999966592,
        "wall_s": 0.006821186999999895
      },
      {
        "cpu_s": 0.007041648999999595,
        "detail": {
          "action": "next-slot",
          "completed": 0,
          "remaining": 2,
          "selected": [
            "parallel-a:final",
            "parallel-b:final"
          ],
          "slot": 5,
          "snapshot": "054c9bd31d0d95e4dd193bfa96dcd9b8837145639ada8207626c8f0dcb09d968"
        },
        "invocation": 2,
        "label": "prepare_global_slot",
        "outcome": "ok",
        "parent": "apply_global_slot",
        "path": [
          "install_calendar",
          "verify_installed",
          "apply_tour",
          "apply_global_slot",
          "prepare_global_slot"
        ],
        "self_cpu_s": 0.001592954999999563,
        "self_wall_s": 0.0015933689999911849,
        "wall_s": 0.007040925999987735
      }
    ]
  ],
  "prepare_calls": 8,
  "records": [
    {
      "cpu_s": 0.5127870959999999,
      "detail": null,
      "invocation": 1,
      "label": "tour_context",
      "outcome": "ok",
      "parent": "read_prepared",
      "path": [
        "read_prepared",
        "tour_context"
      ],
      "self_cpu_s": 0.5127870959999999,
      "self_wall_s": 0.6293957970000008,
      "wall_s": 0.6293957970000008
    },
    {
      "cpu_s": 0.006185540999999906,
      "detail": null,
      "invocation": 1,
      "label": "freeze_slot",
      "outcome": "ok",
      "parent": "prepare_global_slot",
      "path": [
        "read_prepared",
        "prepare_tour",
        "prepare_global_slot",
        "freeze_slot"
      ],
      "self_cpu_s": 0.006185540999999906,
      "self_wall_s": 0.006185116000011703,
      "wall_s": 0.006185116000011703
    },
    {
      "cpu_s": 0.008687082000000013,
      "detail": {
        "action": "next-slot",
        "completed": 0,
        "remaining": 4,
        "selected": [
          "parallel-a:sf1",
          "parallel-a:sf2",
          "parallel-b:sf1",
          "parallel-b:sf2"
        ],
        "slot": 4,
        "snapshot": "bcefaaf786d2db42c218eb812259bf3f531a30ce6bfefbc02a5126e7f81aa968"
      },
      "invocation": 1,
      "label": "prepare_global_slot",
      "outcome": "ok",
      "parent": "prepare_tour",
      "path": [
        "read_prepared",
        "prepare_tour",
        "prepare_global_slot"
      ],
      "self_cpu_s": 0.002501541000000107,
      "self_wall_s": 0.002501401999992936,
      "wall_s": 0.00868651800000464
    },
    {
      "cpu_s": 0.009029861000000028,
      "detail": null,
      "invocation": 1,
      "label": "prepare_tour",
      "outcome": "ok",
      "parent": "read_prepared",
      "path": [
        "read_prepared",
        "prepare_tour"
      ],
      "self_cpu_s": 0.00034277900000001527,
      "self_wall_s": 0.0003435679999910235,
      "wall_s": 0.009030085999995663
    },
    {
      "cpu_s": 0.547753202,
      "detail": null,
      "invocation": 1,
      "label": "read_prepared",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "read_prepared"
      ],
      "self_cpu_s": 0.025936245000000024,
      "self_wall_s": 0.02798790000001361,
      "wall_s": 0.6664137830000101
    },
    {
      "cpu_s": 0.005744215999999969,
      "detail": null,
      "invocation": 1,
      "label": "freeze_slot",
      "outcome": "ok",
      "parent": "prepare_global_slot",
      "path": [
        "install_calendar",
        "apply_tour",
        "apply_global_slot",
        "prepare_global_slot",
        "freeze_slot"
      ],
      "self_cpu_s": 0.005744215999999969,
      "self_wall_s": 0.005743888000012021,
      "wall_s": 0.005743888000012021
    },
    {
      "cpu_s": 0.007905662999999952,
      "detail": {
        "action": "next-slot",
        "completed": 0,
        "remaining": 4,
        "selected": [
          "parallel-a:sf1",
          "parallel-a:sf2",
          "parallel-b:sf1",
          "parallel-b:sf2"
        ],
        "slot": 4,
        "snapshot": "bcefaaf786d2db42c218eb812259bf3f531a30ce6bfefbc02a5126e7f81aa968"
      },
      "invocation": 1,
      "label": "prepare_global_slot",
      "outcome": "ok",
      "parent": "apply_global_slot",
      "path": [
        "install_calendar",
        "apply_tour",
        "apply_global_slot",
        "prepare_global_slot"
      ],
      "self_cpu_s": 0.002161446999999983,
      "self_wall_s": 0.002160918999990713,
      "wall_s": 0.007904807000002734
    },
    {
      "cpu_s": 0.5104097940000001,
      "detail": null,
      "invocation": 1,
      "label": "accept_slot",
      "outcome": "ok",
      "parent": "apply_global_slot",
      "path": [
        "install_calendar",
        "apply_tour",
        "apply_global_slot",
        "accept_slot"
      ],
      "self_cpu_s": 0.5104097940000001,
      "self_wall_s": 0.5112389929999921,
      "wall_s": 0.5112389929999921
    },
    {
      "cpu_s": 0.6553168749999999,
      "detail": null,
      "invocation": 1,
      "label": "apply_global_slot",
      "outcome": "ok",
      "parent": "apply_tour",
      "path": [
        "install_calendar",
        "apply_tour",
        "apply_global_slot"
      ],
      "self_cpu_s": 0.13700141799999987,
      "self_wall_s": 0.13710171600000365,
      "wall_s": 0.6562455159999985
    },
    {
      "cpu_s": 0.655338576,
      "detail": null,
      "invocation": 1,
      "label": "apply_tour",
      "outcome": "ok",
      "parent": "install_calendar",
      "path": [
        "install_calendar",
        "apply_tour"
      ],
      "self_cpu_s": 0.000021701000000096116,
      "self_wall_s": 0.000024386000006870745,
      "wall_s": 0.6562699020000053
    },
    {
      "cpu_s": 0.006059394999999856,
      "detail": null,
      "invocation": 1,
      "label": "freeze_slot",
      "outcome": "ok",
      "parent": "prepare_global_slot",
      "path": [
        "install_calendar",
        "verify_installed",
        "prepare_global_slot",
        "freeze_slot"
      ],
      "self_cpu_s": 0.006059394999999856,
      "self_wall_s": 0.006079429999999775,
      "wall_s": 0.006079429999999775
    },
    {
      "cpu_s": 0.007610672999999846,
      "detail": {
        "action": "next-slot",
        "completed": 0,
        "remaining": 4,
        "selected": [
          "parallel-a:sf1",
          "parallel-a:sf2",
          "parallel-b:sf1",
          "parallel-b:sf2"
        ],
        "slot": 4,
        "snapshot": "bcefaaf786d2db42c218eb812259bf3f531a30ce6bfefbc02a5126e7f81aa968"
      },
      "invocation": 1,
      "label": "prepare_global_slot",
      "outcome": "ok",
      "parent": "verify_installed",
      "path": [
        "install_calendar",
        "verify_installed",
        "prepare_global_slot"
      ],
      "self_cpu_s": 0.0015512779999999893,
      "self_wall_s": 0.0015920940000029304,
      "wall_s": 0.007671524000002705
    },
    {
      "cpu_s": 0.006037934999999717,
      "detail": null,
      "invocation": 1,
      "label": "freeze_slot",
      "outcome": "ok",
      "parent": "prepare_global_slot",
      "path": [
        "install_calendar",
        "verify_installed",
        "apply_tour",
        "apply_global_slot",
        "prepare_global_slot",
        "freeze_slot"
      ],
      "self_cpu_s": 0.006037934999999717,
      "self_wall_s": 0.0060365810000035935,
      "wall_s": 0.0060365810000035935
    },
    {
      "cpu_s": 0.007634275000000024,
      "detail": {
        "action": "next-slot",
        "completed": 0,
        "remaining": 4,
        "selected": [
          "parallel-a:sf1",
          "parallel-a:sf2",
          "parallel-b:sf1",
          "parallel-b:sf2"
        ],
        "slot": 4,
        "snapshot": "bcefaaf786d2db42c218eb812259bf3f531a30ce6bfefbc02a5126e7f81aa968"
      },
      "invocation": 1,
      "label": "prepare_global_slot",
      "outcome": "ok",
      "parent": "apply_global_slot",
      "path": [
        "install_calendar",
        "verify_installed",
        "apply_tour",
        "apply_global_slot",
        "prepare_global_slot"
      ],
      "self_cpu_s": 0.001596340000000307,
      "self_wall_s": 0.0015967919999866353,
      "wall_s": 0.007633372999990229
    },
    {
      "cpu_s": 0.09063813300000012,
      "detail": null,
      "invocation": 1,
      "label": "apply_global_slot",
      "outcome": "ok",
      "parent": "apply_tour",
      "path": [
        "install_calendar",
        "verify_installed",
        "apply_tour",
        "apply_global_slot"
      ],
      "self_cpu_s": 0.0830038580000001,
      "self_wall_s": 0.08309495000001732,
      "wall_s": 0.09072832300000755
    },
    {
      "cpu_s": 0.09066720700000008,
      "detail": null,
      "invocation": 1,
      "label": "apply_tour",
      "outcome": "ok",
      "parent": "verify_installed",
      "path": [
        "install_calendar",
        "verify_installed",
        "apply_tour"
      ],
      "self_cpu_s": 0.000029073999999962297,
      "self_wall_s": 0.000033201999983134556,
      "wall_s": 0.09076152499999068
    },
    {
      "cpu_s": 1.695873532,
      "detail": null,
      "invocation": 1,
      "label": "verify_installed",
      "outcome": "ok",
      "parent": "install_calendar",
      "path": [
        "install_calendar",
        "verify_installed"
      ],
      "self_cpu_s": 1.597595652,
      "self_wall_s": 1.6155527780000085,
      "wall_s": 1.713985827000002
    },
    {
      "cpu_s": 2.3836338909999997,
      "detail": null,
      "invocation": 1,
      "label": "install_calendar",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "install_calendar"
      ],
      "self_cpu_s": 0.03242178299999976,
      "self_wall_s": 0.03242081499998051,
      "wall_s": 2.4026765439999878
    },
    {
      "cpu_s": 0.5573139939999998,
      "detail": null,
      "invocation": 2,
      "label": "tour_context",
      "outcome": "ok",
      "parent": "read_prepared",
      "path": [
        "read_prepared",
        "tour_context"
      ],
      "self_cpu_s": 0.5573139939999998,
      "self_wall_s": 0.5611765050000059,
      "wall_s": 0.5611765050000059
    },
    {
      "cpu_s": 0.005693501000000101,
      "detail": null,
      "invocation": 2,
      "label": "freeze_slot",
      "outcome": "ok",
      "parent": "prepare_global_slot",
      "path": [
        "read_prepared",
        "prepare_tour",
        "prepare_global_slot",
        "freeze_slot"
      ],
      "self_cpu_s": 0.005693501000000101,
      "self_wall_s": 0.00569327299999145,
      "wall_s": 0.00569327299999145
    },
    {
      "cpu_s": 0.008353198000000006,
      "detail": {
        "action": "next-slot",
        "completed": 0,
        "remaining": 2,
        "selected": [
          "parallel-a:final",
          "parallel-b:final"
        ],
        "slot": 5,
        "snapshot": "054c9bd31d0d95e4dd193bfa96dcd9b8837145639ada8207626c8f0dcb09d968"
      },
      "invocation": 2,
      "label": "prepare_global_slot",
      "outcome": "ok",
      "parent": "prepare_tour",
      "path": [
        "read_prepared",
        "prepare_tour",
        "prepare_global_slot"
      ],
      "self_cpu_s": 0.0026596969999999054,
      "self_wall_s": 0.002659438000009118,
      "wall_s": 0.008352711000000568
    },
    {
      "cpu_s": 0.008794452000000064,
      "detail": null,
      "invocation": 2,
      "label": "prepare_tour",
      "outcome": "ok",
      "parent": "read_prepared",
      "path": [
        "read_prepared",
        "prepare_tour"
      ],
      "self_cpu_s": 0.00044125400000005754,
      "self_wall_s": 0.0004416710000043622,
      "wall_s": 0.00879438200000493
    },
    {
      "cpu_s": 0.6744156080000003,
      "detail": null,
      "invocation": 2,
      "label": "read_prepared",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "read_prepared"
      ],
      "self_cpu_s": 0.10830716200000046,
      "self_wall_s": 0.25372553499998673,
      "wall_s": 0.8236964219999976
    },
    {
      "cpu_s": 0.0052984139999998625,
      "detail": null,
      "invocation": 2,
      "label": "freeze_slot",
      "outcome": "ok",
      "parent": "prepare_global_slot",
      "path": [
        "install_calendar",
        "apply_tour",
        "apply_global_slot",
        "prepare_global_slot",
        "freeze_slot"
      ],
      "self_cpu_s": 0.0052984139999998625,
      "self_wall_s": 0.005298179000007508,
      "wall_s": 0.005298179000007508
    },
    {
      "cpu_s": 0.007465491000000046,
      "detail": {
        "action": "next-slot",
        "completed": 0,
        "remaining": 2,
        "selected": [
          "parallel-a:final",
          "parallel-b:final"
        ],
        "slot": 5,
        "snapshot": "054c9bd31d0d95e4dd193bfa96dcd9b8837145639ada8207626c8f0dcb09d968"
      },
      "invocation": 2,
      "label": "prepare_global_slot",
      "outcome": "ok",
      "parent": "apply_global_slot",
      "path": [
        "install_calendar",
        "apply_tour",
        "apply_global_slot",
        "prepare_global_slot"
      ],
      "self_cpu_s": 0.0021670770000001838,
      "self_wall_s": 0.0021665429999870867,
      "wall_s": 0.007464721999994595
    },
    {
      "cpu_s": 0.22122762600000012,
      "detail": null,
      "invocation": 2,
      "label": "accept_slot",
      "outcome": "ok",
      "parent": "apply_global_slot",
      "path": [
        "install_calendar",
        "apply_tour",
        "apply_global_slot",
        "accept_slot"
      ],
      "self_cpu_s": 0.22122762600000012,
      "self_wall_s": 0.22157356699999298,
      "wall_s": 0.22157356699999298
    },
    {
      "cpu_s": 0.5308312620000004,
      "detail": null,
      "invocation": 2,
      "label": "apply_global_slot",
      "outcome": "ok",
      "parent": "apply_tour",
      "path": [
        "install_calendar",
        "apply_tour",
        "apply_global_slot"
      ],
      "self_cpu_s": 0.30213814500000025,
      "self_wall_s": 0.30933185100001026,
      "wall_s": 0.5383701399999978
    },
    {
      "cpu_s": 0.530852372,
      "detail": null,
      "invocation": 2,
      "label": "apply_tour",
      "outcome": "ok",
      "parent": "install_calendar",
      "path": [
        "install_calendar",
        "apply_tour"
      ],
      "self_cpu_s": 0.00002110999999960228,
      "self_wall_s": 0.00002338299999848914,
      "wall_s": 0.5383935229999963
    },
    {
      "cpu_s": 0.005349249,
      "detail": null,
      "invocation": 2,
      "label": "freeze_slot",
      "outcome": "ok",
      "parent": "prepare_global_slot",
      "path": [
        "install_calendar",
        "verify_installed",
        "prepare_global_slot",
        "freeze_slot"
      ],
      "self_cpu_s": 0.005349249,
      "self_wall_s": 0.005348322000003236,
      "wall_s": 0.005348322000003236
    },
    {
      "cpu_s": 0.0068196050000004504,
      "detail": {
        "action": "next-slot",
        "completed": 0,
        "remaining": 2,
        "selected": [
          "parallel-a:final",
          "parallel-b:final"
        ],
        "slot": 5,
        "snapshot": "054c9bd31d0d95e4dd193bfa96dcd9b8837145639ada8207626c8f0dcb09d968"
      },
      "invocation": 2,
      "label": "prepare_global_slot",
      "outcome": "ok",
      "parent": "verify_installed",
      "path": [
        "install_calendar",
        "verify_installed",
        "prepare_global_slot"
      ],
      "self_cpu_s": 0.00147035600000045,
      "self_wall_s": 0.0014728649999966592,
      "wall_s": 0.006821186999999895
    },
    {
      "cpu_s": 0.005448694000000032,
      "detail": null,
      "invocation": 2,
      "label": "freeze_slot",
      "outcome": "ok",
      "parent": "prepare_global_slot",
      "path": [
        "install_calendar",
        "verify_installed",
        "apply_tour",
        "apply_global_slot",
        "prepare_global_slot",
        "freeze_slot"
      ],
      "self_cpu_s": 0.005448694000000032,
      "self_wall_s": 0.00544755699999655,
      "wall_s": 0.00544755699999655
    },
    {
      "cpu_s": 0.007041648999999595,
      "detail": {
        "action": "next-slot",
        "completed": 0,
        "remaining": 2,
        "selected": [
          "parallel-a:final",
          "parallel-b:final"
        ],
        "slot": 5,
        "snapshot": "054c9bd31d0d95e4dd193bfa96dcd9b8837145639ada8207626c8f0dcb09d968"
      },
      "invocation": 2,
      "label": "prepare_global_slot",
      "outcome": "ok",
      "parent": "apply_global_slot",
      "path": [
        "install_calendar",
        "verify_installed",
        "apply_tour",
        "apply_global_slot",
        "prepare_global_slot"
      ],
      "self_cpu_s": 0.001592954999999563,
      "self_wall_s": 0.0015933689999911849,
      "wall_s": 0.007040925999987735
    },
    {
      "cpu_s": 0.2329416370000006,
      "detail": null,
      "invocation": 2,
      "label": "apply_global_slot",
      "outcome": "ok",
      "parent": "apply_tour",
      "path": [
        "install_calendar",
        "verify_installed",
        "apply_tour",
        "apply_global_slot"
      ],
      "self_cpu_s": 0.225899988000001,
      "self_wall_s": 0.2341185330000144,
      "wall_s": 0.24115945900000213
    },
    {
      "cpu_s": 0.23297178400000007,
      "detail": null,
      "invocation": 2,
      "label": "apply_tour",
      "outcome": "ok",
      "parent": "verify_installed",
      "path": [
        "install_calendar",
        "verify_installed",
        "apply_tour"
      ],
      "self_cpu_s": 0.000030146999999480784,
      "self_wall_s": 0.00003409400000009555,
      "wall_s": 0.24119355300000223
    },
    {
      "cpu_s": 1.5765301870000004,
      "detail": null,
      "invocation": 2,
      "label": "verify_installed",
      "outcome": "ok",
      "parent": "install_calendar",
      "path": [
        "install_calendar",
        "verify_installed"
      ],
      "self_cpu_s": 1.3367387979999998,
      "self_wall_s": 1.3459385899999887,
      "wall_s": 1.5939533299999908
    },
    {
      "cpu_s": 2.1350388520000005,
      "detail": null,
      "invocation": 2,
      "label": "install_calendar",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "install_calendar"
      ],
      "self_cpu_s": 0.027656293000000165,
      "self_wall_s": 0.030683251000013456,
      "wall_s": 2.1630301040000006
    },
    {
      "cpu_s": 0.6716768969999993,
      "detail": null,
      "invocation": 3,
      "label": "tour_context",
      "outcome": "ok",
      "parent": "read_prepared",
      "path": [
        "read_prepared",
        "tour_context"
      ],
      "self_cpu_s": 0.6716768969999993,
      "self_wall_s": 0.6763762940000078,
      "wall_s": 0.6763762940000078
    },
    {
      "cpu_s": 0.8490801540000001,
      "detail": null,
      "invocation": 3,
      "label": "read_prepared",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "read_prepared"
      ],
      "self_cpu_s": 0.1774032570000008,
      "self_wall_s": 0.36297807699999396,
      "wall_s": 1.0393543710000017
    },
    {
      "cpu_s": 0.6622862240000007,
      "detail": null,
      "invocation": 4,
      "label": "tour_context",
      "outcome": "ok",
      "parent": "read_prepared",
      "path": [
        "read_prepared",
        "tour_context"
      ],
      "self_cpu_s": 0.6622862240000007,
      "self_wall_s": 0.6737170950000007,
      "wall_s": 0.6737170950000007
    },
    {
      "cpu_s": 0.15657306599999998,
      "detail": null,
      "invocation": 4,
      "label": "prepare_tour",
      "outcome": "ok",
      "parent": "read_prepared",
      "path": [
        "read_prepared",
        "prepare_tour"
      ],
      "self_cpu_s": 0.15657306599999998,
      "self_wall_s": 0.1568539229999999,
      "wall_s": 0.1568539229999999
    },
    {
      "cpu_s": 0.9582088130000006,
      "detail": null,
      "invocation": 4,
      "label": "read_prepared",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "read_prepared"
      ],
      "self_cpu_s": 0.13934952299999992,
      "self_wall_s": 0.3258210129999952,
      "wall_s": 1.1563920309999958
    },
    {
      "cpu_s": 0.21787609499999938,
      "detail": null,
      "invocation": 4,
      "label": "apply_tour",
      "outcome": "ok",
      "parent": "install_calendar",
      "path": [
        "install_calendar",
        "apply_tour"
      ],
      "self_cpu_s": 0.21787609499999938,
      "self_wall_s": 0.22236316300001135,
      "wall_s": 0.22236316300001135
    },
    {
      "cpu_s": 0.0009382019999986113,
      "detail": null,
      "invocation": 4,
      "label": "apply_tour",
      "outcome": "ok",
      "parent": "tour_context",
      "path": [
        "install_calendar",
        "verify_installed",
        "tour_context",
        "apply_tour"
      ],
      "self_cpu_s": 0.0009382019999986113,
      "self_wall_s": 0.000939003000013372,
      "wall_s": 0.000939003000013372
    },
    {
      "cpu_s": 1.8713733790000013,
      "detail": null,
      "invocation": 4,
      "label": "tour_context",
      "outcome": "ok",
      "parent": "verify_installed",
      "path": [
        "install_calendar",
        "verify_installed",
        "tour_context"
      ],
      "self_cpu_s": 1.8704351770000027,
      "self_wall_s": 1.9018035639999766,
      "wall_s": 1.90274256699999
    },
    {
      "cpu_s": 1.8713961319999992,
      "detail": null,
      "invocation": 4,
      "label": "verify_installed",
      "outcome": "ok",
      "parent": "install_calendar",
      "path": [
        "install_calendar",
        "verify_installed"
      ],
      "self_cpu_s": 0.000022752999997877055,
      "self_wall_s": 0.000026297999994540078,
      "wall_s": 1.9027688649999845
    },
    {
      "cpu_s": 2.1315853970000003,
      "detail": null,
      "invocation": 4,
      "label": "install_calendar",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "install_calendar"
      ],
      "self_cpu_s": 0.042313170000001676,
      "self_wall_s": 0.04265047600000571,
      "wall_s": 2.1677825040000016
    },
    {
      "cpu_s": 0.6853803500000009,
      "detail": null,
      "invocation": 5,
      "label": "tour_context",
      "outcome": "ok",
      "parent": "read_prepared",
      "path": [
        "read_prepared",
        "tour_context"
      ],
      "self_cpu_s": 0.6853803500000009,
      "self_wall_s": 0.6885766279999928,
      "wall_s": 0.6885766279999928
    },
    {
      "cpu_s": 0.8661615769999997,
      "detail": null,
      "invocation": 5,
      "label": "read_prepared",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "read_prepared"
      ],
      "self_cpu_s": 0.18078122699999888,
      "self_wall_s": 0.3762070719999997,
      "wall_s": 1.0647836999999925
    },
    {
      "cpu_s": 1.1304136109999998,
      "detail": null,
      "invocation": 5,
      "label": "tour_context",
      "outcome": "ok",
      "parent": "full_path",
      "path": [
        "full_path",
        "tour_context"
      ],
      "self_cpu_s": 1.1304136109999998,
      "self_wall_s": 1.1384783720000087,
      "wall_s": 1.1384783720000087
    },
    {
      "cpu_s": 1.3110097340000006,
      "detail": null,
      "invocation": 5,
      "label": "full_path",
      "outcome": "ok",
      "parent": "worker",
      "path": [
        "full_path"
      ],
      "self_cpu_s": 0.18059612300000083,
      "self_wall_s": 0.1811684879999973,
      "wall_s": 1.319646860000006
    }
  ],
  "repeated_impact_fraction": 0.003250842262772109,
  "repeated_impact_wall_s": 0.04453653899997789,
  "source_tree": "3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989",
  "worker_wall_s": 13.7
}
```
