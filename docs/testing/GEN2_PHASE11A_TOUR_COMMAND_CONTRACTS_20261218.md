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

## Phase 12 exact integration cut

Staged over the exact #2269 head `958775f6e8b420e437a570ceda7aa2d2c7b5b88e`, runtime and contract test changes at `8d5ddc539b69b2b9d34e3f856f461c81b8d9e576`. Independently checked on the isolated verification branch/head `76f1cfc08fcc066cae6cdd3e2cc17d887ab1bbd1` with the locked Fast CI dependencies: [run 50371753640](https://github.com/Jasmetk0/squash-tour-beta/actions/runs/50371753640), **40 passed in 2.13 s**, covering canonical command/confirmation and blocked persistence imports, native empty ledger opening/authority, W3 stock completion and publication boundary checks. No full sporting season rerun, no merge, no claim of stock writer removal. This is separate from the timing refinement cut on the same #2269 base. Integrate both reviewed changes only once #2269 is eligible; do not promote the verification-only workflows.
