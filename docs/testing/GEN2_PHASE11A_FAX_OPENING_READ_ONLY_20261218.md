# Experimental FAX Setup: read-only W1 opening inspection

`inspect_reviewed_fax_opening_frame(path, *, run_id, branch_id, expected_head)`
requires the existing internal full-window L5 profile and an explicit current
ninth Saved revision ID and root. It opens only that SQLite file with
`mode=ro` and `query_only`, independently rederives all eight predecessor
revisions and the exact physical W1 frame in one consistent snapshot, and
uses the ordinary strict L5 window decoder. There is no anchor shortcut,
external Gen I database, private stock mirror, or alternate migration root.
The normal `L5Runtime.open` path remains disabled for this setup schema.

The already-published frame has no legacy K-23 initial ranking ordinal or
prefix flag. The decoder derives exactly those two in a temporary validation
context, only after authenticating the frame and verifying the exact initial
ranking date and complete, unclosed W1 root prefixes. It refuses incompatible
facts instead of overwriting them, restores the physical summary after
validation, and writes nothing. A second short read snapshot rejects a moved
HEAD, pending Draft, or replaced file before returning.

The result is an immutable view with pinned Run/Branch/head/root, predecessor
Health revision, week/date, two reviewed Draw Edition identities, population,
fresh Health and inaugural ranking counts, zero games/slots, and the original
checkpoint/Tour fingerprints. It exposes no runtime or mutation capabilities:
no Execute, Save, Restore, Fork, recovery, activation, or product route.
