# Gen II Portable Careers v1 · Draft / HOLD · 27 December 2026

The local candidate starts from Draft PR #2465 at `6392255dce98df0253a33aac64770eef6419a1e2` and includes the independently verified writer-limit changes through `18471c510024290c0243a3a0bac660b232460c7b`. GitHub reported `buuk` at `c0adda32e6f395b9d2a374657316fba438ca16db`. Master v90 §24 and §31.41 govern this slice. Scope is Portable v1 and its supported Compact Snapshot profiles.

## Changes and invariants

- Preview and confirmation use matching v1 ZIP limits, including the final JSONL newline and ZIP directory. The reader verifies calendar, package provenance, RNG metadata, branch pointers and counts against verified Saved state. Display name and profile key may be supplied by the exporting installation. Hashes establish content and lineage consistency within an archive. Archive publisher identity requires a separate trust mechanism.
- Import stages verified revision lines directly into disposable SQLite. Packed blob I/O holds one row at a time, and the initial codec check verifies bounded blocks of decoded UTF-8. Shared closed pages and segments are scanned once per archive and their sequence ownership is checked at every reference. Semantic branch opens, checkpoint audits and SQLite integrity checks still run.
- Archive routing reads metadata without hashing the entire uploaded file. New Managed confirmations use one archive digest pass and idempotent retries still verify the supplied bytes. Standalone publication uses an atomic create-only operation. Managed retry reconciles the requested command without sweeping unrelated live uploads. Download leases survive pruning and release on cancellation, including before the first byte.
- Compact imports keep their original sporting owner. The Managed Viewer resolves the selected local opening Branch from its authenticated compact base when the source's Viewer pointer was omitted. The original Saved payload and historical IDs remain authoritative for simulation.

## Nightly lifetime experiment

The real multi-branch roundtrip test reproduced retention on the original code and passed with `e324bd58605298d66ffe85b6c454a6ddf8ca7b99`. The experiment was then measured in fresh interpreters on the same local Windows host in A/B/B/A order, with only the staging lifetime change between A and B. The fixture used 48 players, eight closed short seasons, four branches, 67 stored revisions and seven played matches with full rally logs. Archive size was 5,377,908 bytes and SHA-256 was `ecdf8b10907c4cc463587f2ca29142bd6f7b8e5839147249cc3996cfc7b4971f`.

| Phase | Wall s A → B | CPU s A → B | Peak RSS MiB A → B | Process read/write MiB A and B | Sampled temp disk MiB A and B |
|---|---:|---:|---:|---:|---:|
| Validate | 4.45 → 4.42 | 4.63 → 4.48 | 209.89 → 209.77 | 35.67 / 5.37 | 5.26 |
| Import | 4.44 → 4.27 | 4.60 → 4.43 | 210.39 → 210.38 | 35.67 / 5.37 | 5.26 |
| Cold reopen all branches and audit | 1.58 → 1.47 | 1.66 → 1.61 | 208.41 → 208.94 | 8.69 / 0.01 | 0.00 |

Values average two runs per variant. Windows process I/O includes cached activity. Sampled disk is the logical size of files under each fresh output directory. Validation matched the original preview, imports matched branch HEADs and manifest counts, SQLite integrity passed, and the output database SHA-256 was identical across the four runs. Cold open used the same code in both variants and illustrates host timing variation. The RSS differences did not establish a useful end-to-end benefit. The experiment is excluded from the candidate.

## Candidate performance

The same archive was measured again in A/C/C/A order. A was `18471c510` and C was `b736e0767`. Each operation ran in a fresh process. Peak RSS is the Windows process peak. Numbers are means of two runs.

| Phase | Wall s A → C | CPU s A → C | Peak RSS MiB A → C | Process read MiB A → C | Process write MiB | Sampled disk MiB |
|---|---:|---:|---:|---:|---:|---:|
| Preview | 0.265 → 0.248 | 0.266 → 0.250 | 68.21 → 61.05 | 6.21 → 6.21 | 0.00 | 0.00 |
| Export | 0.282 → 0.270 | 0.266 → 0.258 | 68.35 → 61.33 | 6.21 → 6.21 | 5.13 | 5.13 |
| Validate | 3.815 → 3.791 | 3.906 → 3.938 | 209.92 → 207.54 | 35.67 → 35.69 | 5.37 | 5.26 |
| Import | 3.864 → 3.866 | 4.000 → 3.969 | 209.67 → 207.86 | 35.67 → 35.69 | 5.37 | 5.26 |
| Cold reopen all branches and audit | 1.300 → 1.364 | 1.414 → 1.500 | 209.79 → 208.23 | 8.69 → 8.69 | 0.01 | 0.00 |

Archive bytes, all four branch HEADs, 67 revisions, 969 reachable blobs and imported database SHA-256 matched. The export source SHA-256 also matched before and after each run. Export peak RSS fell by about 7 MiB. The observed import wall time stayed flat and peak RSS fell by about 2 MiB. Disk use stayed within the same staging footprint.

