# Phase 10G: strict Saved match batch

The archived catalogue must first authenticate the requested Saved position in
the selected Run/Branch lineage. The core batch API accepts its already-loaded
probe and its exact `(revision_id, root)`. It rechecks the owner and canonical
stored header, file identity, SQLite data version and the probe's positions.
Fork ancestry can be shared without giving a reader access to another Branch's
unreachable Save. A missing record fails the entire request.

The batch keeps only a bounded, per-call memo of strict event-model decodes.
It does not replace event authentication or segment membership, persist a cache,
alter Save/replay, or reuse matches across positions. Replay, dirty Working Draft
and write transactions do not acquire a historical memo. No default, FAX gate,
or Gen I path changes.

## Reproduction on generated Linux data

```sh
PYTHONPATH=src:. python -m pytest -q -o addopts='' tests/experiment_gen2/test_match_membership.py
SQUASH_GEN2_BATCH_ABBA=1 PYTHONPATH=src:. python -m pytest -q -s -o addopts='' \
  tests/api/test_gen2_archived_match_batch.py
```

The long proof creates a generated 128-player padded two-Edition W4, actually
plays 40 matches through HTTP, and audits the W5 Saved ranking from origin.
It opens exactly the same SQLite file across four fresh processes
(individual, batch, batch, individual) and compares all forty complete
serialized match SHA-256 values, order, authenticated read counts and store bytes.
It then forks, restores the child to Qualification, and compares simultaneous
reads of the same original ancestor in its source and child lineage. Results
at the older Qualification exclude unplayed Main. Timings are lookup time only,
not total season runtime, API latency, or authorized FAX acceptance.

## Measured exact matched arms

| Arm | Lookup wall (s) | Lookup CPU (s) | Whole process HWM (MiB) |
| --- | ---: | ---: | ---: |
| Individual A | 110.80 | 110.59 | 442.33 |
| Batch B | 6.96 | 6.96 | 363.87 |
| Batch B | 6.57 | 6.54 | 363.86 |
| Individual A | 105.75 | 105.63 | 443.16 |

The median lookup fell from **108.27 to 6.76 seconds** (16.0×); no individual
or batch arm exceeded the unchanged 120-second subprocess timeout. All received
the same frozen synthetic SQLite SHA, identical ordered 40 full match hashes,
198 authenticated blob reads, 803,336,098 decoded bytes, and zero writes. Batch
made two explicit authenticated header reads. Shape/scale and Linux workload
are not comparable to the prior 64-player W52 measurement; these are within-
fixture paired arms. [Exact measured evidence](evidence/gen2-strict-saved-match-batch-128-20261217.json).

The concurrent-source/child checks also passed after a real Fork, HTTP Restore
and separate child anchor-free audit: all forty W5 record hashes on each
reachable branch (requests in opposite order), all sixteen Qualification hashes
at the older selected revision, a rejected then-unplayed Main record, and
unchanged SQLite bytes across those reads. Generation and cold verification
were run in separate stages on the retained synthetic fixture after correcting
the harness import order. The fast integrity suite passed all 41 cases, including
cross-connection writes, owner rejection, dirty probes and bounded inputs.
