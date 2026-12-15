# Proposed offline storage acceptance

**Dormant, pending owner review.** [This template](gen2-private-storage.yml.template) has no Actions entry point. The eight modules are absent from `buuk` `642e209574408af660c8c44713e6e6133812aad9`. Keep it outside `.github/workflows` until the #2189 → #2194 → #2207 stack and its helpers are available together, ownership is agreed and Radim approves the added cost. The proposed destination is `.github/workflows/gen2-private-storage.yml`. Existing Fast CI, Full Test Suite, release controls and diagnostic history remain unchanged.

## Coverage and execution

The eight modules at `4c2951eb3248352bc934bb88bf9a3ccd2db96825` use `smoke`. Fast CI's default `pr_critical` selection excludes these cases. The existing `gen2-internal.yml` paths miss isolated edits to each of these modules and all 12 Phase 6–8 tool dependencies. The [scope record](scope.json) identifies the imports, dynamic edges, exact stack, file digests and measured job pins.

- Run one complete list on Linux and Windows for a matching non-Draft PR, including Ready, or on manual dispatch regardless of paths and Draft status. Only superseded PR jobs are cancelled. Use the event SHA, read-only checkout without persistent credentials, immutable action pins, the existing platform-specific hashed locks and no data uploads. Both legs must pass.
- Phase 7 reference contributes 10 cases. Phase 8 contributes bench 4, budget 12, catalog 39, Drive 37, inventory 17, payload 5 and reference 2. Three cases use the Phase 6 fixture for real local HTTP, Gen I SQLite, migration to L5, Save, recovery, continued play and restart. Helper imports do not select extra pytest modules. Keep #2207's separate comparison of `scenarios()` with the tracked budget projection.
- The [ordered roster](../roster.json) comes from the selection event on isolated checkout `c9914c06a655da9de94e7d4864e39a0d969a5e93`. All eight module bytes match #2207. The template rejects unexpected modules, a different ordered collection, missing or reordered setup/call/teardown reports, deselection, skips, xfail/XPASS, pytest errors and projection drift. Review every roster change against the affected contracts before refreshing the digest. Identical node IDs alone cannot certify unchanged assertions.

## Selection and cost

The Phase 6 manifest hashes all 695 Python sources, which justifies the package-wide trigger. The eight-player fixture uses `official_fax_world` through `test_calendar_global_slots.ready` and the package adapter. Other positive inputs include API helpers, initialization files, fixtures, configuration, locks and the workflow itself. [Replay](../paths.json) yielded 73 matching file entries in 20 of 23 PR deltas. #2197, #2203 and #2209 touched unrelated desktop, benchmark or report tooling. All 23 were Drafts, so none would have run at that snapshot. A Ready event for each matching delta would request 40 jobs.

| Historical checkout | Platform | Job | Wait s | Job s | Reported pytest s |
| --- | --- | --- | ---: | ---: | ---: |
| #2194 `55cdd2ce` | Linux | [152046334546](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49399841791/job/152046334546) | 1 | 102 | 78.81 |
| #2207 `4c2951eb` | Linux | [152111011766](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49418118077/job/152111011766) | 166 | 279 | 1.60 + 247.96 |
| #2207 `4c2951eb` | Windows | [152111012202](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49418118077/job/152111012202) | 155 | 344 | 9.25 + 279.36 |

#2207's separate driver `9ac62249` split 116 cases into 114 + 2. Its jobs consumed 623 s combined and spanned 499 s from first job creation to last completion including waits. At that historical job cost, 20 events would add **207.67 job minutes** for the 116-case reference alone. The proposed 126-case single invocation, pinned runner images, Phase 7 Windows coverage, actual workflow elapsed time and billing remain unmeasured. No speedup or transferable pass is claimed.

## Checks and remaining risks

Run from this directory with actionlint 1.7.12 and the Fast CI Python environment. The digest uses UTF-8, one node ID per line and a final LF.

```sh
actionlint gen2-private-storage.yml.template
python -B check_proposal.py -v
python - <<'PY'
import hashlib, json
from pathlib import Path
ids = json.loads(Path("../roster.json").read_bytes())
print(hashlib.sha256(("\n".join(ids) + "\n").encode("utf-8")).hexdigest())
PY
```

The four local checks passed. They check 68 path probes, all 53 individual rule removals, the 23 deltas and 18 synthetic rejection cases. An additional run refused Python optimization before collection. Python matching and picomatch 4.0.4 agreed on all 17,128 tracked paths, including 824 matches. Separately, the hook rejected skipped phases, an unexpected pass and a caught external HTTP audit event even when tiny synthetic pytest suites exited zero. No production cases were rerun by this proposal.

- Independent review confirmed the ordinary clean-HEAD checks at both ends. Git status cannot attest ignored files, hidden index flags or transient modifications. Recheck both real OS jobs on the final SHA. Treat missing jobs, uncertain renames, changed bases and GitHub's 300-file path limit as reasons for explicit full manual verification. The snapshot contains additions and edits only. Static paths cannot discover every future dynamic dependency.
- Only synthetic Drive responses and disposable local vaults are intended. Installing the locks needs network access. The HTTP audit covers `http.client.connect` in the pytest process. It cannot enforce network isolation across child processes or the host. No storage credentials, private careers or real cloud access are authorized. Cross-platform restore and release clearance remain separate.
- Test counts do not establish optional codec coverage. At #2207, `test_all_available_codecs_and_measurements` permits `library_unavailable` for 2 LZ4 and 11 Zstandard variants. The loader supports those libraries only on Linux. Windows can complete the same node with the 7 raw/zlib variants. Report codec availability separately before claiming equivalent diagnostic coverage.
- In #2207, `test_phase8_reference._run(fail=True)` accepts any nonzero exit on duplicate initialization or restore. Subsequent checks protect the target digest and initial inventory. Storage Work should additionally verify the exact rejection reason so an unexpected CLI crash cannot satisfy these negative checks.
