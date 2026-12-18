# Squash Engine Phase 11C: candidates and integration handoff

The last owner direction (17:41 Prague) limited work to completing existing
checks and handoff. No merge, no coordinator/CI/frontend edits, and no
default RNG or historical data changes. The candidates remain isolated.

| Lane | Immutable evidence and witness |
|---|---|
| FAX W3, single-career common Admin API | [331726e1](https://github.com/Jasmetk0/squash-tour-beta/commit/331726e1c4ae0b269030b9c38f43833181045b98). Generated 1,000 players. Real Preview/Execute/Save, separate process restarts and Restore, 8 exact rematches (IDs, winners, full set scores, rally counts), old future retained, 8 distinct new matches. Separate process replayed 9 setup + 27 sporting commands + 1 Restore, no anchor. 65 focused checks. |
| FAX W3, ordinary Managed catalogue/backend | [098e6a84](https://github.com/Jasmetk0/squash-tour-beta/commit/098e6a84ba842872a3d7cdb53400b759a9077ea3). Operator-pinned W3 registration only. Normal Snapshot/Preview/Execute/Save/Restore, stale/exact retries, unsafe switch refusal, two cold resumes and distinct next slot. Default launcher hides the FAX Run. Warm Preview .853–.905 s, Execute 2.785–3.410 s, Save .229–.462 s, Restore 2.826 s; subsequent full cold boots 251.046 / 242.719 s, initial registration+boot 441.456 s. 1,039,660 KiB peak child RSS; 26,218,496 B catalogue. One run, not A/B improvement. |
| FAX continuous warm lane and Stage 9 launches | [8b4f327d](https://github.com/Jasmetk0/squash-tour-beta/commit/8b4f327dd70d5bf987fc6c46e621a31b8d665708), [ce2bdaa8](https://github.com/Jasmetk0/squash-tour-beta/commit/ce2bdaa8817795465f2c8cf09ddac3bc9597f70b). 172 actual matches, 9,221 rallies and four confirmed generated Editions. First 24 exact Saved heads/roots matched the independent cold-milestone run. 9 setup + 33 replayed commands on a new query-only runtime/connection within the same process, no anchor. Separate W1 ordinary API proof adopted three due owned Draws and Saved 16 first-slot matchups before a cold restart. No W4 claim. |
| FAX, Stage 9 build/replay without stock ORM | [9b2e5595](https://github.com/Jasmetk0/squash-tour-beta/commit/9b2e5595f5fcf13e59fc3e3864a65042ae254515). Independently rebuilt 1,000 generated players through exact nine revisions and byte-identical 5,361,664 B SQLite. Guard refuses import of SQLAlchemy and the stock DB package. 345.497 s build; separate guarded anchorless setup replay 41.673 s. Actual sport retains existing adapters. |
| Backend presentation contract for existing FAX | [069a407d](https://github.com/Jasmetk0/squash-tour-beta/commit/069a407db3d52d5a9488ca6c95a281464fd13fbf). Read-only shape for exact approved Run, never advertised as a Create option. Five loopback scope tests, with registry double for the positive projection; the previous real Managed run proves the shared backend. No browser change or acceptance. |
| Recovery of one pending W3 slot | [a4a1280c](https://github.com/Jasmetk0/squash-tour-beta/commit/a4a1280cbbc1a26001b00167d7590cce696f7bc9). One exact approved pending W3 slot recovered with an explicit operator pin, no auto-Save. Same checkpoint/Tour, eight actual matches, then explicit Save and another normal cold reopen. Wrong/missing pins refused; input unchanged. 18 focused, live flow 905.761 s. No power-loss simulation or implicit recovery. |
| Gen I: verified infrastructure cuts | [8af9af42](https://github.com/Jasmetk0/squash-tour-beta/commit/8af9af42a79c62e57573619ebcc521f33697e0e6). Staged Fork reads: exact tested 09446d9, four end-to-end checks. Native Create Preview cold import boundary: 227d218, 3.744 → 1.628 s (−56.5%), identical scope fingerprint; not whole-runtime speed. L2 strict read alias split b51a459: five tests plus a competing-Draft witness. Existing Mirror and actual sporting execution retained. |
| Gen I: pure confirmed native creation | [5ebdf960](https://github.com/Jasmetk0/squash-tour-beta/commit/5ebdf9606cb2d038deb2462fc74f279f075577f2). Actual native confirmation and unchanged exact staged root without stock ORM, 7 final focused checks including ordinary Save/Restore/replay and Q/Main. Generated 256-player ABBA/BAAB: wall 3.7376 → 2.1815 s, CPU 3.7127 → 2.1683 s, peak RSS 161,036 → 118,588 KiB; all eight bodies and 208,896 B SQLite files byte-identical. Not a live-simulation speed claim. |
| logical-week.v2, Restore, W52 | [f589d985](https://github.com/Jasmetk0/squash-tour-beta/commit/f589d985105f6210f0395ae9a6a8ccaddf1ebd5a), [468fdaa7](https://github.com/Jasmetk0/squash-tour-beta/commit/468fdaa7d08d1f08396520d8aa0ccdb8396f0bf3). Fixed actual bug: Restore to signed, truly unopened origin allowed Preview but rejected Execute. Strict original-root selection verifies exact zero-step Restore copy and retains old future. 24-player focused run: 11 retirees, 13 active, identical full state and 7/14 independent steps. Then 256 players, two full W52 seasons to S3W2, three matches/147 rallies, actual expiry and retirements, repeated late branches and exact 57-attribute/Lifecycle parity, 112/115 independent steps with no anchor. 222.798 s, peak child 275,052 KiB, 41,771,008 B SQLite. Prospect growth verified only in signed projection/domain. |
| Old/default v1 across actual prior release | [18ed569a](https://github.com/Jasmetk0/squash-tour-beta/commit/18ed569acc92b54dbfffcf3e6a61cdeb6a570075). Unmodified pre-opt-in SHA 7615b038 created and actually played an eight-player test cup, three matches/145 rallies. Candidate f589d985 opened the real prior Saved file and replayed all 10 commands over seven successors with no anchor; exact Saved world, ranking, match evidence, root and SQLite hash unchanged. Default v1 unchanged. This is representative evidence, not all existing saves. |
| Performance: full cold FAX replay / opt-in byte memo | [2524af72](https://github.com/Jasmetk0/squash-tour-beta/commit/2524af72fa851d1cde91cff691c789f3f8c64cd3). Exact proofs and bytes in all ABBA arms. Wall median 251.824 → 253.768 s, CPU 250.902 → 252.621 s, peak RSS 847,854 → 914,418 KiB; no storage change. Not adopted. Re-executing sporting commands was ~155 CPU s of baseline, exact setup ~41 CPU s. |
| Performance: bounded warm FAX control read | [8c2f4b27](https://github.com/Jasmetk0/squash-tour-beta/commit/8c2f4b27f8130f106c24674a5c89dd6fecef7cfd). Same snapshot and exact Saved/draft controls; 444.052 → 5.635 ms and 1,875,472 → 508 B response on one warm generated 1,000-player W3 Admin. Warm RSS median unchanged (839,740 KiB), read-only disk unchanged. Slim control tokens then drove actual Preview/Execute/Save (4 more matches); stale token rejected. Does not reduce cold boot or replace full roster/history. No browser change. |
| Performance: discarded Turn Pro pregroup experiment | [eccab486](https://github.com/Jasmetk0/squash-tour-beta/commit/eccab486c7b6d2da84d830cf174d7cc9f528a824). Exact 1,000-player/97-revision generated W52 HEAD/decode. Same bytes, no repeatable speed win; ABBA/BAAB wall median 4.629 → 4.798 s, RSS 280,930 → 280,700 KiB. No default change. |

Validation commands and exact executable SHAs are at the linked evidence
commits. They exercise single scopes on disposable generated fixtures, not a
joint acceptance run on the coordinator branch. No hosted pipeline or Windows validation.

## Gates and suggested composition order

1. Preserve the four-Edition FAX source-authentication rules first. Review
   common-route W3 and Managed registration together before the existing-profile
   contract. The descriptor must never be treated as a Create option. Existing
   browser profile resolution and per-action presentation are coordinator-owned;
   no frontend source was touched. Cold boot still performs full verification.
2. Stage 9 and continuous play extend the same policy with a separately pinned
   frame. Reconcile this with Managed W3 admission explicitly, not by accepting
   arbitrary setup ancestors or generic Draw/Entry commands. The physical
   origin and the signed sport/eligibility history must remain distinct.
3. Review the small Gen I cuts individually. The pure FAX frame and native
   confirmation affect related encoding scopes; compose one shared pure
   primitive and recheck both product contracts. Keep legacy read proofs and
   the live sporting adapter until replacement scope is actually proven.
4. Review the native-genesis Restore correction and opt-in RNG version
   independently. Require old explicit/default v1 replay and v2 lineage
   checks on the assembled tree. No default change without Radim.
5. Keep measured micro-optimizations separate from correctness and defaults.
   Compare exact scope, CPU, RSS and disk before adopting; never treat
   read-projection results as faster tournament simulation or cold start.

[Exact generated W4 inventory](https://github.com/Jasmetk0/squash-tour-beta/commit/7052db4700e266996ec717e58ac30b9138d341e9):
WT005 and WT006 have Calendar geometry only. There are no owned announcement,
participation or Following/Draw rows of the listed types in the sealed source.
A different authenticated reference checkpoint/package could supply them; it
has not been verified. No substitute historical data, no actual W4 play, no
ordinary FAX Fork or complete pre-alpha certification.

Reviewed in separate FAX and Gen I lanes, plus root timings and cross-release
RNG proof. No alternate execution model was selected. No additional feature
work was started after the finish-only instruction.
