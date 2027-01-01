# U2 native block encoder

This is a laboratory filter for a verified, borrowed block. The caller owns framing,
stock comparison, byte checks, inventory, resource limits and publication. A literal
member here still needs the block length and frame metadata. It is not a fallback
to the original stock envelope.

## ABI

```c
uint32_t u2_encoder_abi(void);  /* 0x55324501 */
int u2_encode(const unsigned char *src, size_t n,
              unsigned char *dst, size_t cap, size_t *used, unsigned strategy);
int u2_encode_profile(const unsigned char *src, size_t n,
                      unsigned char *dst, size_t cap, size_t *used, unsigned strategy,
                      uint64_t *counters, size_t count);
```

All pointers must be non-null, valid and disjoint, including a non-null input
for n = 0. Supply actual capacities. No borrowed pointers survive the call.
Use n <= 4 MiB and cap >= n + floor(n/1024) + 32 for the U member limit.
Smaller capacities can succeed if the winner fits. Larger reusable buffers
are accepted. On success, the first `*used` bytes of dst are one complete zlib
member. Ignore dst on error. A writable used argument is zeroed on error.

| Code | Meaning |
| --- | --- |
| 0 | success |
| 1 | missing pointer, invalid profile count or unknown strategy |
| 2 | oversize input |
| 3 | layout invariant or unexpected internal failure |
| 4 | zlib error |
| 5 | allocation failure |
| 6 | insufficient destination space |

## Algorithms

The lexical rules and tie order follow [U](../../phase2_u_lossless_footprint/variants.py)
at `5dfa8ff8b2110d96994c2e48b497f939a05f2aa2`. Keys include both quotes and
the colon. Keep the 255 most frequent recurring keys across all non-overlapping
`_FIELD` matches, breaking ties by earliest match, then sort by reversed bytes.
The first key ending in `_hash":` reserves the channel shared by all such keys.
Each selected match contributes FF and a zero-based key index to the mask,
plus its exact lexical value and NUL to its channel. All other bytes remain
in the mask. Skip transformation on FF, no selected keys or an inflated
payload at least as large as the input. All strategies use zlib level 6.

| Strategy | Decision before framing |
| --- | --- |
| 0 | UC4. Compress full separation whenever eligible, otherwise literal. |
| 1 | Try literal and eligible full separation. Keep the shorter member. |
| 2 | Also try a subset that leaves marginal fields inline. |

For strategy 2, filter the already ranked top 255. Move a field into a
stream only if `count * (key_length - 3) > key_length + 5`. Each occurrence
replaces a key with two mask bytes and one extra value delimiter. Dictionary
storage costs one length byte and the key. Charge four bytes for a channel
length even when sharing the hash stream. This per-field calculation screens
candidates before compression. The final choice counts actual compressed bytes
including dictionary, mask, length headers and stream data. Ties prefer literal,
then full, then pruned. Identical subsets need no additional trial. All choices
use the UC4 member grammar. Equal zlib implementations are a precondition for
reproducible compressed bytes across builds.

## Resource model

The first scan counts matches, first offsets and terminated stream lengths.
Key views borrow the original bytes. A 1,024-entry direct cache accelerates
repeats and an ordered map resolves misses using exact bytes. Hash collisions
cannot change the result. A fixed-size heap selects fields. Computed lengths
give one contiguous payload, smaller than the block, filled directly by a
second scan with checked writes into disjoint regions. A pruned trial can add
one more scan and reuses the payload vector. The first successful compression
writes to the caller. Subsequent attempts have a reusable trial buffer
limited to the best member length so far. Maximum three zlib calls per block.

For m matches and d distinct matched keys, the scan and selection take
O(n + m log(d + 1) + d log 255) work before zlib, with fixed token length
bounds. At least six bytes are required per match including the delimiter.
Hence d <= m <= 699,050 at 4 MiB. Map storage scales with d, a potential
cost on high-cardinality inputs. No token tree, per-match offset vector or
per-value strings survive the scan. Native allocation overhead, vector
capacity, zlib workspace, caller buffers, bindings and SQLite still contribute
to total RSS. This is a block bound, not a measured process peak.

## Diagnostics

Use a separate diagnostic process with `u2_encode_profile`. Supply exactly
eight uint64 slots and count 8. The non-profiled call does no clock reads.

| Index | Per-call output on success |
| --- | --- |
| 0 | scan wall ns, including FF check and table construction |
| 1 | field selection and pruning wall ns |
| 2 | separation wall ns, including layout, rescans and materialization |
| 3 | compression wall ns, including trial buffer and winner copy |
| 4 | matched occurrences, zero when FF skips the scan |
| 5 | distinct matched keys |
| 6 | zlib trials attempted, including those stopped at the best length |
| 7 | winner 0 literal, 1 full, 2 pruned |

The intervals include clock and instrumentation costs. They exclude final
destruction, FFI and framing. Measure end-to-end wall and CPU separately.
From the U2 directory, with a trusted library built as in the main README,
run `U2_LIBRARY=/absolute/path/to/build.so python encoder/test_profile.py -v`.
The tests compare instrumented output to the normal path, check counter
bounds, and exercise the three trial policies. Without a library they skip.
