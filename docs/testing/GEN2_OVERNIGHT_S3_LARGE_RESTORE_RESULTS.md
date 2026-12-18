# Exact 1,000-player cross-season Restore complete (03:49 Prague)

A single disposable SQLite copy from the now independently replayed final
S3 W1 synthetic checkpoint actually performed stale-confirmation rejection,
then an ordinary Restore to the authenticated old S2 W1. It cold-reopened,
verified the old S1 result set unchanged (**90 matches**, 102 counted
award rows and 3,174 points), then ran ordinary Preview, Execute and Save
advancing S2 W2. A fresh server opened the same S2 W2 full view (apart
from process-local draft counter) and the original S3 W1 Saved header was
unchanged apart from its branch-head marker. The exact original S3 input
was verified byte-identical after cleanup.

The copy's Restore + one ordinary Save ended at 348 revisions. Exact roots,
checkpoint SHA, view/Ranking digests and startup observations are in the
adjacent JSONL. Three fresh native startup waits were 6.432s (S3 origin),
54.125s (restored S2 W1) and 53.367s (continued S2 W2); stock HTTP and local
startup observers were still 120 s. Live safety threshold was 2,250 MiB
and initial admission at least 4,608 MiB. An initial harness boot without
the established internal runtime environment stopped before running native
HTTP; the successful run explicitly used the existing native profile,
not an application change. The previous anchor-free original S3 audit
remains separate; the two new proof-copy revisions were not replayed.
No changes to other owners' branches, reference data, or any hosted runs.
