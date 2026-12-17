# Fast CI strict proof now binds test IDs to individual shard slots

Previously the aggregate required audited counts, disjoint complete union,
whole modules and original order **within** a shard. Two whole one-test
modules could still exchange shard numbers, leaving all those checks green.
This does not show a missing test; it means the observed shards may not be
the planned fixture-grouped shards. That distinction matters before a
narrowed collection or partial retry reuses an audited execution plan.

The planner now computes a SHA-256 per shard from the canonical JSON
array of ordered pytest node IDs, including the empty-array digest for
empty shards. Audit and every ordinary runner compute it from the same
unpartitioned selection, before any partition deselection. The aggregate
requires matching digest vectors across the audit and all accepted
shard receipts, and verifies that the observed ordered subset actually
hashes to the expected entry for that numeric shard. Case selection,
fixture scopes, marker handling, the historical witness, application code
and workflow wiring are unchanged. Strict hosted receipts are schema 3;
strict schema 2 is intentionally not accepted as current plan proof.
Archived schema 1 remains limited to the separate non-authoritative reader.

The new negative case passed the old verifier even after using normal
separate audit/shard fixtures and recomputing each shard's event digest.
It now fails as an ordered-partition digest mismatch. Tests also check
malformed, changed and old-schema plan receipts and real pytest producer
evidence. This is a correctness prerequisite for later scoped efficiency,
not a new scoped execution path or a claim that the current matrix got
faster. No hosted Actions ran and no workflow, reference or branch
protection changed.
