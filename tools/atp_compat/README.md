# ATP Phase VII isolated backend checks · HOLD

**Unexecuted follow-up.** The [passing diagnostic](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/52092606535/job/161074686510) used b93e56a9 and #2472 a0e3a8de. For this follow-up use ATP #2474 at 132d7935f6b4ae2b1631c0391ae08b63914d57c3 and #2472 at c84d7bbdb32b3c7f199e4beac3f922ac76e44c33. The backend path count is still 51. The new targeted test runs the Python fixture with a used parent. Native extension acceptance remains separate.

Local Linux diagnostic only. This branch is based solely on #2467. It contains no production patch or Actions workflow. Use Python 3.12 with the project's locked Linux backend dependencies, git, GNU diff3 and sufficient free temporary space for an extra checkout, SQLite and archives. Start in a clean ATP candidate checkout containing both the stream correction and its test from 0af254be0999ef4a8e1a0cfc96a36d7b94978a51. Use the script from a separate checkout. Check CPU, RAM and disk before starting. Never use an existing career.

Under that candidate's .checks/ directory supply separate, clean, detached checkouts at the exact SHAs in run.py. Use sparse non-cone mode with the paths below. The narrow port and wc test selections are important because those checks copy every selected test.

| Path | Ref | Files |
| --- | --- | --- |
| base | buuk at c0adda32 | /src/ |
| rng | #2472 at c84d7bbd | /src/, /tests/experiment_gen2/test_gen2_v3_contracts.py, /tests/support/gen2_legacy_rng.py, /tests/fixtures/gen2_legacy_rng/, /tests/experiment_gen2/test_gen2_legacy_saved_rng.py, /tests/experiment_gen2/test_gen2_sport_rng_v3.py |
| port | #2465 at 6392255d | /src/, /tests/support/gen2_portable_support.py, /tests/api/test_gen2_managed_portable_9step_e2e_api.py |
| wc | #2471 at e58230ca | /src/, /tests/api/test_gen2_wc_reserve_authority_v2_e2e.py, /tests/experiment_gen2/test_gen2_wc_reserve_authority_v2_boundaries.py, /tests/experiment_gen2/test_gen2_wc_reserve_authority_v2_lifecycle.py, /tests/support/wc_reserve_authority_support.py |
| night | night at cb57c434 | /tools/rng_v3/accept_transfer.py |
| diag | this branch | /tools/atp_compat/ |

```sh
python .checks/diag/tools/atp_compat/run.py --atp "$(git rev-parse HEAD)" --saved --transfers
```

The runner fetches the exact local ATP commit into a disposable repository. Only the scratch checkout receives backend edits. Four stages are adapted from [the verified Phase VI job](https://github.com/Jasmetk0/squash-tour-beta/blob/ed17376a606b23eba6aef13fe405d1e94dd1309a/.github/workflows/atp-phase4-focused.yml). Keep the measured source digest and each group status with the full ATP SHA. Any failing group fails the diagnostic. No production package, user files, release permission, benchmark, historical ATP data, or default RNG selection are involved.

* Default probes check both origin validators, the WC opt-in boundaries, archived synthetic W52 v3 creation, Full Archive import and root-only Replay. Field annotation checks alone do not prove package acceptance.
* --saved first freezes the legacy synthetic Q31 Draw on ATP alone. After composition, transfer to a fresh SQLite file via Full Archive. Continue only the import through Q, reopen for Main, check the W11 publication and Replay from root. The prior 58 matches and 3,049 rallies are expected values, not results from this script.
* --transfers adds two historical Saved fork fixtures and two v3 cohort fork checks on W52 and W61. These are short prefixes. No full v3 season claim. The independent v1 writer budget patch and the separate RNG fixture experiment are excluded.

## Stop before #2473

The only overlapping backend paths between ATP and #2473 at 8351b18c7af53bc68537a997a6b52379b2032f01 are domain/tournaments/draw_authority.py and draw_input_authority.py. Both candidates assign tournament_draw_input_authority.v14. ATP binds TEMPLATE_DRAW to qualification_seed_rule and supports an initial short Q. The repair candidate uses v14 for Q-WC post-draw repair lineage. Do not select either complete file, conflate the two contracts, or infer one from missing fields. Coordinate a separate discriminator with the repair owner, preserve existing signed bytes and inventory any existing conflicting Saves before combined testing. The native_entry_portfolio_edition.v14 tag has a different namespace. No copy of #2473's repair implementation is included.
