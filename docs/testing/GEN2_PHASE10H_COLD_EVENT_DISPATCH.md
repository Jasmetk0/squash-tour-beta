# Cold native checkpoint decoding: skip only redundant parsing

The pre-change loader fully decoded each authenticated JSON event to a Python
container merely to choose the Pydantic discriminator, then strictly decoded
the entire JSON again. The candidate uses the first canonical key as a hint
and still runs the exact strict concrete model and requires an explicit
matching schema tag. Noncanonical order, invalid hinted body, and unconfirmed
schema use the exact previous dispatcher and validation path. Blob digest,
manifest, closed-window and checkpoint owner and integrity checks are
unchanged. No format, migration, RNG or default engine mode changes.

Linux on generated 128-player 40-match W52 snapshots, independent cold ABBA
processes with an immutable SQLite and exact view/model hashes:

| Fixture and window | Python original | Strict hinted decoder |
| --- | ---: | ---: |
| W4 after six completed slots, seven live events | 9.809 s median wall | 8.463 s (-13.7%) |
| W5 after confirmation/transition, one live event | 2.189 s median wall | 2.112 s (overlap/no clear effect) |

W4 matching CPU median 9.790→8.441 s; process HWM similar (~387 MiB).
Both W4 trials of the candidate were faster than both reference trials.
Authentic root/checkpoint, reconstructed event models and saved SQLite bytes
were identical in every leg. Low-population/no-slot states are not expected
to benefit. This is the runtime's cold semantic head-load segment including
strict load, not HTTP end-to-end status or a prediction for reference FAX.

New targeted cases cover explicit or missing/malformed version, valid
noncanonical member order, invalid shape, and a hint that yields to a
different real discriminator. Original match membership controls also
passed (50 focused tests combined). The candidate independently replayed
the unchanged W4 store from its opening Saved root; all 11 commands and
11 successor revisions matched, with no anchor and no database byte changes.
[Raw ABBA evidence](evidence/gen2-cold-event-discriminator-20261217.json).
Reproduce on a separately frozen generated copy using
`python -m tools.gen2_controlled_bench.cold_event_discriminator DB`
and `--hint` in ABBA. The process opens the same DB read-only/immutable and
the comparator must require equal SQLite SHA, Saved root, view, event count
and full window-model hash. The benchmark driver does not run ordinary
HTTP, doesn't use any original user database, and does not run a hosted job.
