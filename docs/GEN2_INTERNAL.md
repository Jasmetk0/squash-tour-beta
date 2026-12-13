# Gen II internal Tour runs

Use the Gen II runner for new internal work on supported native Tour commands after preparing the Run in the standard Admin. Save a native shared-slot checkpoint (v13) and Tour authority (v5) on the Branch you want to use. The original Gen I database remains the starting point for migrations and for Gen I operation.

Set the Run, Branch and Saved head from Admin. The commands below use the repository virtual environment and an editable installation.

~~~sh
python -m beta_engine.experiment_gen2.internal migrate run.sqlite run.gen2.sqlite \
  --run RUN_ID --branch BRANCH_ID --saved-head SAVED_REVISION_ID

python -m beta_engine.experiment_gen2.internal serve run.gen2.sqlite \
  --run RUN_ID --branch BRANCH_ID

python -m beta_engine.experiment_gen2.internal audit run.gen2.sqlite \
  --run RUN_ID --branch BRANCH_ID
~~~

`serve` defaults to Gen II and starts a dedicated loopback process. Its API exposes the selected Branch's Calendar Tour inspection, command Preview, Execute and Save. Supported development workflows can target those endpoints. Run creation, package preparation, the complete Admin and Viewer use the standard Gen I process. The initial reference environment is Linux with an available OpenSSL `libcrypto`.

The migration authenticates the selected clean Saved head and materializes a distinct SQLite file. The two stores then have independent histories. To return to Gen I, stop the Gen II process and open the original database. This resumes its own Saved history. Gen II changes stay in their Gen II file.

~~~sh
python -m beta_engine.experiment_gen2.internal serve run.sqlite --engine gen1
~~~

The integration starts with L5/K-27 and an isolated process. The internal check covers a native Run built through the real Admin, exact first-slot comparison, explicit Save, process restart, migration refusal with a dirty draft, and replay from the migration root. Release acceptance for full FAX and ATP seasons is tracked separately.

## Optional local C++17 writer

The default writer is Python. The engine never invokes a compiler at import or startup. The optional writer handles canonical JSON inside an L5 step. Gen I, seeds, raw checkpoint encoding and the SQLite format stay unchanged. Choose the writer separately for each process. Keep a working Python environment even when using the extension.

### Install from this checkout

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

### Select the writer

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

### Release gate

[Compliance tracking](PRODUCT_RELEASE_COMPLIANCE_GATE.md) · GEN2-NATIVE-01 · OPEN · 2026-12-13 · Work. Internal source builds only. This change uses the existing CPython and OpenSSL runtimes and already pinned test dependencies. Linux ARM64 wheel hashes use the exact same versions as Fast CI. No wheel, runtime DLL, compiler or compiled writer is shipped. External channels and territories remain excluded until toolchain, ABI, runtime licensing, attribution, packaging, security and source provenance have been reviewed for the intended build and the owner clears release. Retain the Python fallback and verify the external artifact allowlist independently.
