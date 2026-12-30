# Exact W52 template proposals · #2482 · HOLD

The [22 December decision](../GEN2_COORDINATION_CHECKPOINT_2026_12_22.md)
requires a versioned template, every edition in scope and a separate review
for each exception. The original source evidence and the planned squash
adaptation remain distinct. This offline tool stores the complete private
proposal alongside its evidence. It has no import or approval authority.

## Private workflow

Use the repository Python environment and Node with the original Git objects
available locally. The [pinned planner](../../../scripts/atp_earth_w52_pinned_review.py)
checks six modules at `178ea2b410c5fdf4beeca47bdd0f081ba36c1035`. The historical
reference also needs the Grand Slam calendar at
`4174cc9993f155c5f30178fb9b1e6f4de219004c`. Keep the output in trusted
private storage outside the checkout. Never attach generated files to GitHub.

```sh
export PYTHONPATH=.:src
private=$(mktemp -d)
python -m tools.atp_compat.review_proposal freeze mixed "$private/mixed"
python -m tools.atp_compat.review_proposal check mixed "$private/mixed"
python -m tools.atp_compat.review_proposal freeze 2000-01 "$private/blocked"
python -m tools.atp_compat.review_proposal check 2000-01 "$private/blocked"
```

Both historical commands return **1** for the reproduced BLOCKED state.
A successful synthetic check returns **0**. Error **2** means verification
failed, including when a freeze destination already exists. The other
synthetic inputs are `ordinary` (54 editions across 27 years) and
`two-seasons` (ten editions across five templates). These use the existing
[native compiler fixtures](../../../tests/support/atp_template_review_artifacts.py)
and independent rosters. Only these authored inputs and the frozen blocked
source are accepted. Adding another reviewed source requires a separate input
adapter and independent roster.

The private directory contains the planner input, the exact content-addressed
artifacts and a final canonical `proposal.json`. Its plan pairs each template
ID and version with seven component hashes, the scoped roster and dated
edition bindings. Each exception names its parent packet, edition, change
and supporting evidence. The blocked list retains evidence and reasons.
Store the printed proposal SHA-256 separately with the review record.
On check, the tool rebuilds from the original sources and compares every
file and byte. Even changes to reference formatting need a new snapshot.

An independent reviewer can supply a private JSON array of records with
`kind` (`template` or `exception`) and `digest` (the corresponding packet
SHA-256) via `check mixed "$private/mixed" --references "$private/refs.json"`.
The comparator rejects incomplete, stale and duplicate sets. It refuses to
compare even empty references on the blocked roster. A match checks content
only. Record Radim's explicit decision, scope, date and source separately.
Reopen review after changes to membership, source, versions or exceptions.
Keep [rights and distribution](../../TENNIS_DATA_RIGHTS_RELEASE_GATE.md)
separate. No new extraction or publication is authorized.

## Historical coverage and next decisions

| Scope | Inventory | Complete reviewed bindings supplied | Historical play credit |
|---|---:|---:|---:|
| 2000 | 64 ordinary, 1 Finals, 4 Slams | 0 | 0 |
| 2001 | 64 ordinary, 1 Finals, 4 Slams | 0 | 0 |
| 2002–26 | Outside this two-season check | Unverified here | 0 claimed |

All 138 remain BLOCKED. The [source checks and decision list](ATP_EARTH_W52_2000_2001.md#decisions-for-radim)
show why 14 similar M32/Q32 events and five partial Slam components cannot
supply complete policies. Resolve dated entry and seeding references, Q slots,
the 2001 seed split, the grass exception and the calendar overlap before
freezing a historical proposal. For rankings and Finals the choices are to
retain the historical block pending dated evidence and policy support, or
approve a named squash adaptation with its own tables, counting rules,
opening publication and champion eligibility. Recommend keeping the block
while reviewing the shared geometry first. A ranking multiplier or a
different year's Finals ceiling cannot resolve the missing evidence.

After approval, follow the [actual career procedure](ATP_EARTH_W52_2000_2001.md#actual-acceptance-when-the-blockers-are-resolved)
for the adjacent pair, eight Slams, restart and S3 W1. The 2000–26 target
requires a separately reconciled source inventory, approved versions and
execution over the complete horizon.

```sh
PYTHONPATH=.:src SQUASH_W52_LOCAL_GIT=1 python -m pytest -o addopts= -q -ra \
  tests/application/test_atp_review_proposal.py
```
