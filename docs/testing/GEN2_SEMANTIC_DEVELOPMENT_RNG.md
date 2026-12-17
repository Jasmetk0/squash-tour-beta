# Experimental Gen II weekly sporting RNG v2

Status: separate experiment on Phase 10G `3bc66af296b79bb0141fef7606f760d7317a70dc`
for Product Owner review. Do not merge this into a release/default policy or
use it to rewrite histories. No Admin toggle, no environment-variable default,
no migration/Restore policy switch.

## Scope of the contract

V1 hashes the authenticated checkpoint to salt the weekly development roll.
A random Save ID can therefore leak through legitimate signed provenance,
for example through the Q/Main Saved feeder authority and global slot evidence,
into later development and match inputs. The issue is not failed authentication
or a demonstrated violation of same-*exact-Saved-state* (§17.4). This experiment
isolates the identified stochastic stage only; it does not change prospect,
Turn Pro, Health, draw or match RNG policy and makes no general parity claim
about branch-dependent models that were not exercised.

V2 uses a per-player structured digest covering the signed **values read by
the stochastic development stage**: calendar width, actual week/year anchor,
player identity, birth, attributes, potential constraint, timing, current and
normal form, applicable development calibration, and the explicit command seed.
The existing per-attribute keyed roll remains separate; administrative command
IDs/reasons, Save revision IDs, fork pointers, authenticated checkpoint
fingerprints and provenance identifiers are not seed inputs. Immutable player
identity is still meaningful: this is not a permutation invariance guarantee
for renamed player identities. Unrelated players and iteration order do not
perturb an otherwise equal player. Played counts, fatigue/sharpness, and
retirement are still read by their existing deterministic stage/gate; removing
them from the stochastic salt does not remove them from sporting state or replay.

This is an experimental new RNG stream, not a balance/calibration change.
The canonical digest deliberately does not include calendar horizon, inactive
player fields, or data from unrelated stages. Differences in sporting inputs
remain meaningful but need not yield different output in every draw.

## Persistence and activation

The internal native **fresh creation** CLI accepts
`--experimental-semantic-development-rng` on both preview and confirmation.
Choosing it changes the reviewed creation hash and creates a fresh Run.
The choice is bound to the signed native root configuration and the existing
versioned development policy; it is checked against the initial Tour policy.
Signed weekly events retain the exact full predecessor/checkpoint, lifecycle,
Health, request data, seed, policy and sporting evidence; authenticated replay
still reconstructs and compares them. An omitted experimental flag does not
serialize a new field in old genesis commands and leaves the original v1
hashing and Saved event representation unchanged. An older executable has no
v2 implementation and is not a supported reader of the disposable experiment.

Existing Restore and Fork operations keep the policy from their authenticated
origin; this branch never converts a historical v1 Run. There is no supported
workflow to switch an existing Run between policies. An alternate new seed
belongs in a separately reviewed command, not in Save/retry metadata.

## Reproduction

Run `PYTHONPATH=src:. python -m pytest -q
tests/domain/test_calendar_sporting_week_kernel_equivalence.py
tests/api/test_gen2_semantic_rng.py tests/api/test_gen2_native_slot_order.py`
from the exact candidate. The integration
test uses generated data, actual loopback Admin HTTP and SQLite, controlled
distinct real UUID issuance and dedicated subprocesses for anchor-free replay.
Source fingerprints must remain different when the signed provenance differs;
the assertions compare actual sporting outcomes separately. No private FAX
data, hosted matrix, GUI or Windows acceptance is implied. Additional pending
review includes cross-policy portability guards, acceptance over a full longer
campaign with prospect/Turn Pro, and other supported tournament geometries and schedules.

Local compatibility control: the v1 generated genesis SQLite files were
byte-identical against the exact prepatch source SHA (SHA-256
`840fcae3794206d88201713f6ecac001f7c83d32299979d4311c8e8674b33d29`).
The experiment reader also independently replayed a subsequent real W2
transition written and saved by the unmodified prepatch executable: same root,
head, revision and step count; no anchor used. The existing actual Main-only
Admin slot-batch vs. reverse individual-match-order proof passes both v1 and
opt-in v2, including full accepted-match record equality and separate replay.

The generated Q/Main proof uses two independently created 64-player W52
stores with the same signed v2 opening configuration and different Save UUID
series. Each played the same 12 matches (592 rallies), with identical
win/count summaries, all 64 development states and ranking award values;
the signed heads, checkpoint and source fingerprints still differ. The
first path was restored to the completed Week 4, forked, and continued on
both pointers with the original seed. The Week 5 player states matched
the independently played stores. A fresh continuation from the same
historical state with seed 232 instead of 231 changed 4 players' development
states. The old revision's content, hash and lineage did not change.
Exact retry returned the existing receipt before and after Save; altered
seed under an existing command ID received HTTP 409. The separate replay
exercised the independent store, restored branch, and new fork without
an anchor.
