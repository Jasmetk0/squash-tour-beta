# Optional local C++17 writer

The default writer is Python. The engine never invokes a compiler at import or startup. The optional writer handles canonical JSON inside an L5 step. Gen I, seeds, raw checkpoint encoding and the SQLite format stay unchanged. Choose the writer separately for each process. Keep a working Python environment even when using the extension.

## Install from this checkout

Use a trusted source tree and toolchain with an editable engine install. The builder uses the standard library and local C++17 tools. Build with the Python executable that will run the engine. A build belongs to one CPython minor version, OS and architecture. The reproducibility check compares two builds on the same runner with identical tools and source. It makes no claim across different compilers.

| Runner under test | Python | C++ compiler | K-24 library |
|---|---|---|---|
| Ubuntu x64 | CPython 3.11 | system `c++` | system OpenSSL libcrypto |
| Ubuntu ARM64 | CPython 3.11 | system `c++` | system OpenSSL libcrypto |
| Windows x64 | CPython 3.12 | Visual Studio C++ x64 developer prompt or installed Build Tools with vswhere | CPython's own `DLLs/libcrypto-3.dll` |

The builder permits 64-bit release CPython 3.11 or 3.12 on those architectures. Only the combinations in the matrix are covered by the platform workflow. The module uses the full CPython API. Rebuild it on interpreter changes. This in-tree developer installation is excluded from Git. Never load a third-party binary or put a DLL from the Run directory on PATH.

~~~sh
python -I tools/build_gen2_canonical.py
python -I tools/build_gen2_canonical.py --check
python -m pytest -q tests/experiment_gen2/test_gen2_native_encoding.py tests/experiment_gen2/test_gen2_hybrid_handoff.py
~~~

Stop active engine processes before updating the extension. Use `--replace` for an existing local build. The builder tests the new module in a separate process before installing it beside the Python code. A failed build leaves an existing installation intact.

## Select the writer

Set `SQUASH_GEN2_CPP_CANONICAL` before using the internal migrate, serve or audit command above. Restart the process to change mode.

| Value | Behavior |
|---|---|
| unset, `off` or unrecognized | Python, with no attempt to load the extension |
| `on` | Use a compatible local module. Import or ABI failure falls back to Python. |
| `verify` | Require the module and compare every native answer against Python before accepting it. Mismatch aborts the operation. |

In all modes unsupported values follow the existing Python serializer and its errors. The context ends on success and on exception. The writer holds no stored history. A new process can recover a Python draft in native mode and save it, or do the reverse. To roll back, stop the process, unset the variable and restart on the same database. No migration is required. `SQUASH_GEN2_SERIAL_RESULT_BYTES=0` independently disables serial result reuse. Low-level benchmark drivers configure `G2_CPP_CANONICAL` directly after setting the runtime profile.

For an explicit verification run in PowerShell, use the following commands in the repository virtual environment.

~~~powershell
$env:SQUASH_GEN2_CPP_CANONICAL = "verify"
python -m beta_engine.experiment_gen2.internal audit run.gen2.sqlite --run RUN_ID --branch BRANCH_ID
Remove-Item Env:SQUASH_GEN2_CPP_CANONICAL
~~~

## Optional MatchEngine segment sampler

This internal candidate is independent of the canonical writer. The Python
sampler remains the default. Build from a trusted checkout on a supported
CPython target using the toolchain above. Use a clean checkout for each build.
The sampler builder validates a staged module before publishing it and refuses
to overwrite an existing binary.

~~~sh
python -I tools/build_gen2_segment.py
python -m pytest -q tests/experiment_gen2/test_gen2_segment_draws.py tests/experiment_gen2/test_gen2_hybrid_handoff.py
~~~

Build both extensions to run the combined process-switch checks. Set
`SQUASH_GEN2_CPP_SEGMENT_DRAWS=verify` before an internal migration, server
or audit. Python derives the seven seeds with the existing RNG. Verification
compares each first value with the ordinary Python branch before use. A missing module or mismatch
fails verification. For a measured run, `on` uses compatible local builds
and falls back on import or ABI failure. Short seeds fall back to the
ordinary RNG. Unsupported RNG types keep their own branch logic. A failed
value check aborts the step. Unset the variable and restart the process to
return to Python on the same Saved database. This changes neither the writer
selection nor the stored format. Unrecognized values leave sampling in Python.
Benchmark drivers use `G2_CPP_SEGMENT_DRAWS` after initializing the profile.

