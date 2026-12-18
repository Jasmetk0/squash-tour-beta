# Phase 11A: Signed FAX Draw preparation no longer imports the stock playback module

Reviewed Q/Main slots now come from the same pure round policy for the stock
opening and the native Saved Draw selectors. The former opening_schedule
import still returns the same function. The strict Saved Package decoder
is used directly in the prestart verifier and the native opening reader.
Signed replay does not pre-load the live feeder; it is loaded only if the
caller needs to resolve a source using the stock Saved repository.

- Runtime `1aff967bb015d00cb214b54cbf0f444ececd6ff2`, based on command-contract candidate
  `64099d19ac71cc1e47820378f6bd20224db308b4`.
- **26** scoped tests passed (including W1 Entry/Save/cold replay),
  and **3** adoption cases passed with real HTTP fixture setup and persisted
  state checked unchanged: valid earlier entry and two rejected invalid
  participation cases. The final focused selector/import set passed **19**
  overlapping tests on the final source; those are not 19 additional cases.
- A clean subprocess blocked stock opening playback, live feeder, SQLAlchemy
  and DB modules while exercising missing package and foreign replay source
  rejection. Tests pin existing slots and reject overlap.
- This is dependency removal at the signed input boundary only.
  No new Draw methods, tournament rules, RNG behavior, normal Admin cutover,
  whole reference FAX run or Windows/hosted acceptance.

Review independently after the command-contract cut; do not treat this
branch as an instruction to merge the full experimental FAX pilot.
