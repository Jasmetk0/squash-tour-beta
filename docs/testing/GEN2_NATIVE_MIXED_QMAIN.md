# Phase 10E: shared Qualification in one native W52 calendar

An explicitly authored Category Package with scope `native_qmain_mixed_pair.v1`
owns exactly two distinct synthetic Editions. Both use the shared canonical
4-Main/4-Qualification/1-qualifier contract. One source is an ordinary v2
Edition, one is the existing v3 consecutive-week source. They must share
announcement, review, and both physical Qualification slots; only the second
Edition's Main is delayed. Historic single-Edition and same-week pair scopes
have not been widened or reinterpreted. This remains an isolated parentless
Gen II CLI/HTTP creation path, not a new default profile, an external import,
or an acceptance claim for FAX, ATP or cross-season playing windows.

Each Edition receives its own Saved approval for seven actual professionals
in the exact common week. The second may not reuse an entrant or approval
base; the Run may not leave its review week with only one signed approval.
The existing GlobalSlot scheduler freezes both Q authorities together and
continues to require their actual winner records. After the ordinary Main
closes, its authority can compact while the other Edition still needs the
original Q slots. The cold reader therefore selects which *authority* to
project, but never edits or splits the authenticated slot or matches; a
mixed slot without the exact reviewed sources is still refused. Mixed
history stays serial, as existing week partitions cannot reconstruct a
cross-week feeder.

Run the real local fixture:

```bash
PYTHONPATH=src:. python -m pytest -q tests/api/test_gen2_native_qmain_mixed.py
PYTHONPATH=src:. python -m pytest -q tests/experiment_gen2/test_native_qmain_inputs.py
```

The HTTP journey clones one Saved W4 checkpoint into two disposable SQLite
files. One arm runs whole slots, the other reverses the order of every
match within each slot. Each plays six actual matches per Edition. It
asserts ordinary W5 and deferred W6 publication, records the actual Q winner
as a Main entrant, verifies W5 with the ordinary authority compacted and
a still-open cross-week peer, and cold-opens W6 after both have compacted.
Full match record hashes and pre-slot fingerprints, exact ranking results,
and independent replay from origin are checked across both arms; the
unchanged source copy is reopened as a control.

## Bounded six-Edition campaign

The independent scope `native_qmain_mixed_campaign.v1` admits exactly
three pairs of that same shape in the first W52 season. It uses a single
Run, requires separate Saved approvals inside each window, and checks that
both Editions have finished before the next pair review week. Fields may
reuse eligible professionals in later, non-overlapping windows; simultaneous
players within a pair remain disjoint. The opening manifest records all
six Edition fingerprints grouped by review week. On a cold open, already
compacted Editions must still authenticate their exact approvals and source
bindings. A missing earlier Edition cannot silently disappear from the Run.

```bash
PYTHONPATH=src:. python -m pytest -q tests/api/test_gen2_native_qmain_mixed_campaign.py
```

The generated 32-player fixture shares Q in W4, W20, and W51, then plays
each deferred Main one week later for 36 real MatchEngine matches. The
last Main closes in W52 and first counts at the actual S2 W1 Season
Transition. On restart, completed-season history and all 36 match records
remain available; W5/W6 expiry removes only the appropriate earliest point
rows. A child executes an authenticated Restore back to the S2 W1 snapshot
without moving the source pointer. Both paths have 87 anchor-free replay
commands. This is cross-season **publication and expiry** evidence, not
approval of a Qualification played in one season with its Main in the
next, a generic unlimited scheduler/calendar, or a full ATP or FAX season.

## Existing 8/4/2 ordinary geometry sharing a slot with Qualification

The separate Category scope `native_qmain_mixed_geometry_pair.v1` composes
one previously supported ordinary 8-Main/4-Q/2-qualifier Edition with one
cross-week 4-Main/4-Q/1-qualifier Edition. In the shared week, ordinary
Qualification and the cross-week first Q round use the same physical slot.
The ordinary quarterfinals and the cross-week Q final then share the next
admitted slot. Existing main seeds, ranking points, and feeder/approval
contracts remain in force; the earlier same-geometry scopes keep their
original admission rules. No other overlap or geometry is admitted.

```bash
PYTHONPATH=src:. python -m pytest -q tests/api/test_gen2_native_qmain_mixed.py -k distinct_geometry
```

The HTTP fixture uses separately reviewed fields of 10 and 7 eligible
players and produces 9 ordinary and 6 cross-week matches, with actual Q
winners filling every qualification-fed Main place. W5 publishes only the
ordinary Edition; after restart, the other Main plays and first publishes
in W6. The test verifies both cold Saved views, four ordinary quarterfinal
point awards, 15 complete Match records, identical original pre-slot
checkpoints for each shared slot, and full 15-command replay without an
anchor.
