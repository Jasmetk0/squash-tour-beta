# Explicit Managed CLI resume checks the receipt's saved week

A hand-selected private clean receipt already bound the exact Run, Branch,
seed, Saved HEAD and position fingerprint, but the explicit
`--resume-checkpoint` path did not compare the receipt's own zero-based
`ordinal` field to the live verified week. The separate
`--resume-persisted` path already checked it. Supplying an output receipt
directory could incidentally catch this mismatch; omitting it did not.

A synthetic 16-player HTTP/SQLite CLI regression made the receipt
well-formed and left its true Saved HEAD, binding, owner and seed intact,
but changed the metadata ordinal from 0 to 1. Before the fix, the CLI
reported `step_budget`, exited successfully and performed a real native
`announce` Save on the disposable career. With the new initial-position
guard, the same request fails with `saved_position_mismatch` before being
treated as a clean resume or reaching Preview, Execute or Save.
The real Saved inspection remains unchanged.

A correct explicit receipt still passes revalidation without granting
execution authority by itself; without `--execute-reviewed`, it reports
`execution_authorization_required`. The private receipt parser continues
to reject a JSON Boolean ordinal. No output/read format, portable receipt
shape, normal fresh-head operation, persisted receipt search, seed policy
or signed command changes.

Red proof: one real CLI test failed in 10.74 s on the compatible
pre-change base. Green proof: the unchanged existing receipt tests plus
the new scenario passed (4 tests in 25.60 s) on the exact combined
operator parent `cee6690147ee19ed7728a6ff9fc9ba030dec6977` with this patch.
Only synthetic SQLite/HTTP and the local CLI were involved.
