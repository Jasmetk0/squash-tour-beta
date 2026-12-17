# The exact v13 Saved history reducer change was not adopted

One detached candidate (`8835861bce2b5a5a89cacefd1ec0104741e0d47c`,
base `f3cc4e806a420acd2c0a2d7bdb59606a9d82c9cc`) removed the second
Edition-filtered reducer only from the exact GlobalCompetitionCheckpoint
v13 Saved sport-history projection. Its own complete reducer already walks
the same frozen Slot ledger; legacy and archived fallbacks were unchanged.

Three guards confirmed exact v13 short-circuiting, corrupt v13 archived
fallback rejection, and the unchanged older-checkpoint targeted fallback.
A real Managed HTTP/SQLite journey compared the live confirmed W4 match
and archived W5 projections and exercised exact revision, draft, fork,
Restore and restart boundaries. **4/4 passed** in 52.07 s on local Linux.

A narrow ABBA×2 on one already decoded real W23 slice (8 actual Slot
records, 15 played matches, 9 selected) produced identical projection bytes
(SHA-256 `8113abce2a1902bb746ba99dbce817161c82113908a38aaf6a2483da4d6e99b1`).
Process CPU samples for original were 0.489/0.546/0.800/0.398 s, median
**0.517 s**; candidate 0.372/0.745/0.495/0.781 s, median **0.620 s**.
This is a noisy component read under concurrent local work, not a
full-server or whole-career result.

**Decision:** leave existing code and all checks in place. Redundancy in
the implementation and equal output do not establish a worthwhile speedup.
No runtime source or defaults are changed by this note.
