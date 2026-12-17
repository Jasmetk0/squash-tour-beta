# Linux synthetic reviewed campaign: preserved execution across an interruption

The 128-player scenario uses the generated reviewed W52 package and the
runtime from the Phase 10G baseline `3bc66af296b79bb0141fef7606f760d7317a70dc`.
The first season played eight distinct editions and 79 real matches. The
first new process after that season independently reopened S2 W1 with 87
active named edition contributions and 75 authenticated revisions.
The committed SQLite occupied 19,243,008 bytes. The latest whole-window
application proof before interruption was S2 W4, 91 matches, 83 revisions.

The execution job ended during the next cross-week sample. The external
supervisor's last sample at 253.3 seconds contains no process exit event,
so no simulator crash cause or OOM claim follows. Across the 1,005 captured
samples its maximum tree RSS was 802,564 KiB, peak WAL 7,440,752 bytes,
and minimum observed available host memory 3,433,568 KiB. No readable
cgroup memory counters were exposed. These measurements do not measure
the later continuation.

A disposable byte-for-byte staging copy preserved the original main, WAL and
SHM; the original was not connected to or mutated. A SQLite backup from the
staging copy replayed existing durable WAL records. On the backup an actual
new Gen II process recovered two existing Working Draft commands in S2 W12.
The Saved head remained `gen2-saved-ae35c8c8db0f410696e3149d43785f17`, paired
with root `5ec617b88da1f56cfa506ee2dd4543f6120edb58fe45e32014bf47800ddd0e3f`,
and next slot 3. No synthetic repair or direct mutation of signed rows
occurred. Curated code used the standard Admin HTTP GET, Preview, Execute
and Save flow with normal deadlines; Save of the recovered drafts created
`gen2-saved-476b8499961f4954ab33cb1ee119a834`. The two journaled slot
commands were not replayed by the operator.

The local harness understated the W13 Main count (two, instead of the real
three for four entrants). Its assertion fired *after* normal Execute
journaled all three. No generated matches were re-executed: the next
process recovered those already committed commands, saved and confirmed
the actual edition. The resumed W12/W13 window then had 103 real cumulative
matches and 99 revisions, with no pending Working Draft. SQLite measured
24,662,016 bytes and checked successfully.

The same resumed Run then reached S2 W28 with 118 played games and S2 W52
with 158 in total, without replacing an earlier Saved revision. The S2 W52
checkpoint is `gen2-saved-ac504cac860440d798847a4cb1f1a8bf`, root
`bf231d9c9ac2ebbb7cb9be1166d5ce6e0156aefe75e72ebedc53f81768793b95`,
149 Saved revisions and 38,936,576 SQLite bytes. This checkpoint is not
yet a third played year or an independent full-history replay.

## Three complete played seasons and exact cold continuity

The actual generated sports path finished **three W52 seasons**, 24 signed
editions and **237 unique real matches** (79 per season). No edition crossed
a season boundary: the cross-week qualifications and Main draws remained
within their season. Each fresh process reopened the exact authenticated
boundary and reproduced sporting state and the correct year-specific ranking.
At S4 W1 all contributions from the first two seasons had expired; 87
current season contributions remained, including the actual final
week's draw results.

| Clean boundary | Played matches so far | Saved revisions | SQLite bytes |
|---|---:|---:|---:|
| S2 W1 | 79 | 75 | 19,243,008 |
| S3 W1 after recovery | 158 | 150 | 39,206,912 |
| S4 W1 | 237 | 224 | 59,383,808 |

The final head was `gen2-saved-999d766ac1bb42f287c705f45baf63a1`, root
`182bc7493e8d1372151203acb3cbf60c349472675b6967232187beb1a12b88c1`;
SQLite SHA-256 `b8c4c053b7f9efcfd7ccb699992b983a09d4ee3ecb258b6fa5eb11b583e71ec4`.
The original pre-recovery SQLite, WAL and SHM were individually rehashed
unchanged. A distinct read-only SQLite copy of the clean S4 boundary
passed quick_check and found that all 93 revision IDs, roots and raw
header SHA-256 values from the WAL-aware original checkpoint were
identical, in order (aggregate
`937d5ce7bacac969278bb85933b3cb2b2c866698fdc6acc16d7facc06d7cde25`).
The preserved original draft had two journal commands, both applied
through the standard Save, and the final career had no draft rows.

During the initial uninterrupted observation before the execution job
ended, S1 W52 Saved → S2 W1 published and cold-verified took 50.363 s;
the equivalent end-of-season interval on the recovery copy was 75.765 s
at S2 and 89.489 s at S3. These intervals include normal annual transition
and verification as well as fresh processes and varying host activity;
they are not pure restart or isolated history-CPU benchmarks.

## Full independent replay

An independent process replayed **270 exact commands across 223 successor
revisions** from the original parentless revision, with no anchor. The
final Saved head and SQLite checksum stayed identical. The audit and final
read-only checks took 131.311 s after S4 W1 was cold verified. Full machine
receipts: [128-player recovery and three seasons](evidence/gen2-phase10h-128-three-season-recovery-20261217.json).
