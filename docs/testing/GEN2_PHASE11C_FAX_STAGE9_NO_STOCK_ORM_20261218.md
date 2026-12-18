# Phase 11C: verify a reviewed native FAX Stage 9 without stock persistence

Scope: zero-game generated Stage 9 only. The strict setup replay can rederive
the owned opening frame without importing SQLAlchemy or
`beta_engine.infrastructure.db`. The same opening value is reused by custom
Tour creation. Only a mirror-free, unevolved first-week frame (no slots,
events, Editions, receipts or transitions, exactly one health/lifecycle and
ranking state) can use the encoding-only scope. The scope preserves the
existing lock, encoding mode and private replay memo. Other writers and all
sporting commands retain their existing patches and validation.

On the exact closed Phase 11C generated frame, the fresh guarded replay
verified all nine setup revisions with no anchor in 41.673 s wall. The
reviewed frame was unchanged, 5,361,664 B, and the rederived root was
`15c00a3c4671c40330e272b72fd65d4ab2ba5c2cfe35dbb9b59ee5e9404cfbe4`.
This is an isolated generated career, not the original physical FAX
artifact, a historical source or a runtime speed benchmark. The fixture
DB is deliberately not checked in.

Reproduce from the repo root, on a fresh output directory and a sealed copy:

```bash
PYTHONPATH=src:. python -m tools.probe_gen2_fax_frame_without_orm build NEW_DIRECTORY --source-only
PYTHONPATH=src:. python -m tools.probe_gen2_fax_frame_without_orm replay \
  --mode four-setup --db SEALED_GENERATED_L5_FILE --sha256 APPROVED_FILE_SHA256 \
  --run EXACT_RUN --branch EXACT_BRANCH --revision EXACT_FRAME --root EXACT_FRAME_ROOT \
  --activation-sources APPROVED_WORLD_SHA256 APPROVED_CALENDAR_SHA256
```

Measured input SHA-256 `09c0120b7fb76ceadb1bcc48216d299604e6fc403fb4c393b7b4d697d445571c`;
World `e21077edc830ae636256f941e85495193d8065b7998c452625a5ce273df8418c`;
Calendar `5e1a3a1d5d875c0875f83fafb01f024be3c88bdc3034128c29490f6fac2e1c94`.
No production default or schema changes; no new Entry, Draw, pilot activation,
ordinary front end, historical schedule or post-Stage9 ORM-free claim.

## Independent fresh build, also with imports blocked

The full `build NEW_DIRECTORY` invocation (without `--source-only`) freshly
wrote all nine signed setup revisions for 1,000 generated players. It used
exact committed regular config files (the template validator correctly
refuses symlinked configuration). Output 5,361,664 B and SHA-256
`09c0120b7fb76ceadb1bcc48216d299604e6fc403fb4c393b7b4d697d445571c`,
byte-identical to the sealed earlier baseline, with the same exact Stage 9
head and root. No Draft; quick integrity and foreign-key checks passed.
Observed wall 345.497 s; not a controlled performance comparison. This builds
an inert test opening only, not a released creating/playing workflow.