The kernel computes exactly one sample from each of seven independent child
streams. Each child seed comes from the same Python derive method used by branch.
The tests compare its full 128 bits with the reference derivation. The test corpus verifies consumption
through the last closure draw. Runtime guards catch a repeated draw, an
unexpected branch and a skipped draw when the next child is requested.
The specialization must be reviewed again if the last draw changes. Recheck
the MT19937 first output against each target interpreter after upgrades.

### Evidence and limits

[Dense comparison](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49173180122/job/151268513467)
on Linux x64, CPython 3.11.16. Driver `2be5d39e682824e14a43f304174f6880659f87dc`,
schedule `77ea3b7d5ae828e5d92f04505ee96d4d04e3b2db`, 1,040 players,
16 editions, draw size 8, five weeks of a 52-week calendar, block 5, DEFFED.
Each trial used an independent copy of the input with SHA-256
`c93fa53de961d4e036c6abe8027f46917eab18a3f07aa673c3bae89f4b42a524`.
All six verified the same 290 commands, 342 matches, 194 Saved roots,
restart and full replay. Each E and F trial recorded 593,537 native samples
during play and the same number during replay.

| Arm and SHA | Total s | CPU s | Play s | Next slot s | Save s | Reopen s | Replay s | Tree peak MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| D `6c25b8b53279f75753b8b87efe826b9e59451675` | 145.236 | 143.864 | 71.446 | 49.807 | 4.870 | 1.455 | 63.915 | 1098.393 |
| E `352affb74c0e40efb1f5d571436caf1e8f698c5f` | 139.586 | 138.346 | 69.080 | 47.594 | 4.847 | 1.371 | 60.378 | 1097.443 |
| F `9fa869a74aa682ba0c4028554565f24546822c10` | 139.116 | 137.822 | 68.100 | 46.673 | 4.850 | 1.411 | 60.835 | 1096.609 |

Means of two observations. CPU includes parent and children. Durations overlap.
D took 148.730 and 141.742 s, E 141.546 and 137.625 s, F 139.252 and
138.980 s. E reduced total time by 3.89% relative to D. F reduced it by
4.21%. In the first half F finished 2.294 s before E. In the reverse order
it finished 1.355 s after E. The mean advantage of 0.34% over E is within
the observed run variation.

This candidate uses E's kernel and existing Python seed derivation. It omits
F's duplicate seed encoding. It also requires an explicit sampler opt-in,
checks the actual branch outputs in verify mode and tests process handoff
with the writer alone and both extensions. The figures above refer only to
the pinned measurements. The hybrid platform check prints SEGMENT_MATCH_SET
for a within-build off/on/on/off run of 24 fixed matches. These times exclude
Save, restart, replay and HTTP. CI requires matching results and actual native
draws, independent of timing.

## Release gate

[Compliance tracking](PRODUCT_RELEASE_COMPLIANCE_GATE.md) · GEN2-NATIVE-01 · OPEN · 2026-12-13 · Work. Internal source builds only. This change uses the existing CPython and OpenSSL runtimes and already pinned test dependencies. Linux ARM64 wheel hashes use the exact same versions as Fast CI. No wheel, runtime DLL, compiler or compiled writer is shipped. External channels and territories remain excluded until toolchain, ABI, runtime licensing, attribution, packaging, security and source provenance have been reviewed for the intended build and the owner clears release. Retain the Python fallback and verify the external artifact allowlist independently.

GEN2-NATIVE-02 · OPEN · 2026-12-13 · Work. Source-only, internal evaluation
of the optional MT19937 sampler. Check algorithm source provenance, attribution,
CPython ABI, compiler and distribution scope alongside GEN2-NATIVE-01.
No binary or external release is approved.
