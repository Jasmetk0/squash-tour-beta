# Strict Fast CI two-shard real native cohort

This is bounded local execution against exact source
`6d5872444fab1460154223bbe4ac7788a7176ae9` (tree
`70498f3220ff14cb1c10de4c71c2039806c4490a`), not hosted evidence.
The script archives the unchanged runtime, CI tools, locks, pytest
configuration, two real native test files and test dependencies into a
clean disposable Git checkout with ordered synthetic base/head parents.
It runs the exact Linux lock checker, then the ordinary audit CLI and
two individual shard CLI invocations in fresh processes.

| Observed shard | Existing test contracts | Runtime evidence |
| --- | --- | --- |
| 0 | L5 branch ownership, wrong Run/head/Branch/root | Four real SQLite tests with four function-scoped `tmp_path` setups |
| 1 | Native sporting Saved component proofs invalidate on each changed authority dependency | Four real component-cache tests with four function-scoped `monkeypatch` setups |

The strict full-witness verifier intentionally rejects this eight-case
audit before issuing any result. Only the diagnostic's in-process
mini-witness is then pinned to the eight independently listed IDs. It
runs the unchanged strict verifier logic against all three telemetry
artifacts and verifies both exact digests and each ordered setup/call/
teardown triplet (24 successful phases). It finally exchanges the genuine
event bodies between the equal-sized shards and recomputes their event
hashes, leaving counts, phase totals, whole modules, fixture histories,
event identity and original audited plan intact. The verifier rejects the
exchange at the per-shard ordered partition digest.

Observed sequential wall samples were 2.914 s audit, 3.064 s shard 0,
2.742 s shard 1, plus scratch/proof overhead. These are local bounded
observations, not a performance improvement or hosted compatibility
claim. The valid-shaped runner image and event IDs are **simulated
local labels**, not machine provisioning evidence. No other actual tests,
hosted workflow, required-check receipt or settings changes were made.

From a checkout containing this proof, evaluate it against a separate
clean Git checkout of the exact source pin with the Linux lock installed:

```bash
PY=/path/to/locked-linux-venv/bin/python
"$PY" tools/prove_fast_ci_real_partition_cohort.py --source-checkout /path/to/clean-6d587244
```

See the [actual JSON verdict](FAST_CI_REAL_PARTITION_COHORT.json).
