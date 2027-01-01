# RESUME · U #2495 · LAB DONE / integration HOLD

Owner U. Radim owns product and integration decisions. The live record and
final documentation HEAD/tree are on [#2495](https://github.com/Jasmetk0/squash-tour-beta/issues/2495).
Check [#2476](https://github.com/Jasmetk0/squash-tour-beta/issues/2476)
and ownership again before resuming. No scheduled continuation. The lab
never needs a user career.

* Branch `lab/phase2-U-lossless-footprint`. Base buuk
  `ecdf78ffa25f32352c27218dd91f1fd3f3369db0`, tree
  `2f94ccb81a1fca6d59711bd30b7270bb9db559e8`. Last executable and evidence
  revision `f714631ddf4137dc0b9b22dcfd8a6cc574ec85f3`, tree
  `539185206e6b0a55fcb64a7c367edf283bf49eab`. Only the U directory changed.
* Separate stock checkout I1 `836e2281ea38ac667b2d9be35febacff4c8d0d9d`,
  tree `c59a7ef99aed073cdfe46702d142c142903c6a73`.
  [X](https://github.com/Jasmetk0/squash-tour-beta/blob/5d4b5d905272a063625f0c1383f2cf9d913aaf51/experiments/phase2_x_storage/RESULTS.md)
  supplies only the pinned small scenario generator. Y2 at 43e940ba3
  informs the process isolation and paired designs. No composition. CP-054
  script ee58c9f45 pins its no-option tree to
  `8cb9dee03b6150b294063f563653f24458c8cb99`. C subsequently moved.
  No C build, long Replay repetition or transfer of I's CP-047 results.
* Read-only [archive packets](https://github.com/Jasmetk0/squash-engine-archive/tree/4be8910476d4b53288822c0941dc71ac6960061f/packets)
  five, storage and portable were reviewed against their 30 December
  2026 cut. The five packet had S0 unknown. The retrieved ZIP resolved
  that flag. The secondary archive did not retain the DB. In the main
  repo 46ab41fbedf395949f29bd586821544f36d30eab indexes the earlier
  performance archive from 5dbc357198409900b6b98cbdb3fc3c369fb64018.
  Z #2494, P2 #2483 and C #2480 remain independent.
* The cloud checkout initially pointed at another revision. Its existing
  Python environment was reused with PYTHONPATH pointing at isolated I1.
  A, B and C test worktrees independently supplied the ledger, filters
  and oracle. The U worktree integrated, challenged and reran their outputs.
  No system packages were installed. The eight push triggers on the verified
  base use unrelated branch filters. GitHub returned zero push workflow runs
  on the five lab commits through f714631dd.

## Restart from a cloud clone with I1 dependencies

```sh
git fetch --no-tags origin lab/phase2-U-lossless-footprint
R=$(mktemp -d)
git worktree add --detach "$R/lab" FETCH_HEAD
cd "$R/lab"
U=$PWD/experiments/phase2_u_lossless_footprint
git diff --exit-code f714631ddf4137dc0b9b22dcfd8a6cc574ec85f3 HEAD -- 'experiments/phase2_u_lossless_footprint/*.py' 'experiments/phase2_u_lossless_footprint/*.cpp' experiments/phase2_u_lossless_footprint/evidence
git fetch --no-tags origin coord/phase2-I-integration lab/phase2-X-storage-physical
git worktree add --detach "$R/i1" 836e2281ea38ac667b2d9be35febacff4c8d0d9d
cd "$R/i1"
export PYTHONPATH="$U:$PWD/src:$PWD"
python -m pytest -o addopts= -q "$U"
python "$U/report.py" > "$R/verified.html"
cmp "$R/verified.html" "$U/evidence/report.html"
```

For full small-fixture reproduction, use [README](README.md) from the lab
root in a new shell. On this instance the paths were /workspace/u,
/workspace/i1, /workspace/squash-tour-beta/.venv/bin/python and /tmp/uf.
Local temporaries are disposable. Download [report.html](evidence/report.html)
and retain the aggregate JSON with the source commit. Rebuilding the evidence
does not require GitHub Actions. If the FAX ZIP expires, preserve the
committed verified aggregate and mark a new ZIP verification unavailable.

## Exit ledger

| Work | Status |
| --- | --- |
| Python reference and explicit optimized GCC encoder + decoder suites | 79 passed + 12 subtests in each configuration, no skips, exit 0. pytest 9.1.1. |
| Final UBSan focused encoder/decoder/byte suite | 34 passed, exit 0. |
| X builders, U inventory, sharing, anatomy, probes, scale, capsule proof, UC4 and hybrid continuations, benchmark processes | Exit 0. See [results](RESULTS.md) and JSON under evidence. |
| Three exact stock I1 Portable tests | Initial loopback EPERM, exit 1. Authorized cloud retry 3 passed, 188 warnings, 136.84 s, exit 0. |
| HTML | Chromium 151.0.7922.173, Playwright 1.62.1. Initial socket EPERM, then file navigation blocked. Final in-memory document, 390/1280 px, controls and downloads passed, exit 0. Direct file navigation unverified. |
| FAX5 | Prior workflow FAIL. Artifact verification exit 0. No new season. |
| Full regression, hardware durability, Clang/MSVC, Windows 8 GiB, production or migration | NOT RUN. No PR, merge, CI or gate change. |

## Next decision

Keep stock. [Tradeoffs and rollback](INTEGRATION.md). Further short repetitions
on these same two fixtures cannot establish full-career savings. The largest
remaining uncertainty is the actual distribution of object types and sizes
across seasons on the eventual joint engine. Obtain authorized frozen
generated snapshots or a separately approved run and resource budget first.
Start with the ledger on an isolated copy and compare the proportion of slot
bodies, codec mix and duplicate references by season. Review graph size and
per-object caps before use. The 256 MiB capsule budget explicitly excludes
FAX5. Do not remove limits or assume data outside the graph may be deleted.
No production action follows from this handoff.
