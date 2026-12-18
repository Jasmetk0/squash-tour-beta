# Phase 11B: Signed player-development RNG and FAX boundaries

## Exact review candidates

1. **RNG** runtime [9c0a0f1d](https://github.com/Jasmetk0/squash-tour-beta/commit/9c0a0f1d1e9888d6d220846c0904f6369f513785)
   ([original evidence](https://github.com/Jasmetk0/squash-tour-beta/commit/a62ed7f6a3e63126337e38fa6420dbbb8443f86e),
   [rollover witness](https://github.com/Jasmetk0/squash-tour-beta/commit/ec67e67278a6736164bc1bf661750e1f1f221ecd)).
   New internal opt-in adds logical-week.v2 to signed setup and World; do not activate by default.
   All eight synthetic players and 57 attributes matched through the three real cup matches,
   W4 publication, Restore and independent Fork. Authentication and revision identity remained
   separate and exact. Independent replay counted 10 / 14 / 10 commands. Cold synthetic
   two-week rollover and old v1 baseline with two exact historic transitions passed.
   Original and candidate v1 genesis matched byte for byte. 42 focused checks, 11 combined
   checks (overlap), and one rollover check passed. The [final API test file](https://github.com/Jasmetk0/squash-tour-beta/commit/9b45f9008b46c816bcf89c38c2bdff35ae7544a0) passed all four cases, including interrupted Save and exact Working Draft recovery. The separate 1,000-player kernel comparison was noisy; no speedup is claimed.
   **Real v1 compatibility:** the new RNG runtime independently replayed the already approved archived 1,000-player FAX v4 W6 copy: 45 commands across 26 successor revisions, same pinned Saved head, no anchor. On Linux CPython 3.11.18, `L5Store.inspection_reader` with `PRAGMA query_only=ON` and `replay_audit(..., from_anchor=False)` took 195.76 s. Both sealed primaries retained their exact bytes. This is a historical read/replay, not activation of the four-Edition FAX in standard Admin.
2. **Gen I dependency removal**, original [28abcce1](https://github.com/Jasmetk0/squash-tour-beta/commit/28abcce18f03001aabc5014801a743eba3ec22a4)
   and separate staged decoder [557fdaa6](https://github.com/Jasmetk0/squash-tour-beta/commit/557fdaa62501a41cc0d63a1bea2afade52a69fd3).
   Exact shared Saved component framing and prepared journal materialization are isolated from the
   ORM module. Three staged-source reads no longer import its old decoder. Physical authentication,
   signed ancestry and stock cache policy are preserved. On exact 28abcce1, 4 passed in 1198.98 s: two boundary checks, real HTTP Save/Restore and the nested staging lifecycle. On exact 557fdaa6, 3 passed in 886.53 s: both boundary checks and the complete nested staging case including Save, cold Restore, continued history and rejected corrupted evidence. To reproduce, run `PYTHONPATH=src:. python -m pytest tests/experiment_gen2/test_native_fork_saved_component_boundary.py tests/api/test_gen2_native_fork_staging.py` from each exact tree (CPython 3.11.18); for the original tree add `tests/api/test_gen2_native_fork_admin.py::test_native_fork_admin_http_execute_save_restore_and_cold_pins`. Existing SQLAlchemy warnings are unchanged. Timings are suite duration, not a paired benchmark.
3. **FAX preflight** [a903f70c](https://github.com/Jasmetk0/squash-tour-beta/commit/a903f70c19788e250a56fb3d773c471f256eee4b)
   after [c0b57944](https://github.com/Jasmetk0/squash-tour-beta/commit/c0b57944d2fb3504d6598fa6d5f8db73079e1f85).
   34 checks passed. The preflight checks explicit document digests, exact Run/Branch/HEAD/root,
   signed setup ancestry and no Draft on a disposable read-only copy. Earlier setup is not W3
   authority and archived or generated data are not interchangeable. The sealed W3 primary was not
   physically present in the resumed environment; no authenticated successor package was available.
   No ordinary Admin play, automatic registration, Restore for this pilot, or W4 is enabled.

## Next review gates

- Pin the coordinator's selected tree, review RNG separately and repeat the small authoritative
  fork/restore witness there before considering a product decision about defaults.
- Review Gen I cuts independently, then prove unchanged stock source and independent replay in the
  selected runtime. Reuse shared sporting reducers; do not estimate completeness from import counts.
- For standard Admin FAX, take an authorized immutable exact source and its matching successor
  package. Bind eligibility and authentic Draw authority before giving the ordinary successor writer
  access. Check one genuine Preview → Execute → Save → cold restart → Restore, proving the old future
  remains unchanged. Do not copy experimental pilot authority directly into the common registry.
- Path-set comparison of the three isolated contributions shows zero direct overlaps; this is not
  execution or compatibility proof on a combined tree. No merge, hosted dispatch, default switch,
  coordinator-owned branch, CI or frontend changes. No private career publication.
