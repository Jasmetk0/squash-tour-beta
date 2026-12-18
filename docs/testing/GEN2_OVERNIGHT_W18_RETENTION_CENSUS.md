# Read-only warm retention investigation (02:26 Prague)

An exact, generated S2 W18 snapshot (235 successful Saved revisions, signed
source SHA `59b25b9a1ad0c119b66e05d92e8624ec72363261afbe94f1de36f63618fe1c61`)
was opened in one normal native Admin lifespan on a temporary clone. A
normal full GET then ran and its response was released. Both original and
copy matched the source after shutdown; no Preview/Execute/Save took place.

| Sample | Process RSS KiB | GC frozen objects |
|---|---:|---:|
| Before lifespan | 132,192 | 0 |
| Ready (60.93 s) | 2,799,332 | 2,740,571 |
| Full GET released (21,434,199 bytes, 7.50 s) | 2,843,212 | 2,766,902 |
| After lifespan shutdown and direct local references dropped | 2,843,180 | 0 |

At readiness the typed checkpoint window and incremental fingerprint each
referenced 126 events. There was one typed and one JSON-mode state in
each lifecycle/Health window. Selected retained match encodings, digest
text, pending blobs, and closed Edition projection JSON were empty even
after GET; these were **not** the measured bottleneck on this checkpoint.
This is a bounded shallow census, not a deep heap profile or proof of how
much is allocator high-water versus wider object sharing: the closing
sample does not assert that all app/cycle references vanished. No GC,
allocator or app default changes.

The first startup attempt without native runtime configuration failed
before serving. The usable run set the same internal profile as the native
CLI (`G2_L5/G2_INCR/G2_SHARE/G2_K27/G2_SERIAL_RESULT_BYTES=1`);
the diagnostic entry point now configures that internal profile itself.
Raw exact observations: `GEN2_OVERNIGHT_W18_RETENTION_CENSUS.jsonl`.
