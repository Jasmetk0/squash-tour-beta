# Tighter closing of played weeks (`g2.l5.closing.v2`), experiment of 30 December 2026

Off by default. `SQUASH_GEN2_CLOSING=v2` is read once, when a career is created
natively. The rule is stored in the Saved summary and every later Save, Restore,
Fork and Replay follows it. Existing careers, migrated careers and FAX setup
frames keep `g2.l5.closing.v1`.

## Why

Under v1 an Edition never lies partly in the archive and partly in the open
window. Cross-week Editions overlap, so one open Edition holds the finished one
it shares a week with, that one holds the one before, and so on. In S2 W18 of
the FAX reference season the window begins in W08 and has 1,313 MB, while the
Editions still being played need 281 MB from W16. `python -m
tools.gen2_phase2.closing_window CAREER.sqlite` lists every week.

Under v2 the window begins with the first week which an Edition that is not
closed yet needs. A closed Edition may then have its first slots in the archive
and its last ones in the window. Its readers join both parts.

## Rules that are checked

* `closing_rule.check_window` runs on every load. Under v1 a window that begins
  inside any Edition is refused, which `buuk` did not check at load. Under v2
  only an Edition in the closed directory may begin before the window.
* A closed policy which does not fit the summary is refused as before.
* An Edition found incomplete is never shown. It is joined, or the read fails.

## Same sport

Two careers of the same seed, v1 and v2, 628 Saved steps to the end of the second
season with Finals: 5,258 matches with every rally, 76 Editions, all rankings,
transitions, receipts, lifecycle and Health states were compared. Nothing but
fingerprints differs (`python -m tools.gen2_phase2.sport_compare A B REVISION`).

Fingerprints do differ from the first Draw on. A Draw records the content root of
the revision it was drawn from, and that root covers the name of the rule. A v2
career is therefore another career than the v1 one and can never be switched.

## Not done

* The sport history of a Saved position (`gen2_managed_history.py`, owned by #2484)
  needs a two-line fix before it can show a split Edition. The tested patch is in #2476.
* Portable export and import of a v2 career, Windows, and the managed FAX
  profile, whose creation goes through a setup frame, were not run.
