# Reading the source review

Use this review for retention decisions on `buuk@642e209574408af660c8c44713e6e6133812aad9`.
Every module, driver, support file and workflow in the [original bounded inventory](README.md) has an individual review. The rows contain a specific contract, a reason to retain it and two source references with Git blob IDs, physical line numbers and SHA-256 digests of the cited lines. The first points at the subject. The second identifies a production component, helper, consumer or execution boundary relevant to the contract. A single citation does not describe the complete call graph. Use the original inventory for direct and transitive dependencies, fixtures, markers, collection identities, triggers, command locations, measured costs and possible overlaps.

```bash
python -m tools.suite_inventory review --verify-source
python -m tools.suite_inventory review tests/api/test_saved_v2_digest_reuse_http.py
python -m tools.suite_inventory review .github/workflows/saved-v2-acceptance.yml
python -m tools.suite_inventory review --role A
python -m tools.suite_inventory review --role C --technology mixed
python -m tools.suite_inventory review --mechanism migration-runtime
python -m tools.suite_inventory review tests/api/test_gen2_internal.py::test_internal_gen2_migration_play_replay_and_gen1_fallback
```

The review command uses the two committed archives. Building a new inventory does not transfer the review to a different source tree. With `--verify-source`, the pinned commit and every cited file must be available locally. That check uses Git objects, without replacement refs or lazy fetching. A shallow checkout can support archive queries while lacking the objects for source verification. The three workflows with literal historical checkout pins contain nine references to seven commits. Only two objects were locally available during independent review. A separate [GitHub lookup](historical-refs.json) confirmed all seven commit and tree IDs. That lookup did not execute those historical checkouts.

## Classification decisions

The [new archive](source-review.json.gz) has one key per reviewed path under `records`. For an identity query, use `source_review` for current advice. The nested `inventory` retains the first pass. Filters operate on the reviewed module or workflow. The optional `node_reviews` adds a separate case analysis only for the seven pytest modules with a Gen II role. The table counts a path once per role, so column totals overlap.

| Role | Modules and support files | Workflows | Retain because |
| --- | ---: | ---: | --- |
| A · Gen II Core | 11 | 8 | L5 state, live L2 dependencies, migration or writer-specific evidence |
| B · Shared Engine | 1,230 | 58 | Shared behavior or product contracts span implementations |
| C · Legacy Compatibility | 768 | 57 | Stock paths, old careers, fallback, Admin and migration sources remain live |
| D · Migration and Recovery | 478 | 54 | Clean execution cannot prove recovery, rollback or preserved history |
| E · Extended Acceptance | 163 | 46 | Platform, scale, lifecycle, browser or boundary conditions need a separate check |
| F · Diagnostics | 423 | 19 | Evidence, tooling, retrospective work and verification infrastructure need explicit scope |
| G · Proven retirement candidate | 0 | 0 | No comparison established all required dimensions of equivalence |

There are no unclassified rows in this bounded set. Individual dependency edges, runtime reachability and equivalence can still be unknown. Absence of a role or an import never authorizes exclusion. [Classification changes](source-changes.json.gz) list all 792 changed module role sets, including 80 previously reviewed manually and 712 earlier estimates, and all 34 changed workflow role sets. Five decisions were revised following the [cross-review](relevance-cross.json). The original archive is preserved byte for byte. The [machine summary](source-audit.json) contains the digests of the difference table, case counts, commands, observed outputs and resource measurements.

The technology field names the principal path of a file. It is intentionally single-valued. A pytest case inherits its file's technology in the following table. Only seven modules receive additional mechanism-level review. The explicit two-root pytest inventory includes 40 cases outside the default test path.

| Technology | All source files | pytest modules | pytest cases | Critical cases | Long seasons |
| --- | ---: | ---: | ---: | ---: | ---: |
| gen1 | 484 | 401 | 2,905 | 1,645 | 3 |
| saved_v2 | 31 | 13 | 94 | 53 | 3 |
| shared | 307 | 289 | 3,272 | 2,147 | 0 |
| mixed | 22 | 15 | 117 | 49 | 0 |
| gen2 | 5 | 4 | 42 | 30 | 0 |
| tooling | 200 | 91 | 1,469 | 1,252 | 0 |
| web | 416 | 0 | 0 | 0 | 0 |
| **Total** | **1,465** | **813** | **7,899** | **5,176** | **6** |