A separate A/C/C/A probe verified a 64 MiB decoded zlib body in memory, using the same packed bytes and UTF-8/digest requirement in every process. Peak RSS was 181.30 → 56.23 MiB, CPU 0.203 → 0.172 s and wall 0.202 → 0.164 s. The measured verification phase performed no file reads or writes. This isolates the initial blob check. Semantic L5 reads later in a career import still materialize the required state.

The second A/C/C/A archive contained eight played ranked Cups across eight closed short seasons, 48 players, four branches, 109 revisions and 56 matches with 2,725 stored rallies on the primary branch. Its size was 9,995,198 bytes and SHA-256 was `11e0f832de539c579570a6652486a46ac77d53d87bdc22f80b5aea9616c78fab`.

| Phase | Wall s A → C | CPU s A → C | Peak RSS MiB A → C | Process read MiB A → C | Process write MiB | Sampled disk MiB |
|---|---:|---:|---:|---:|---:|---:|
| Validate | 4.330 → 4.276 | 4.563 → 4.531 | 212.40 → 210.92 | 54.78 → 54.80 | 9.93 | 9.81 |
| Import | 4.273 → 4.307 | 4.508 → 4.484 | 212.16 → 210.74 | 54.78 → 54.80 | 9.93 | 9.81 |
| Cold reopen all branches and audit | 1.502 → 1.600 | 1.727 → 1.844 | 208.61 → 209.59 | 13.48 → 13.48 | 0.01 | 0.00 |

The four restored databases agreed byte for byte and matched the original branch HEADs and manifest counts. The source and archive SHA-256 remained stable. This denser fixture also showed about 1.4 MiB lower import RSS and similar import wall time. Both fixtures are synthetic and use six-week seasons. The raw local runs are retained in `lifetime-abba-complete.jsonl`, `hardening-acca.jsonl`, `codec-abba.jsonl`, `dense-acca.jsonl`, and the separately counted archive log inventory in `dense-rally-inventory.json`.

## Local verification

Code commit `b736e07678f7f7860cf79f51068de920dd3df120` passed 57 backend cases on Windows with Python 3.12.10. One POSIX-only `RLIMIT_FSIZE` case was skipped. Windows disk headroom and the Admin's upload storage error mapping passed separate checks.

- Full, Custom and supported Compact transfers exercised actual L5 databases and sporting histories. The tests covered shared ancestry, immutable Saved roots, rally logs, Restore, Save, forks, and continued simulation after deleting the source test installation.
- The real Admin HTTP and SQLite suite exercised the nine-step transfer flow, independent copy, replacement with a verified backup, idempotent retry, restart and Viewer reads. A Compact import from a fork stayed visible after a later Save and correctly refused an omitted source revision.
- The fault and concurrency suites exercised real child-process exit, repeated startup recovery, an interrupted transaction with an unrelated upload, cancellation boundaries, an early download disconnect and competing writers.
- The Admin component run passed 46 Vitest cases across three files. The production Vite build, default Ruff checks and `git diff --check` passed. Vite emitted chunking and bundle-size warnings.
- Headless Edge against the built Admin exported a small Manual career using the archive job download, validated the downloaded bytes in a second installation, confirmed the import and opened the career. The browser harness captured the real download Blob to a test file and supplied those same bytes to the file input. The source database SHA-256 and destination SQLite integrity were verified.

## Code health and review

The GitHub check for #2465 reported 28 new files below 10.00. The local work addressed the archive reader/writer split, staging, repeated closed-sequence work, download ownership, and shared upload staging. A local Ruff McCabe diagnostic at 10 reduced the largest function in the portable and archive-route modules from 30 to 13. Four functions in that scope still exceeded 10 in the local diagnostic. CodeScene has its own rules and the GitHub result remains a HOLD gate.

The adversarial review followed the archive bytes from preview to confirmation and checked the point where a file becomes visible, the scope of lazy recovery, independent-copy sporting identity and compact Viewer routing. The initial local Windows pass hit three source-removal failures because the test launcher terminated a virtual-environment redirector while the server could still own SQLite handles. The test server now runs directly under the actual interpreter with its virtual-environment marker. The source-destruction assertions still run.

The dominant unresolved cost is semantic L5 materialization per branch. Resource limits now cover export size, per-member reads, queued uploads and the initial decoded-blob check. The ZIP directory, manifest models, XZ decoder dictionary, and later semantic L5 objects still contribute to aggregate process RSS. On the shared Windows host, the small generated archive and bounded payload probes provide local evidence. Representative long careers with many played editions, native/hybrid Windows acceptance and the combined #2472 candidate still require their own measured gates.

The Admin caps staged uploads at six per service, including uploads waiting on a job. Standalone publication uses Windows create-only rename and same-volume hard links on POSIX. Standalone destinations on POSIX therefore require hard-link support.

GitHub still reported #2465 as Draft at its original head and #2472 as a separate Draft at `a0e3a8deecc2ba62b44f85ac36e0601bc693529b`. Relative to `buuk`, the shared paths were `l5store.py`, `native_creation.py` and `runtime_l5.py`. Use an isolated composition of the final pinned heads for joint testing and keep both provenance validators. Recheck CodeScene on the chosen integration head after Actions approval. Keep the candidate on HOLD until those checks and representative resource measurements are available.
