# PR cleanup and continuous Gen I retirement

16 December 2026 · owner approval required for any closure. No branch or artifact deletion. Preserve review history and exact heads. This is the first actionable tranche of [inventory](INVENTORY.md).

## Batch A — two redundant open PRs, proposed for approval now

Compared each of the 244 original open PR heads with buuk `fa4cd02dc5227768f75b3d12d3501a40ded30a68`. 243 comparisons returned results, one (#1991) failed. Only these two heads are exact ancestors; they have no direct open PR targeting their head branch in the audited set. Their implementation and tests are already in reachable history. Before closing recheck live head, open dependants and unresolved substantive review; mark as already contained, do not claim a new merge or delete the branch.

| PR | Exact head | Compare proof | Proposed closure |
| --- | --- | --- | --- |
| [#1810](https://github.com/Jasmetk0/squash-tour-beta/pull/1810) | `bb0cfdbfa22c13c542ea24ff9f77f165064e109f` | [1007 ahead / 0 behind](https://github.com/Jasmetk0/squash-tour-beta/compare/bb0cfdbfa22c13c542ea24ff9f77f165064e109f...fa4cd02dc5227768f75b3d12d3501a40ded30a68) | Redundant after integration |
| [#1809](https://github.com/Jasmetk0/squash-tour-beta/pull/1809) | `ebbe995b348961d15cbcc283b280ef8f5dfaeffb` | [1006 ahead / 0 behind](https://github.com/Jasmetk0/squash-tour-beta/compare/ebbe995b348961d15cbcc283b280ef8f5dfaeffb...fa4cd02dc5227768f75b3d12d3501a40ded30a68) | Redundant after integration |

## Batch B — 12 historical diagnostics, proposed for retirement review

Source files and titles were inspected; these are explicitly bounded diagnostic or experiment proposals. No direct open base dependants were found. Exact-head PR-event runs below are completed. Artifact lookup returned zero live artifacts for these **specific returned runs**; body-linked push/manual runs and artifact references need separate review. Some contain unique tests or diagnostic scripts. Closing the proposal retains files and GitHub discussion; extract any still-needed reusable assertion or benchmark into the active contract register before closure. Keep their results including failures, and the original branches. Owner can approve the batch after that check. No closure until done.

| PR | Head | Exact-head PR runs | Direct dependants | Live artifacts listed |
| --- | --- | --- | ---: | ---: |
| [#2162](https://github.com/Jasmetk0/squash-tour-beta/pull/2162) | 6eb0974e4582cdb56b814734a4d1528f3f6eb806 | [49137238264](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49137238264) success | 0 | 0 |
| [#2141](https://github.com/Jasmetk0/squash-tour-beta/pull/2141) | 23164730dcc247b0cd0cad5b5d751ae59f710969 | [49021041363](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49021041363) success, [49021041380](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49021041380) success | 0 | 0 |
| [#2134](https://github.com/Jasmetk0/squash-tour-beta/pull/2134) | db96d0b01810c23163a564d33f48914e7a1e877d | [49014854603](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49014854603) success, [49014854612](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/49014854612) success | 0 | 0 |
| [#1958](https://github.com/Jasmetk0/squash-tour-beta/pull/1958) | 4c4cdee39b455c962d33e2860935d6554f726142 | [46530077992](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46530077992) failure | 0 | 0 |
| [#1952](https://github.com/Jasmetk0/squash-tour-beta/pull/1952) | a5e70a77772e9ac59c28de8a329c4e0e133e7704 | [46410445384](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46410445384) success | 0 | 0 |
| [#1824](https://github.com/Jasmetk0/squash-tour-beta/pull/1824) | b9960f1c12f10ef1ad912189a19544f99d208f98 | [43966814206](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/43966814206) failure, [43966814217](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/43966814217) success | 0 | 0 |
| [#1822](https://github.com/Jasmetk0/squash-tour-beta/pull/1822) | c68ded8e78f08bd501422df6e45becfd641e6453 | [43956334202](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/43956334202) success, [43956334331](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/43956334331) success | 0 | 0 |
| [#1818](https://github.com/Jasmetk0/squash-tour-beta/pull/1818) | 6ffacf079e002bbf0dea3db2df7ef18167ef99f7 | [43958004449](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/43958004449) failure, [43958004212](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/43958004212) success, [43958004122](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/43958004122) success, [43958004173](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/43958004173) success, [43958004507](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/43958004507) success, [43958004206](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/43958004206) success, [43958004169](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/43958004169) success | 0 | 0 |
| [#1817](https://github.com/Jasmetk0/squash-tour-beta/pull/1817) | fac6146f7361186348f8f6ed410cd77dccfa1ec8 | [43931906798](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/43931906798) success, [43931906962](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/43931906962) failure | 0 | 0 |
| [#1816](https://github.com/Jasmetk0/squash-tour-beta/pull/1816) | 94936cb07eab555b7f207186e60f78dd158441b5 | [43930338950](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/43930338950) success, [43930337697](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/43930337697) failure | 0 | 0 |
| [#1815](https://github.com/Jasmetk0/squash-tour-beta/pull/1815) | 8ae82c117733ae7cecd2ca1b3246e898c1f088d5 | [43919075062](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/43919075062) failure, [43919075227](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/43919075227) success | 0 | 0 |
| [#1813](https://github.com/Jasmetk0/squash-tour-beta/pull/1813) | b1fee69d4841b140fd8e6337d406437eaaee3335 | [43909573683](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/43909573683) success | 0 | 0 |

- #1813: preserve ATP unsupported-scale diagnostic and relevant input restrictions.
- #1815/#1816/#1817/#1818/#1822/#1824: preserve W12 real sport, cold read, paired A/B, write growth, HTTP attribution and CPU call graph respectively. These historically measured Gen I/Saved paths; do not infer Gen II parity or speedup.
- #1952/#1958: preserve cross-platform giant diagnostic results and the incomplete/failing cells. Do not retry the whole matrix to close metadata.
- #2134: paired archive experiment rejected migration-time archive writes for FAX v4; retain negative result and deferred read reconstruction contract.
- #2141/#2162: preserve integrated FAX and W5/W7 compatibility contracts. Retain any unique test not covered by the accepted Phase 9 suite.
- Hold #2033 separately because its delta contains actual runtime code and a test. Keep #1991 unresolved due to the comparison error. No action on owner-only #2056.

## Batch B1 — metadata closure candidates after the 16 December follow-up

Rechecked all 12 Batch B exact heads, current open status, direct open base dependants, review submissions and inline threads. No direct open dependant or inline thread returned. Eleven had no review submission; #2162 has reviews and remains on hold. Looked up artifacts on 29 distinct linked runs, including the separately triggered diagnostics and result comments: only #2162-related FAX runs returned live artifacts (see [retention](FAX_RETENTION.md)). Looked at the source test files, not only their names. The following eight can be proposed for owner-approved **metadata closure**, with original branches, scripts, PR discussions and measured results retained; none is proposed for merging.

| PR | Evidence retained and reason for disposition |
| --- | --- |
| #1813 | [Actual backend log](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/43909573683/job/133447617502): the two wrappers passed (644.18 s for 1,000-player empty-week and 320.73 s for the 15-match ATP Finals; 2 passed, 6,062 deselected, 995.42 s overall). They instrument existing accepted functions, both still present in audited buuk: `tests/api/test_atp_next_gen_edition.py` and `tests/application/test_earth_world_package_run_integration.py`. Do not claim a combined world or W52 season; preserve the mandatory actual ATP season acceptance and separate scenario labels. |
| #1816 | [Cold GET profile](https://github.com/Jasmetk0/squash-tour-beta/pull/1816#issuecomment-6925595367): read-only, SQL execute 1.204 s of 114.350 s profiled wall; JSON, Pydantic and lineage dominate sampled CPU. Script/workflow only. Treat as old Saved evidence, not Gen II performance. |
| #1817 | [Same-input A/B](https://github.com/Jasmetk0/squash-tour-beta/pull/1817#issuecomment-6925983345): median 98.652 → 54.949 s cold GET, equal canonical response hashes. Script/workflow only; two observations per arm, not a season speedup. |
| #1818 | [Physical 16-case Merkle test](https://github.com/Jasmetk0/squash-tour-beta/pull/1818#issuecomment-6929671595) and earlier comments retain W12 storage/write/growth, event dedup and physical versus logical byte accounting. Independent scripts/workflows only. Scratch 32KB/512B result is not approval to change production page size or node cutoff; retain exact reconstruction/tamper rejection and independent current-engine measurement. |
| #1822 | [A–B–B–A](https://github.com/Jasmetk0/squash-tour-beta/pull/1822#issuecomment-6929815129): 215.290 vs 192.881 s median; 22.409 s of surplus HTTP harness requests, not an engine speedup. Three unit tests import the diagnostic-only attribution helpers and validate route labels, fixture assertions and summary integrity. Preserve them with that script; do not remove engine idempotency checks. |
| #1824 | [Instrumented Save](https://github.com/Jasmetk0/squash-tour-beta/pull/1824#issuecomment-6931018530): exact 47th Saved revision, 47,731,604 added JSON bytes; cProfile overhead prevents comparison with unprofiled wall time. Three unit tests import the diagnostic-only profiler helpers, checking exclusive/inclusive reporting, synthetic evidence and category labels. Retain them with that script, not as production tests. |
| #1952 | [Original matrix](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46313646732) 18 failed jobs; [corrected pilot](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46410434671) all three OS/architecture jobs passed at small scale. No full-size candidate acceptance. Source workflow, documentation and scripts only. Retain corrected pins and the cross-platform acceptance obligation. |
| #1958 | [Final matrix](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/46530037050) all 18 jobs finished, 10 failures and eight cancellations; zero successful jobs. The PR body's 13-cell audit is an earlier snapshot. Source workflow, documentation and scripts only. Preserve incomplete results and CPU host mismatch; future Gen II cross-platform benchmarking needs matched workloads and independent integrity gates. |

**Hold B2:** #1815 contains an independent populated W12 product scenario, [dedicated run](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/43919075227/job/133481140425) 256 players, 8 completed Editions, 24 matches, 1,760 points, 46 Saved revisions, 790,491,136 SQLite bytes and 2,528.964 s total through cold reopen; its [separate Fast CI](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/43919075062/job/133481242905) failed on Admin group UI authority (439 passed, 1 failed). Require coverage mapping before closure. #2141 includes unique optimized-path-use, atomic recovery and whole-history checks; #2134 includes every-score/seed equivalence and player-development divergence checks. Map these to accepted current contracts before closure. #2162 has live FAX W5/W7 compatibility artifacts and a 57.6 MB W7 input expiring 20 December, so preserve the input and summaries and check the migration contract first. No additional experiment runs merely for cleanup.

Owner must explicitly approve closures (Batch A and B1 together or separately). Recheck exact heads/dependants immediately before execution. Preserve all historic branches and distinguish closed-unmerged from contained-in-buuk.

## Batch C — after consolidated acceptance

Source deltas were compared file-by-file at the exact #2247 head `461c2c38df8b62b27456179db0244cef8f453fd0`. Counts require equal Git blob SHA; differing or missing files need semantic review, not automatic deletion. These are candidates for disposition only after the parent is accepted and on current buuk. Preserve any direct dependant and inspect the actual integrated tree. Do not merge the source PR again by default.

| PR | Exact source files in #2247 | Total changed paths | Remaining mismatch |
| --- | ---: | ---: | --- |
| [#2195](https://github.com/Jasmetk0/squash-tour-beta/pull/2195) | 2 | 2 | None |
| [#2196](https://github.com/Jasmetk0/squash-tour-beta/pull/2196) | 2 | 3 | edition_inspection.py |
| [#2198](https://github.com/Jasmetk0/squash-tour-beta/pull/2198) | 2 | 6 | fax_finals_race.py, history_lookup.py, runtime_l5.py, test_fax_finals_publication.py |
| [#2199](https://github.com/Jasmetk0/squash-tour-beta/pull/2199) | 0 | 2 | slot_encoding.py, test_gen2_internal.py |
| [#2200](https://github.com/Jasmetk0/squash-tour-beta/pull/2200) | 3 | 3 | None |
| [#2201](https://github.com/Jasmetk0/squash-tour-beta/pull/2201) | 2 | 3 | automatic_entry_validation.py |
| [#2202](https://github.com/Jasmetk0/squash-tour-beta/pull/2202) | 2 | 5 | fax_finals_race.py, history_lookup.py, runtime_l5.py |
| [#2204](https://github.com/Jasmetk0/squash-tour-beta/pull/2204) | 6 | 10 | gen2_admin.py, active_read.py, edition_inspection.py, test_gen2_cooperative_history.py |
| [#2205](https://github.com/Jasmetk0/squash-tour-beta/pull/2205) | 8 | 11 | opening_main.py, fax_regular_sources.py, test_fax_second_season.py |
| [#2206](https://github.com/Jasmetk0/squash-tour-beta/pull/2206) | 2 | 3 | runtime_l5.py |
| [#2208](https://github.com/Jasmetk0/squash-tour-beta/pull/2208) | 0 | 3 | runtime_l5.py, slot_encoding.py, test_gen2_internal.py |
| [#2210](https://github.com/Jasmetk0/squash-tour-beta/pull/2210) | 4 | 5 | fax_finals_entry.py |
| [#2211](https://github.com/Jasmetk0/squash-tour-beta/pull/2211) | 1 | 2 | test_fax_w61_overlap.py |
| [#2212](https://github.com/Jasmetk0/squash-tour-beta/pull/2212) | 4 | 5 | automatic_entry_validation.py |
| [#2213](https://github.com/Jasmetk0/squash-tour-beta/pull/2213) | 4 | 5 | gen2_admin.py |
| [#2214](https://github.com/Jasmetk0/squash-tour-beta/pull/2214) | 3 | 3 | None |
| [#2215](https://github.com/Jasmetk0/squash-tour-beta/pull/2215) | 1 | 2 | active_read.py |
| [#2218](https://github.com/Jasmetk0/squash-tour-beta/pull/2218) | 2 | 3 | runtime_l5.py |
| [#2220](https://github.com/Jasmetk0/squash-tour-beta/pull/2220) | 2 | 3 | runtime_l5.py |
| [#2230](https://github.com/Jasmetk0/squash-tour-beta/pull/2230) | 2 | 4 | active_read.py, edition_inspection.py |
| [#2232](https://github.com/Jasmetk0/squash-tour-beta/pull/2232) | 8 | 8 | None |
| [#2234](https://github.com/Jasmetk0/squash-tour-beta/pull/2234) | 3 | 4 | fax_finals_entry.py |
| #2251 | 2 | 3 | edition_inspection.py includes added failed-append guard |

The four exact-file matches (#2195, #2200, #2214, #2232) are the strongest next group after integration. The remaining source chain and #2189/#2169 require ancestry, byte or behavioral equivalence checks. #2197/#2203/#2209 were already handled by merged #2245. Keep historical #2177/#2233/#2242 as evidence until their unique content is in current documentation. Do not close active storage, package, player or CI work by title.

## Documentation consolidation — #2191

The three owner-approved planning documents at #2191 head `81548c45d1650e551aea5a1be91559d00361038b` are carried forward byte-for-byte in #2256, with the roadmap's navigation and the newer owner decisions reconciled. This preserves the five engineering stages, private storage budget and optional 81-edition FAX scenario. Propose #2191 for disposition only after #2256 integrates, after verifying the resulting files and any new changes or dependants. No closure now.

## Continuous Gen I retirement

Do not wait for final cutover. For every candidate legacy path, identify its owner/callers, existing saved formats and unique tests. Separate obsolete implementation-only helpers from shared sporting rules, readers, recovery, migration, historical evidence and currently used standard Admin. Check the latest tree, actual execution coverage, negative tests and deterministic comparison. Prepare small removal PRs only when all relevant replacements are established. Reuse #2217's inventory and #2242's contract map; no blanket name-based removal. Keep compatibility/restore paths until supported migration and rollback are verified. No legacy deletion in this documentation PR.

For each future batch record the original SHA, replacement/absence evidence, dependency and review check, owner approval, close result and retained refs. For obsolete diagnostics record where the negative and positive results and any unique test now live. Closing PR metadata must not be used as evidence that its changes are merged.

## Executable disposition checkpoint · 17 December 2026

Rechecked live PR metadata, exact heads and direct open PRs targeting each source branch. This is a closure proposal, not authorization or integration. The audited `buuk@fa4cd02dc5227768f75b3d12d3501a40ded30a68` is unchanged. Preserve source branches, original commits, review/evidence and artifacts; never close issue/task ownership merely because its PR is closed. Record a disposition comment in each PR (include accepted target SHA or historical-only treatment), then close metadata only after Radim's explicit approval. Do not mix the following groups into one automatic closure action.

| Group | Proposed PR numbers | Evidence and condition |
| --- | --- | --- |
| A · already integrated (2) | #1809, #1810 | Both are still open at the pinned heads above; exact ancestry rechecked: 1006/1007 ahead from each respective head to buuk, zero behind, merge base equals original head; no direct open base dependants. These can be approved now, independently of #2256/#2261. |
| B1 · completed historical diagnostics (8) | #1813, #1816, #1817, #1818, #1822, #1824, #1952, #1958 | All eight are still open, same pinned heads as the prior evidence table, and no direct open base dependants. Prior diagnostic evidence is retained above; none declares a production fix or full current-engine acceptance. Recommend metadata-only closure after #2256 (this durable disposition document) is accepted or equivalent evidence is recorded in each PR. |
| C1 · exact source matches in runtime candidate (4) | #2195, #2200, #2214, #2232 | 2/2, 3/3, 3/3, 8/8 changed-path Git blobs respectively match #2261 at ec8ed845; no direct open base dependants. After approved integration, recheck all 16 on live buuk and retain source links before proposing closure. No duplicates merged. |
| C2 · five runtime source records (5) | #2260, #2259, #2254, #2253, #2247 | The reviewed consolidated tree #2261 exactly preserves source #2260 except three reviewed blobs. Wait for accepted integration, verify live source coverage and close leaf-first in listed order. #2251 additionally targets #2247 and retains its own review: disposition/rebase it first; do not close its parent branch or discard it. No deletion of branches. |
| D · document supersession (1) | #2191 | Three of four changed paths byte-identical to #2256; ROADMAP is deliberately consolidated and retains the engineering-stage references and later owner decisions. No direct open base dependants. After accepted #2256, verify the live tree and semantic roadmap reconciliation before closure. |

Twenty specifically named PRs are now grouped, ten independent of the runtime merge; only A is already integrated. B1 requires durable evidence, C/D remain conditional. The 4 held diagnostic cases #1815/#2134/#2141/#2162 and the other partially matching Batch C paths remain HOLD; no automatic closure based on title/age or partial matching. Keep #2257 (CI) and #2258 (packages) alive as active separate work. Every group requires fresh dependency/HEAD verification and individual evidence if circumstances change.
