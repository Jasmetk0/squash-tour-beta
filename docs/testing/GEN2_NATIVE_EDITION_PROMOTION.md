# Phase 10F native Edition Draft -> Scheduled acceptance

The pilot is opt-in and limited to the exact two reviewed, already frozen
same-week Ranked W52 synthetic profiles in managed Gen II: Main 8 / Q 4 /
2 qualifiers and Main 4 / Q 4 / 1 qualifier. It neither imports nor
writes any Package, changes an existing source, nor requests historical
approval. The original source and version fingerprints remain in the native
opening. Review rejects a missing, incomplete, un-Saved, mismatched or
out-of-date Draft, or an already-used Edition identity. Optional unknown
payouts stay unknown; this bounded source does not accept invented payouts.

1. An internal Draft can borrow the **reserved exact source identity** only
   by explicitly selecting its distinct owned Package ID. It is still
   editable, invisible to player Entry and nonexistent in Tour before
   promotion. No ordinary favourite/entry choice changes because of it.
2. Submit `create-edition` with `native_edition_draft_promotion.v1` through
   the existing Preview, confirm and Save ledger. Preview binds the exact
   Draft digest, native source fingerprint, Saved HEAD, sporting projection
   and Tour authority. Save installs one planned authority in the existing
   Tour, no entries, results or Draw. The exact private Draft remains in
   authenticated history; its review cannot be edited on that branch.
3. The ordinary W3 Week Transition publishes this same Edition ID in its
   existing public World Event. Private Schedule is not a public event.
   No early Entry, generic Main-only Draw or sporting execution is allowed.
4. The existing native Q/Main Entry/Draw command can bind this same identity
   only at clean Saved W4, after the actual W3 announcement and a full week.
   It consumes the frozen Package and current actual professionals; no second
   sporting authority or prize/point defaults are produced. Subsequent
   slots, confirmations and rankings remain existing checked paths.
5. The ordinary no-Draft synthetic path and previous Saved bytes are
   unchanged. A future general all-geometry, historical Package, arbitrary
   Calendar or cross-week promotion needs separate acceptance and approval.

Local validation (locked CPython, synthetic temporary SQLite):

```sh
PYTHONPATH=src:. python -m pytest -q \
  tests/api/test_gen2_edition_promotion.py \
  tests/api/test_gen2_edition_drafts.py \
  tests/domain/tournaments/test_edition_draft.py
```

These HTTP/SQLite and independent replay checks do not prove ordinary public
Viewer rollout, player AI UI or FAX/ATP, and are not release approval. The
existing Week Transition is the tested announcement authority.