Of the 5,176 cases marked critical across both roots, the original default critical collection contained 5,159. The other 17 belong to the separate Earth tool tests. That discovery gap is addressed in #2216. Web component coverage spans 4,157 cases in 411 web files and 14 cases in four tooling files. The 60 workflows break down into 42 gen1, 12 mixed, three saved_v2, two shared and one tooling path. Use role A to find every workflow with relevant Gen II coverage.

## How close each Gen II case gets to the runtime

| Mechanism | Cases | Critical | Boundary |
| --- | ---: | ---: | --- |
| migration-runtime | 3 | 0 | Migrates an actual input and exercises the runtime. One requires the optional native writer |
| live-store | 6 | 2 | Exercises an actual store or directory and its state |
| isolated-storage | 1 | 1 | Focused persistence behavior in isolation |
| subprocess-codec | 7 | 2 | Five conditional native-codec calls, one OpenSSL ABI case and one interpreter configuration case. Some execute within the current process |
| component | 14 | 13 | Exercises a component with narrower scope |
| synthetic | 18 | 16 | Test doubles, contracts or synthetic evidence |
| **Total** | **49** | **34** | Static scope, with conditional execution retained |

The three migration paths are in `test_gen2_internal.py`, `test_gen2_closed_editions.py` and `test_gen2_hybrid_handoff.py`. Filtering solely by `gen2` misses seven cases in mixed modules, including all three migrations. A green critical matrix by itself cannot establish these three outcomes. Likewise, of 19 pytest modules importing production Saved v2 directly, nine are tagged `saved_v2` and ten are mixed. All 19 carry role C.

Native and Hybrid are execution descriptions. A stock calendar fork can be native while using inline Gen I storage. Gen I with `saved_v2.rope.1` still has a separate persistence contract. Gen II uses `g2.ledger.l5.v1`, inherits live behavior from L2 and can migrate through it. Keep both versions of stock recovery and the separate L5 checks. A shared tournament rule can be compared using the same inputs and independent expected outcomes. Such a comparison does not certify storage or fallback.

## Reproducibility and limits

The archive has 1,465 file reviews, 60 workflow reviews and 49 individual node reviews. All 3,148 citations resolve to the pinned source across 2,296 blobs. In `tests/tools/test_suite_inventory_review.py` the original review tables are reconstructed in source order and checked against all 14 input digests before taking account of the documented five corrections. The physical line separator is LF. Embedded Unicode line separators inside string literals do not start a new source line.

On `63b42bd49cf99b9227e4a2788c6e03fc5dfddeea`, the 31 focused diagnostics passed in normal module order, reversed module order and reversed node order. The explicit two-root collection contained 7,930 cases. Removing only these 31 additions restored all 7,899 original identities. Within the default test root, all 7,859 original cases also retained ordered fixtures and markers. The new critical collection has 5,190 cases. Five command checks include a nonexistent node, which was rejected with exit 2. A review of the preceding revision found a vacuous exclusion check for a nonexistent browser path. The correction first verifies that the real `scripts/saved_tour_calendar_browser_checks.py` is Gen I and included by role C, then checks exclusion under C with mixed technology. No selector, workflow or runtime reads this classification. No runtime, billing or release result can be inferred from these counts.

### Independent checks and their scope

[Integration review](source-replay.json) checked the join of all 12,070 pytest and Vitest identities, citation locations, definitions and command sites. A fresh Vitest list under Node 24.19.0 was byte-identical after replacing only the absolute path prefix. All 4,171 positions and both duplicate-title pairs survived. The reviewer originally contributed the separate 49-case mechanism table. The replay independently verifies its integration, and does not constitute a second blind classification of those cases. The earlier cross-review covers a separate sample and the initial ten input tables.

The 3cf34f3c and 63b42bd4 collections have identical SHA-256 digests over all 7,930 IDs and separately over the 5,190 default critical IDs, with one LF after each node. A swapped parameter belonging to the same test body cannot always be distinguished by the ownership of a line alone. Exact parameter IDs, owner metadata and pinned archive hashes remain necessary. None of these listing checks executes the underlying product scenarios.
