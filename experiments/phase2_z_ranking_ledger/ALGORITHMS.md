# Two exact Python candidates

The reference is [I1 calendar_official.py](https://github.com/Jasmetk0/squash-tour-beta/blob/836e2281ea38ac667b2d9be35febacff4c8d0d9d/src/beta_engine/domain/rankings/calendar_official.py).
Both experiments take the same resolved records. Neither authenticates real-world sources,
publishes a ranking or implements Replay. Run from the isolated environment in [README](README.md).

## A · one index per invocation

[batch.py](batch.py) separates four costs.

1. `prepare(**kwargs)` revalidates the preceding snapshot through the I1 JSON loader,
   including its original calendar horizon. It checks player IDs, tokens, entries,
   Edition/player uniqueness, result ownership, publication dates and zeros in stock
   precedence. It computes completion ordinals once for selection. Active result
   indices are grouped into player segments in a single pass after identity checks.
   Dense Edition IDs follow Python's sorted strings. Records stay in their original tuples.
2. `select(p, strategy="sort")` selects the best results per eligible player after
   applying the active zeros. `"heap"` asks Python's `nsmallest` for exactly the same
   lexicographic keys. That function can dispatch to `min` or full sort for K=1 or
   K at least the segment length. `"auto"` is an experimental 32× segment-to-K
   threshold, disabled by default. Measure it on each distribution. Every candidate
   uses the complete stock order of total, padded score profile, padded recency
   profile (empty at total zero), previous position, and token. Negative keys and
   sums use Python integers. The result is a list of player index, points, and
   ordered result indices. It is an intermediate value, never a published ranking.
3. `fingerprint(p)` uses the full history supplied to this function, including
   retired or debuting players, unranked and expired awards and expired zeros.
   The ordering is by player ID, by Edition/player and by zero ID, respectively.
   The no-zero case omits the key. It uses I1's ASCII JSON hash function.
4. `materialize(p, order)` includes the preceding snapshot fingerprint, the input
   proof above and all normal row and snapshot constructors with their validators.
   That validation repeats ordinal checks for counted records. Separate selector
   and proof hooks in `calculate` are laboratory call sites only.

## B · rolling order with a complete input on every call

[ledger.py](ledger.py) keeps a private, disposable index of **all active awards**,
including lower places that can be promoted when a zero expires. Each player owns
a sorted tuple of indices into the ordered result history. A min-heap holds exclusive
expiration weeks. The state retains no result models, past snapshots or expired
award bodies. It stores two full-source digest values and lengths, scope, target,
last returned fingerprint, retired IDs for diagnostics, and a local damage seal.

Use one `calc = Ledger()` per serial stream. The first call seeds the index and
returns stock. Each following call supplies complete current kwargs including the
immediately preceding snapshot. It validates all current inputs independently.
Reuse requires the same Run, Branch, calendar metadata and policy, a consecutive
clock, the same validated tip, and unchanged **ordered prefixes** of awards and
verified zeros. Prefixes use line-separated current model JSON, which escapes line
breaks. A harmless input permutation can therefore force a rebuild, even if the
canonical proof itself is unchanged. The prefix check only detects discontinuity.

On `calc.reason == "advance"`, pop due entries, remove expired indices from the
affected players, and merge new active indices into each affected sorted segment.
Expiry can remove the last award of a player. Only the current roster, entries,
retirements, zeros and previous positions determine classification. Check that the
heap equals the current live expiry set, that it satisfies the heap invariant, and
that every stored segment is a strict, complete permutation in current stock key
order. These checks do not rely on the private seal. Build the full input proof and
normal validated snapshot afresh. `calc.delta` reports active and retired counts
and, on warm calls, appends, expirations, new retirements and added zeros.

A changed source, correction (including an expired one), removal, policy, horizon,
scope, or discontinuous predecessor returns stock and seeds fresh state. Corruption
or an unsupported result representation discards the window and calls stock.
An exception or interruption leaves no reusable state. Restart with an empty
instance. Revision, Restore, Fork and source identity outside the kwargs have no
observable field in this API. Explicitly call `calc.invalidate()` at such a boundary,
even when the visible values are identical. There is no persistent format.
[test_algorithms.py](test_algorithms.py) also damages the index *with* a matching
seal and cancels during warm proof generation.

## Cost and scope

Let P count input players, R results, Z zeros, A active results, E active Editions,
mᵢ the active segment lengths, K Best N, and B the number of serialized bytes.
The following bounds count fixed-width keys and expected constant-time dictionary
access. Long text and arbitrary-precision integers add their actual comparison costs.

| Work | Time | Extra space |
|---|---|---|
| A preparation excluding previous validation | O(P + R + Z + E log E + Z log Z) | O(P + R + Z + A) including transient uniqueness sets |
| Per-player sort | O(Σ mᵢ log(mᵢ + 1)) | O(max mᵢ) scratch |
| Partial selection | O(Σ mᵢ log(min(K,mᵢ) + 1)) | O(min(K,max mᵢ)) scratch |
| Global ranking including profiles | O(P K log(P + 1)) worst case | O(P K) |
| Full historical input proof | O(P log P + R log R + Z log Z + B) | O(P + R + Z + B) with stock dumps |
| B retained state | — | O(A + P) entries plus IDs and scope |
| B warm bookkeeping | O(B + P + A + (in + out) log(A + 1) + affected sorts + retired-ID sort) | O(A + P) entries plus transient seal and largest source record |

B still pays A preparation, global ranking, proof, previous validation and model
construction, and computes the returned tip to bind the next step. A cold step
also pays stock. Both retain the cost of validating and serializing prior rows and
of building and rechecking the current selected records. Complete verification
reads every supplied record. B tests incremental **selection** under this constraint.

[I1 L5 K-22](https://github.com/Jasmetk0/squash-tour-beta/blob/836e2281ea38ac667b2d9be35febacff4c8d0d9d/src/beta_engine/experiment_gen2/runtime_l5.py#L1152-L1174)
already combines closed results with a live window to produce the final historical
proof. A pure-call capture can thus be smaller than the full history. A previous
K-22 publication can differ from the ledger's pure tip, causing a safe cold
rebuild. K-22 rejects disciplinary-zero inputs at this pin. The synthetic full
history and zero tests exercise the pure contract only. They cannot establish
a speedup for a career, authorize reuse across restores, or alter the bridge's
separate adoption proof.
