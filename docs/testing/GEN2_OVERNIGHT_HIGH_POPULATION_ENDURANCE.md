# Guarded generated 1,000-player, two-completed-season witness

Accepted product base: published `455a001a2470361fe1e138290547cdcb4d4c5256`
(tree `4ac42ba399f7975858e6f1bdff43966c50dbc708`).
The authoring checkout `f3cc4e806a420acd2c0a2d7bdb59606a9d82c9cc`
was validated on the identical tree. Additions here are harness, tests
and documentation only.

This is a local-only generator and controlled witness, not FAX, ATP,
Managed catalogue or release acceptance. It starts an entirely fresh
three-season W52 horizon. The optional 24-edition profile uses six
reviewed same-week Q/Main pairs in each of the first two seasons:
W9/16/23/30/41/52. It checks 180 genuinely played matches (if the whole
run passes), per-edition qualifying winners/awards, W52 publication
twice, expiry of S1 W9 points at S2 W10 while retaining signed history, no S1 point
leak into S3 W1, exact cold restart, and a separate replay from genesis.
No manual draw fields, private career, hosted workflow, or new product
setting is used.

Before running this larger local correctness proof, verify the
authorized candidate, no competing timing/hosted work, adequate current
capacity (recommended ≥4.5 GiB host available and ≥1.2 GiB temporary
filesystem free for the selected 24-edition trial), and a fresh output
directory. Absolute host paths are chosen per run.

```sh
PYTHONPATH=src:. python -m pytest -q tests/tools/test_gen2_auto_entry_scale_witness.py \
  tests/tools/test_gen2_auto_entry_two_completed_seasons.py \
  tests/tools/test_gen2_auto_entry_capacity.py
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.auto_entry_two_completed_seasons \
  --players 1000 --editions 24 \
  --deadline 2026-12-18T08:30:00+01:00 \
  --startup-min-memory-mib 4608 --startup-min-free-mib 1280 \
  --min-memory-mib 2250 --min-free-mib 512 --pause-max-s 180 \
  --replay-timeout-s 1500 \
  --progress /tmp/fresh-owned-gen2-endurance.jsonl \
  --rolling-dir /tmp/fresh-owned-gen2-endurance-checkpoint
```

The startup reserves are checked just before opening the initial career;
the separately specified active reserves protect subsequent commands and
checkpoint copies. These local admission thresholds do not replace
host monitoring or impose resource limits on the engine. The memory
sample combines Linux available and visible finite cgroup headroom when
available; the evidence explicitly records when only Linux host memory
is visible. Filesystem reserve comes from the temporary filesystem.
If these observations are absent, the witness refuses new operations.
Before each new Preview and first Execute it must be clean Saved and
strictly before the explicit offset-aware deadline. It may pause in
the same process from exact Saved state, retaining source head/root, but
does not interrupt or delay a started Execute→Save pair. With a bounded
pause exhausted or deadline reached, it stops cleanly, emitting the exact
checkpoint instead of claiming a pass. This does not reconstruct witness
memory after executor loss or restart automatically.

At cross-season boundaries, the S2 W10 expiry checkpoint, or a safe stop,
it may retain a single checksum-verified, bytewise read-only SQLite copy
with no pending WAL, and only if the additional staging copy still leaves
the configured reserve. Otherwise the exact clean original and hash
manifest remain without a second copy. Other Saved windows do not copy
SQLite. No database bytes are
intended for GitHub. The longer replay timeout only changes the local
benchmark observer; it never changes replay validation or product
timeouts. Do not treat peak database/WAL file sizes as I/O-operation
counts or bytes written.

Fixture/capacity controls: 19 tests passed, including full validation
of the 24 authored edition descriptors against the current contract.
The ordinary CLI with an expired offset-aware deadline returned exit 75
and an explicit `deadline_reached` receipt before constructing any SQLite
file. These are setup and admission checks only, not evidence that a
1,000-player multi-year run has completed.

## Actual trial started: exact early Saved evidence

Measured harness `9f8b070bfeaac1d454a8cd1d86817e9f8e9122a5` on the exact
accepted product above. All 20 fixture/guard controls passed on that
harness. Real CLI installed 24 synthetic editions and generated 1,000
players in 9.824 s. S1 W5 Saved at 33.667 s, after the
actual signed calendar scheduling operation and four exact automatic
Entry decisions; 10 signed revisions. Exact clean root
`8b119098b198fce2593ab951593d9f3c42615795e27ff93f9a6cfd5a6ed41cc9`, SQLite SHA-256
`6bc63d7914e6802c6699585d31adbc5f1000b4e5a8d3446fc7259fcba0d6fd70`. The accompanying JSONL deliberately claims
only the latest independently recorded scope, not completed seasons.

