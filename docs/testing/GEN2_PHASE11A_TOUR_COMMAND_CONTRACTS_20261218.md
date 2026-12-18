# Phase 11A: Native command contracts without the legacy writer import

`CalendarTourCommand` and `CalendarTourCommit` now live in a persistence-free
application contract; the old service still exports the identical class objects
for compatibility. Fourteen command-only native consumers no longer import the
SQLAlchemy-backed service just to parse a command. Places that actually need a
stock writer still do. This is not a removal of the stock simulation writer.

- Runtime `d0b7825313ec766548e21c40261b878dad626ad0`, reviewed against
  `329f32555b3fd1fa25104e54d29962427c316a82`. Select as a separate review cut;
  it is not applied to #2262.
- Identical original and candidate model AST, canonical JSON-schema digests,
  serialized command digest and explicit confirmation behavior. Cold contract
  import passed with the legacy tour service, SQLAlchemy and DB modules blocked.
- **61 passed** on Linux CPython 3.11.18 in **82.22 s**: scoped contract/FAX
  and CLI guards, real managed HTTP fork with separate saved continuations,
  and native readiness through the stock writer. Existing SQLAlchemy
  deprecation warnings remain. No long FAX simulation repeated on this cut.
- No changes to data encoding, authentication, RNG, Admin endpoints,
  frontend, Viewer, CI or approved policies. No end-to-end speed claim.
