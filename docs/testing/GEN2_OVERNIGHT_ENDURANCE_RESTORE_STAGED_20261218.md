# Staged synthetic 1,000-player cross-season Restore

This is staging and guard-test evidence only. No large Restore was launched.
The acceptance tool recognizes the exact generated 1,000-player / 24-Edition
producer invocation on `9f8b070bfeaac1d454a8cd1d86817e9f8e9122a5`, not arbitrary
or private career files. It requires the S2 W1 and S3 W1 cold boundary records
and the exact S3 W1 retention record. The rolling file need only retain final
S3 W1; the S2 W1 target is looked up in its authenticated ancestry. Missing,
partial, ambiguous or overwritten terminal evidence blocks instead of guessing.

After producer release, with local capacity and enough time before cutoff:

```sh
PYTHONPATH=src:. python -m tools.gen2_controlled_bench.endurance_restore \
  --checkpoint /generated/rolling/latest.sqlite \
  --manifest /generated/endurance.jsonl --tmp-dir /disposable/fs \
  --min-memory-mib 4500 --min-free-mib 512 \
  --deadline 2026-12-18T08:30:00+01:00 --audit-timeout-s 2400
```

Set reserves according to the actual dedicated Linux observer. Admission
requires room for one copy **plus** the disk floor. Subsequent gates require the
same floors and conservative headroom for normal HTTP requests and clean
shutdown before the cutoff; absolute cutoff is a last-resort stop on the
disposable copy only. Source bytes and no active source WAL/journal are
verified before copying and after cleanup. No source or secondary copy is
written. An insufficient window/capacity, missing checkpoint, ordinary endpoint
conflict, assertion failure or optional audit timeout does not emit completion.
Standard native loopback HTTP remains at 120 seconds per request.

The proof authenticates the native S2 W1 target, checks terminal S3 points after
expiry while retaining all S1 match/results, rejects an intentionally stale
Restore confirmation, then submits ordinary Restore. It compares the full
Official Ranking with the authentic S2 W1 bookmark and confirms the old S3
Saved history header remains exact, including the cryptographic roots and
fingerprints (apart from the expected HEAD marker). It cold-reopens the restored
server, tries real Preview/Execute/Save to S2 W2, and cold-checks the full view
with only the process-local draft counter normalized. A genuine typed HTTP
conflict is reported without an alternate command. The optional CLI replay
starts at the native origin and requires `anchor=not-used`. No equivalence
between RNG outcomes across different new revisions is claimed. This is not
private FAX/ATP, hosted, Managed, browser or Windows acceptance.
