# Segmented live v13 sporting checkpoint — prototype v1 (30 November 2026)

Task: [#1951](https://github.com/Jasmetk0/squash-tour-beta/issues/1951). Opt-in
prototype and measurement. Default production behaviour is unchanged; production
enablement is left to review. Nothing here sets a performance threshold.

## Result in one paragraph

RESULT_PARAGRAPH

## Step 1 — what actually grows and changes

### Shape of the real W15 checkpoint

`after-W15.sqlite` (#1936, SHA-256 `3f443dd3…593a304`, manifest match,
`quick_check` ok, Run `run` / Branch `branch`, HEAD
`saved-revision-93c68a95…`, 95 revisions, 1,040 players): one
203,638,374-character row `{"schema_version","run_id","branch_id","competition_root","events"}`.

| part | count | characters |
|---|---:|---:|
| `competition_root` (`calendar_sporting_checkpoint.v3`; 1.83 MB of it is `players`) | 1 | 1,853,942 |
| `calendar_global_slot.v1` events | 28 | 96,995,337 (2.74–3.53 MB each) |
| `calendar_native_sporting_week.v1` events | 14 | 104,788,513 (≈7.5 MB each) |

### Prefix stability on real history

`parts after-W12.sqlite after-W15.sqlite` (W12 SHA `08442ef0…c4dde9ee`, 76
revisions): over 3 weeks (6 global slots, 3 Week Transitions) the root and all
33 earlier events are **byte-identical**; 9 events (41.7 MB) were appended,
none changed or removed. 79.5 % of the W15 text already existed at W12.

STEP1_W16_TABLE

Where `events` is not a prefix (checked against the code, not only data):

- `next-match` replaces the last, partial `GlobalSlot` of the same week/number
  (`accept_slot`): the last event changes, the prefix before it stays. The
  prototype rewrites only that suffix (`path=suffix`).
- Restore installs the target Saved value. Its JSON text has Saved key order
  (mapping keys sorted), so it is written completely (both layouts), with the
  restored Branch's layout kept.
- `upgrade`/`competition_checkpoint` (v3/v11/v12 → v13) changes the root or
  schema: full path. Older schemas are never segmented.
- Every other v13 writer (`next-slot`, Week/Season Transition, follow-up
  knockout, closure, group tie/withdrawal) builds `model_copy(events=…+new)`
  from the authenticated previous value; the common prefix is checked by
  identity, then value equality, never assumed.

### Where the time goes for the whole checkpoint (W15, Python 3.11.18)

Measured in one process on the real row (`scripts/…` commands below):

| operation on the 203.6 MB checkpoint | wall s |
|---|---:|
| SQLite read of the row | 0.23 |
| SHA-256 of the text | 0.26 |
| `json.loads` | 7.2 |
| strict decode `parse_checkpoint_json` | 20.0 |
| **`model_dump_json()` of the whole model** | **12.2–12.7** |
| `model_dump_json()` of root + every event separately (same bytes) | 0.7–0.8 |
| composing those parts into the identical text | 0.34 |
| `model_dump(mode="json")` + `canonical_hash` | 6.7 + 2.5 |
| dump + strict parse of the last event only | 0.02 + 0.13 |

The whole-model dump is dominated by pydantic's outer smart-union serializer
(`serialize_as_any=True` takes 1.1 s; parts 0.7 s). The composed text is
**byte-identical** to the stored row and to `model_dump_json()` (checked on the
real W15 row). Before this prototype every global slot paid that 12 s dump
twice: once in `replace_checkpoint` and once in the appended-slot proof
(`_appended_event(cp_pre.model_dump_json(), …)`); Week Transition once in
`replace_checkpoint`. Each also rewrote the whole row (≈ 212 MB WAL with
`secure_delete=FAST`, ≈ 410 MB without, #1950).

The live decode cache (`MAX_LIVE_COMPONENT_BYTES` = 64 MB) never retains this
203 MB checkpoint, so each read of a dirty (unsaved) live state decodes it
completely (≈ 20 s). The prototype does not change that (see next bottleneck).

## Step 2 — the prototype

### Chosen variant and the alternative

Variant: stable base (the root) + ordered immutable event segments + small live
header, **reconstructing the byte-identical monolithic text on read**.

Alternative considered: keep one row but store it compressed (or as a JSON
patch log on the monolithic row). Step 1 rules it out: the growing cost is the
whole-model encode (12 s) and the rewrite of all bytes, not their size on disk;
compression adds CPU on both sides and still rebuilds and rewrites the whole
value per command. A normalized per-field schema was rejected because it would
change the decode, fingerprint and proof code paths that the current Save,
Inspect and Full Simulation trust.

### Storage format (additive)

- New table `calendar_player_sporting_checkpoint_segments`
  `(run_id, branch_id, ordinal) PK, kind, char_length, sha256, payload_json`.
  Ordinal 0 is the root (`kind=root`), 1..n the events (`kind=event`), each the
  exact `model_dump_json()` text of that part.
- The existing row keeps its `fingerprint` (the unchanged canonical hash of the
  logical checkpoint). Its `payload_json` becomes a 424-byte header:
  `storage_schema_version`, `checkpoint_schema_version`, `run_id`, `branch_id`,
  the exact head text, `segment_count`, `char_length` and `chain_sha256`
  = SHA-256 chain over (storage schema, owner, head, every ordinal + segment digest).
- `create_all` adds the empty table to existing databases; existing rows and
  their reads are untouched.

### Read (every read, also in a fresh process)

One SELECT of the header and one ordered SELECT of the segments. Every segment
is re-hashed and its length checked; ordinals must be exactly 0..n-1 with the
right kinds; the recomputed chain must equal the header (order, completeness,
owner, declared digests); the total length must match. Then the exact
monolithic text is reconstructed and handed to the unchanged strict decoder,
owner/hash checks and decode caches. Orphan segments next to a monolithic row
(or without a row) are rejected. Missing, extra, reordered, re-hashed,
corrupted or foreign segments fail closed.

### Write (same transaction as every other live write)

`replace_checkpoint` reads the actual row once (CAS against the authenticated
previous value, unchanged). If the stored layout has exactly 1 + len(previous
events) segments and the root is the same, it keeps the longest equal prefix,
deletes any segments after it, inserts only the new event texts, then updates
the header and fingerprint, all in the caller's `BEGIN IMMEDIATE` transaction.
Otherwise it rewrites all segments (full path). Before the header is updated
there is a test seam; a failure there rolls the whole transaction back.

The appended-slot proof (`calendar_tour_appended_slot_verification`) accounts
for the writer's segment rows in its exact row-change count and, for a
segmented row only, composes the authenticated prefix text from its parts
instead of the 12 s whole-model dump. The proof itself is unchanged: the fresh
stored text must equal that prefix plus exactly one strictly decoded event.

### Modes and the way back

`BETA_ENGINE_LIVE_CHECKPOINT_STORAGE`, read at every write:

| value | effect |
|---|---|
| unset / `keep` (default) | keep the row's stored layout; every existing database stays monolithic exactly as before |
| `segmented` | write exact v13 checkpoints segmented; a monolithic row converts on its next write |
| `monolithic` | write monolithic and delete the segments (the tested way back) |

Switching the variable off after an incremental write keeps the segmented row
and its current state (never an older monolithic value). A binary without this
change reads the header as a checkpoint and fails closed (strict validation
error), never with stale data. Working copies can also be converted offline
(`profile_checkpoint_segments_ab.py convert`), which verifies that the
reconstructed text equals the original byte for byte.

### Direct readers and writers of `calendar_player_sporting_checkpoints`

| path | function | segmented handling | reached in verification |
|---|---|---|---|
| load (Inspect, Execute context, Save capture, Opening/Continuation/Week services, Admin authoritative router) | `load_checkpoint` | header → verified reconstruction | HTTP A/B (Inspect, slot, transition, Save), API tests |
| Save read / capture | `read_checkpoint_for_save`, `_checkpoint_for_capture` → `_read_checkpoint_columns` | verified reconstruction | HTTP A/B Saves, retry, API tests |
| appended next-slot proof | `_fresh_rows` → `_read_checkpoint_columns` | reconstruction + segment change accounting | HTTP A/B slots, API tests |
| every live write (slot, next-match, transition, knockout, closure, groups, upgrade) | `replace_checkpoint` | append / suffix / full | HTTP A/B, API tests |
| new row (opening knockout, restore) | `put_checkpoint` | layout per mode / restored layout | restore test |
| Restore | `restore_checkpoint` → `delete_live_checkpoint` + `put_checkpoint` | deletes row + segments; keeps layout | `test_restore_and_fork…`, existing restore tests |
| Full Simulation progress | `read_native_task_progress` | verified reconstruction | existing Full Simulation test in segmented run |
| existence guards | `run_calendar_read_authority`, `calendar_standalone_match_service` | row-only, unchanged | — |
| restore coverage | `saved_revision_restore_coverage` | segment model listed with the component | — |
| archive identity reservation | `run_branch_archive` (`Base.metadata`) | new table has `run_id`, included automatically | — |
| native forks | own `native_fork_runtime_state` tables | source segments never written | `test_restore_and_fork…` |
| Saved v1/v2, archives, Full Simulation Saved paths | Saved payload only | unchanged format | Saved history equality in A/B |

## Step 3 — evidence

STEP3_RESULTS

## Reproduction

REPRODUCTION
