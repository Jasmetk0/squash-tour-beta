# ATP Phase VII isolated backend checks · HOLD

**Pending on the updated #2465.** The [latest passing compatibility step](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/52101913371/job/161104633039)
used the probe at 5a9e4f37 and #2465 at 6392255d. The
[portable delta](https://github.com/Jasmetk0/squash-tour-beta/compare/6392255dce98df0253a33aac64770eef6419a1e2...9eafc4db30057f0984fad44b055e84eb2251a76f)
changes archive reads, storage and Viewer support. Recheck with the 33
backend paths at 9eafc4db30057f0984fad44b055e84eb2251a76f, including the
stream verification tests from that exact tree. This Linux probe keeps
the ATP test HTTP harness. The changed Windows venv launcher in #2465
requires separate Windows coverage. The updated recipe has not run.
Use ATP #2474 at 132d7935f6b4ae2b1631c0391ae08b63914d57c3 and
#2472 at 640fc6125fe6e09f2db79ba819ecd2d5e71cbfb0 (51 backend paths).
Keep #2471 separate from #2473. Do not mix the later ATP follow-ups here.

Local Linux diagnostic only. This branch is based solely on #2467. It contains no production patch or Actions workflow. Use Python 3.12 with the project's locked Linux backend dependencies, git, GNU diff3 and sufficient free temporary space for an extra checkout, SQLite and archives. Start in a clean ATP candidate checkout containing both the stream correction and its test from 0af254be0999ef4a8e1a0cfc96a36d7b94978a51. Use the script from a separate checkout. Check CPU, RAM and disk before starting. Never use an existing career.

Under that candidate's .checks/ directory supply separate, clean, detached checkouts at the exact SHAs in run.py. Use sparse non-cone mode with the paths below. The narrow port and wc test selections are important because those checks copy every selected test.

| Path | Ref | Files |
| --- | --- | --- |
| base | buuk at c0adda32 | /src/ |
| rng | #2472 at 640fc612 | /src/, /tests/experiment_gen2/test_gen2_v3_contracts.py, /tests/support/gen2_legacy_rng.py, /tests/fixtures/gen2_legacy_rng/, /tests/experiment_gen2/test_gen2_legacy_saved_rng.py, /tests/experiment_gen2/test_gen2_sport_rng_v3.py |
| port | #2465 at 9eafc4db | /src/, /tests/support/gen2_portable_support.py, /tests/api/test_gen2_managed_portable_9step_e2e_api.py, /tests/experiment_gen2/test_gen2_portable_stream_verification.py |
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

## Paired W9 continuation

From the clean ATP root, first use
`PYTHONPATH=.:src python .checks/diag/tools/atp_compat/check_pair.py`
for equal-count substitutions, reordered events and SQLite sidecars.

Use `--paired --transfers` in place of `--saved --transfers` for one additional
control. First advance a fresh SQLite backup under the ATP checkout alone.
Then transfer the original via Full Archive and advance only the imported copy
on the composed backend. Both must match the initial binding, reach W11 with
58 matches and 3,049 rallies, and pass their own Replay from creation.
The comparison additionally requires identical match IDs and digest of each
complete match result including rally events, the ordered W11 ranking, and
awards sorted by player. Check the original database and any non-empty WAL
or rollback journal before and after each continuation. Ignore the volatile
shared-memory index. Temporary files stay private. This new check is unrun.

The [latest RNG change](https://github.com/Jasmetk0/squash-tour-beta/compare/c84d7bbdb32b3c7f199e4beac3f922ac76e44c33...640fc6125fe6e09f2db79ba819ecd2d5e71cbfb0)
changes five FAX tools and test files outside the selected inputs. Keep its exact
revision in both scripts. The previous Linux run used c84d7bbd and 6392255d,
so it does not demonstrate the new Portable combination or paired continuation.

## Stop before #2473

The only overlapping backend paths between ATP and #2473 at 52dd182f2978ddaee85f3df762fc1624724f474c are domain/tournaments/draw_authority.py and draw_input_authority.py. Both candidates assign tournament_draw_input_authority.v14. ATP binds TEMPLATE_DRAW to qualification_seed_rule and supports an initial short Q. The repair candidate uses v14 for Q-WC post-draw repair lineage. Do not select either complete file, conflate the two contracts, or infer one from missing fields. Coordinate a separate discriminator with the repair owner, preserve existing signed bytes and inventory any existing conflicting Saves before combined testing. The native_entry_portfolio_edition.v14 tag has a different namespace. No copy of #2473's repair implementation is included.
