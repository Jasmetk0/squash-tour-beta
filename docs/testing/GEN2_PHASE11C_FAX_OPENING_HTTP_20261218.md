# Phase 11C: reviewed native opening through shared Admin

The exact Stage 9 **generated** 1,000-player opening started through the
ordinary scoped Gen II Tour Admin route factory rather than the direct
experimental writer. The feature is explicitly opted into by the operator's
Stage 9 review document, retaining the exact World/Calendar digests and
semantic replay. It is not a new default profile, Managed catalogue for
the opening, or a frontend change.

In the real local HTTP exercise:

- Opened a clean signed W1 frame containing no operative Editions or games.
- The existing Saved Draw endpoint exposed only the due owned choices.
  A stale Saved ID, wrong source-plan digest and read-confirm during a
  dirty draft failed closed.
- The exact **three** reviewed Draws were adopted and Saved separately.
  The first shared stock simulation slot processed **16 matchups**. The
  future WT003 remained owned and unplayed, with no extra Draw provided.
- A second cold process verified the exact signed first-slot head and
  continued to expose the same W1 position. The original source SHA
  remained unchanged. Restore before reviewed W3 was refused.
- 224.475 seconds including both cold server starts; not an HTTP latency
  benchmark. Exact final head `gen2-saved-d41b6dd7d85e49ea927a46b55304933a`,
  root `b6f2bad3824ca67cabe7381dc96e8f059983714c45ef865ba0dbca53f46b5247`.
  Verified source SHA `09c0120b7fb76ceadb1bcc48216d299604e6fc403fb4c393b7b4d697d445571c`.

14 focused boundary cases also passed in 2.09 s (Linux, CPython 3.11.18).
The separate continuous experiment closed all four Editions; the separate W3
control is where actual ordinary Restore and later-slot continuation are tested.

```sh
PYTHONPATH=src:. python -m tests.api.gen2_fax_four_opening_http_acceptance \
  --db SEALED_TEST_STAGE9.sqlite --review EXACT_REVIEW.json --sha256 EXACT_PRIMARY_SHA
```