S1 W24 exact clean Saved at 403.615 s: six actual tournament
confirmations, 24 actual Simulation Slots, and 24 signed Entry
decisions. Signed revisions: 85; SQLite 49,532,928 B, SHA-256
`56392b85d14b4f6b44b059fe8090766de6f0126ef3f0e852872c24566e8e1a6c`.
No extra SQLite copy was created at this ordinary window checkpoint.

### Clean W35 to W52 arrival; bounded startup stop

- S1 W35: 737.080 s, eight real tournaments confirmed and 116 signed
  revisions; SHA-256
  `633d1076ad415303fe40736436b98eeccdb593ed985a8c91e55b7d8f01be83c3`.
- S1 W52 arrival: 1,413.197 s, 163 signed revisions, ten earlier
  editions closed, 40 actual Simulation Slots, 48 signed automatic
  Entry decisions and 12 draws. Final-week games were not started.
- The 40-second startup watchdog supplied by the test helper had not
  observed readiness while the fresh server was alive; the helper then
  shut it down and no final-week mutation was witnessed. Untimed
  startup/listening messages do not establish a process failure. This is a bounded
  startup observation, not a simulation failure or data-loss claim.
- The original SQLite remains byte-identical to W52 arrival, SQLite
  quick_check ok, zero drafts, no pending WAL. Exact head
  `gen2-saved-4211dd4cd098499586df0da11daa22c9`, signed root
  `f9b2345eec95619946440bf1650428f0cf690c2d2959b7da0e1c4bb20ff8b061`,
  SHA-256 `5a1fa952c587d4bd0c117ae39787945fbff53d0618f7f96fa39e3cdcb99b010f`
  (108,695,552 B). The first observer did not finish; end-to-end
  resource totals and independent replay are not yet measured.

### One exact clean continuation

Continuation harness `c1cc10fcbba78fbbe29959e4a8f21287aa565c25` on the
same accepted product. Re-verified the byte-exact original and authenticated
all 162 prefix requests and receipts plus 51 signed week transitions,
restoring witness accounting for all 12 draws, 12 Main cutoffs and 12
Final Commitment fields (48 Q candidates, 18 deadline slots, no warnings).
Used a disposable exact copy and a single local 120-second health
observer. The engine and standard HTTP 120-second request timeout stayed
unchanged. Normal native health became ready in 45.260 s; the first
full Calendar Tour GET after readiness took 5.767 s. Before any mutation,
the GET and clean ledger position matched the original exact W52
head/root, 163 revisions and the expected first final-week slot.
This confirms a bounded previously unobserved startup was possible; no
end-to-end timing is inferred from the interrupted observer.

### First completed 1,000-player season and cold S2 W1

The resumed copy actually played both final-week editions (15 games)
and signed W52 at 210.611 s **of this continuation segment**. Normal
rollover Saved the week and published ranking awards at 280.959 s.
Separate cold S2 W1 verified at segment 340.093 s (59.132 s observed
restart and view, including 53.214 s to health). The original segment
only measured through S1 W52 arrival at 1,413.197 s; these observations
do not constitute an uninterrupted whole-season benchmark.

All 12 owned first-season editions were played: 90 matches, 4,508
rallies, 18 actual qualifying winners moved into their Main draws,
102 published ranking award rows, 17 from the last week. All 1,000
identities survived, including eight retired, with no historic award
loss. Exact 12 Main and Final cutoffs, 48 Q candidate entries, 18
signed deadlines and no availability warnings or forecast.

The clean rolling SQLite copy had 174 signed revisions; SHA-256
`b1941670c7c313f9d49321845a207facf7983f95846f85d28e7dfa08aebc62b9`
(113,795,072 B), Saved head `gen2-saved-2af67d098f0744f686bb485be0394996`,
root `2db73f8944864ac8de703b94113e682b8e01cb11cb9bd55fe1afd1af0a995270`.
The guard also observed clean low-memory pauses before Preview and
before first Execute, then resumed at the very same signed roots with
reserves unchanged. The first W52 command's exact retry returned the
same result before ordinary Save. S2 and independent whole replay are
still running/pending.

### Optional clean capacity-wait budget (staged)

For a future generated full endurance or W52 resume invocation, add
`--pause-total-max-s 300` to stop after five minutes **total** spent waiting
at clean capacity gates, even when brief recoveries reset each gate's own
`--pause-max-s` / resume wait cap. This applies only to the current process;
a later explicitly launched resume has its own new budget. Default behavior,
admission floors, absolute cutoff, readiness timeouts and HTTP timeouts are
unchanged. Time spent doing useful work does not count against this budget.

When opted in, wait telemetry records cumulative/budget seconds. A recovery
only admits the next operation if the gate still sees the same clean receipt.
An exhausted budget emits `capacity_stopped` with
`reason=total_capacity_wait_exhausted`, then follows the existing clean
checkpoint/retention path and returns 75. It does not add a gate between
Execute and Save or interrupt a write. The existing active process is
unaffected. This bounds accumulated waiting across capacity oscillations; it
does not invent a new floor, hysteresis or product behavior.
