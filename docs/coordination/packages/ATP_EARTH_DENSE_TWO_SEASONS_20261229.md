# Synthetic load exercise for a 138-event W52 milestone

## Scope

This workload uses a fictional 2030 start, seed 802 and 384 generated
players. It compares with the [existing 2000–01 reference](ATP_EARTH_W52_2000_2001.md)
only by total number of events, occupied weeks, number of parallel
weeks and peak number of sites. Historical reference windows do not
include the missing Q dates. This exercise counts the simulated Q weeks.
The dates, draw sizes, sites, seeds, eligibility, cutoffs, awards and
policies below are independent test choices. A pass grants zero
historical credit.

## Capacity

Both seasons contain the following synthetic events. One player is
counted once in the initial field of each event. A player qualifying
into Main does not count as a second entrant.

| Fixtures per season | Number | Planned matches |
|---|---:|---:|
| Opening pair M28/Q16 and M32/Q32 | 2 | 98 |
| M32/Q32 in W6–7 | 1 | 59 |
| M128/Q128 | 4 | 956 |
| M56/Q28 | 9 | 684 |
| Nineteen pairs M6/Q8 and M6/Q6 with byes | 38 | 380 |
| Third sites M28/Q16 | 9 | 351 |
| Third sites M8/Q8 | 5 | 65 |
| Finals, two groups of four, semifinals and final | 1 | 15 |
| Total | 69 | 2,608 |

The compiled graph contains 136 ordinary events and two Finals. Its
source fingerprint is `1ee204f9aa730a6d5f363b1848f28f60c922c183bef81a1f4177c8d22f5118c1`.
It plans 45 weeks of play in S1 and 43 in S2, with 21 weeks of
overlapping sites each time and a maximum of three sites. The total
capacity is 5,216 matches. No number here is a historical target.

The fixture uses the existing versioned ordinary, pre-start, joint
Entry, phase ranking, Main and Q seeding, award and Finals templates.
The first six M128 have 16 Main seeds and the last two have 32. Each
uses 16 Q sections, eight Main WC and eight Q WC. A different dated
phase policy applies at sites without nomination reviews. S1 opens
with two pre-start Draws. Only one undergoes post-Q withdrawals and
two Lucky Loser replacements. S2 W1 instead uses two live Draws due
in S1 W52. Race counts 15 then 12 results, with one direct champion.
Official uses Best 15 with a 52-week lifetime.

The test runner formerly treated any Finals reservation as excluding
joint slots throughout the career. It now sums the expected matches
of the concurrent sites and keeps the separate Finals weeks. The
runner still refuses to attribute mixed results to a single Finals.
This is a test limitation. The [separate overlap case](ATP_EARTH_PLAYABILITY_20261229.md#parallel-main-and-finals)
covers simultaneous Main and Finals in the engine.

## Reproduction

Use a fresh private directory and the repository's locked Python 3.12
environment. The normal focused selection compiles this workload. The
long CLI runs only when invoked explicitly. It can take hours.

```sh
set -eu
private=$(mktemp -d)
export PYTHONPATH=.:src
python -m pytest -q tests/api/test_gen2_{atp_dense_schedule,atp_template_seasons,dense_w52}.py \
  tests/application/test_atp_{dense_crossing,dense_fields,dense_slots,finals_standings}.py
python -I tools/build_gen2_canonical.py
python -I tools/build_gen2_canonical.py --check
SQUASH_GEN2_PROFILE=fast SQUASH_GEN2_HISTORY_ON_DEMAND=0 SQUASH_GEN2_MATCH_WORKERS=0 \
  python -m tests.support.atp_dense_seasons --private-run "$private/dense"
```

The exercise starts through a local native server, uses explicit
Preview, Execute and Save, then continues with the existing native
season runner. Each new process checks the prior head and the Saved
selection. Checkpoint numbers are one-based across all years. The
rollovers at 53 and 105 correspond to ordinals 52 and 104. A stopped
SQLite backup and a fresh HTTP server verify each rollover. An
independent reader checks the actual pair and slot of each match
against the Saved feeder plan and reads the rally log. A second cold
read must reproduce the first season's results. Only `summary.json`
carries the audit from the original creation revision without an anchor.

The independent check reconstructs the eligible professional roster for
each rollover. It orders tied totals by the fifteen scores, their dates,
the previous Official ranking and the player's tie-break token. It
matches every expected joint decision slot to a signed receipt on the
same portfolio and checks the ordered reason counts for each group.
Individual AI preferences are outside this comparison.

## Observations

The creation preview and confirmation matched the source fingerprint.
The opening reached S1 W3 after 20 Saves across three server sessions.
Publication included 98 matches and 5,161 rallies. The repaired M28
had 40 entrants and 39 results. The M32 had 60 entrants and 60 results.
Both replacements took the vacated slots. An independent check against
the signed feeder plans matched all 39 and 59 ordered pairs and slots.

The run reached W11 with 236 matches and W15 with 551, including a
M56/Q28 and the first M128/Q128. A separate cold reader checked all
346 ranks in W3 and all 347 in W8, W11 and W15, including ties. It
matched 12 joint reviews for four groups to the Saved decisions.
The three focused test modules passed together (53 tests), including
swapped opponents, malformed group play, reordered reviews and incorrect
rank order among tied players.

At W23, W31, W39 and W49 the cumulative counts were 874, 1,360,
1,863 and 2,517. The first W52 season then reached S2 W1 with
2,608 matches and 20 joint decision groups, including the next
season's opening.

The cold HTTP server opened a stopped copy at S2 W1. A separate
Saved reader checked all 2,608 matches, their slots and their logs.
Ordinary play accounted for 145,647 rallies and Finals added 712.
The checks covered 2,660 ordinary results, all 355 Official ranking
rows and 60 signed joint decisions. Both S2 opening Draws retained
the same S1 W49 ranking fingerprint across the rollover. The digest
of the first season's sporting evidence was
`004ae686aa6ef0ddc19491faa05354e3c8395d33c0d0ae5cb552985112f15db9`.

### Second season and the cold S3 W1 checkpoint

The same career continued from the stopped S2 W1 copy. It reached
2,706 matches in S2 W3, 3,159 in W15, 4,471 in W39 and 5,125 in W49.
The next season transition produced 5,216 matches at S3 W1. A fresh
HTTP server and a separate Saved reader reopened a second stopped copy.
They checked S1 again, including its unchanged evidence digest and rally
counts, and verified S2 against the new publication. These are synthetic
events with generated entrants and synthetic awards.

| Cold checkpoint | Matches this season | Ordinary rallies | Finals rallies | Ordinary results | Official rows |
|---|---:|---:|---:|---:|---:|
| S2 W1 | 2,608 | 145,647 | 712 | 2,660 | 355 |
| S3 W1 | 2,608 | 153,400 | 636 | 2,661 | 361 |

Each season includes 2,593 ordinary matches and 15 Finals matches.
Across the two seasons the reader checked 300,395 rallies and 117
joint decisions in 39 groups. Each Finals adds eight player results.
The final S2 sporting evidence digest is
`6fcced4fc7e691868dffe0ae6c902ad2916ac5ae498e627f2f23a98c5193c5d6`.
The S3 W1 ranking digest is
`ccac02ca7fea772f19515d8aeac5bb2fcafe366ef827d632d30fa713e3093738`.

The [global slot check](../../../tests/support/atp_dense_slots.py)
reconstructs the expected command order from the opponents and the
schedule. Each player can take part in only one match at a given
week and slot. The closing slot of each event must carry every award,
the champion and all match IDs. The subsequent confirmation must
match the published results before leaving that week. The public
projection adds the reached stage, which is checked against the
prepared award. Both seasons had 246 global slots. The 492 receipts
and 138 confirmations matched, including all 5,337 result rows.
The focused suite passed 138 tests, including malformed awards,
double bookings, exchanged slots and out-of-order confirmations.

The final original-root Replay also passed. It verified 1,066
commands and 1,066 successor revisions, starting at
`saved-revision-89bc3b0796641df93ae859ffcd3f0dfd` and ending at
`template-save-0aa5f4b173e644a3816c5d7917619036`. The anchor was
`not-used`. Both previously recorded season digests matched the final
summary. The sorted IDs of the 5,216 matches had digest
`6183a702f4a0e9a584738662f3cfe0816391d89238b779d5a306b97fdd75978e`.

The local verification invoked the existing `replay_audit` with
one worker and a progress callback on the stopped S3 W1 database.
At the final step the audit process had used 11,777.6 s wall time,
9,221.8 s CPU time and 1,649,724 KiB peak RSS. The measurement
started before checking the store and excludes the preceding season
runs and HTTP reads. Other work shared the four-CPU, 16 GiB host.
These measurements apply only to this synthetic workload.

### Independent checks of S1 decisions

The earlier checks accepted seven altered projections, including a
missing reference week, a changed source head and two fourth places in
one group. The extended selection passed 87 tests. A new process then
reopened the original S2 W1 head and checked the following evidence.

* **Next season's Entry.** Both W1 sites recorded 355 applications
  during S1 W48. All six decision receipts across W48–50 retained the
  same 710 distinct application IDs. Both slots of W49 and W50 used
  the W49 Main reference. By the close, 179 players remained confirmed
  at one site and 176 at the other. The sets were disjoint. Both W52
  Draws selected all direct and Q entrants from their own retained set.
  Confirmation of an application does not guarantee a seat.
* **Finals.** The checker recalculated the admission fingerprint,
  compared it with the Saved Draw and independently scored all 12
  completed group matches from their original squash games. In the
  second group, three players each had two wins, eight group points
  and a game ratio of 5/3. Their point ratios in order were 78/61,
  79/65 and 71/63. The exact fractions resolved the tie under Master
  §15.14. Both third and fourth places, the two cross-group semifinals
  and all 15 results matched the Saved evidence. Separate synthetic
  cases cover two-way head-to-head, ties that narrow to two and a full
  tie that would require Admin. The checker expects completed matches
  and has no recovery rule for a walkover or retirement.

### Independent Entry, WC and seed checks for all eight M128

The original cold check verified binding fingerprints, counts and
positions. It reused the production selection logic for the identities.
The [field check](../../../tests/support/atp_dense_fields.py) now
calculates the expected identities directly from four signed ranking
publications and six decisions per event. Its offsets and nominations
are specific to this synthetic workload. It requires ranked applicants.

The separate reader reopened S3 W1 and matched all eight fields. The
2,831 applications by event were 346, 350, 354, 353, 355, 356, 357 and
360. Each had one successful validation at opening. The initial ID
was recomputed from sporting Run, Branch, player, event and position.
Each retained that ID through the five subsequent slots, reaching
confirmation at the last one. The initial test missed swaps of the same
two IDs across all slots. It now rejects that and three other altered
validation histories. The expanded selection passed 116 tests.

* Four weeks before Q, the top 104 by Main Entry were accepted directly.
  The Q publication one week later ordered the remaining pool, including
  players below the cut. Awarding eight Main WC moved the Q cut down
  eight places. Each adjusted Q field had 120 direct and eight Q WC.
* In both phases, nominee 1 already qualified directly. The sole reserve
  took WC slot 1 and seven nominees retained their original slots.
  All 64 Main and 64 Q WC identities and all 16 reserve promotions agreed.
* The last two publications determined the Main and Q seeds, respectively.
  Compared with taking the first N direct Main entrants, seven seed lists
  differed in order or membership. Four changed membership, including four
  players at the first event. The final counts were six lists of 16 and
  two of 32 for Main, and eight lists of 32 for Q. No WC was seeded here.
  A separate case places both reserve WC at rank 1 in the later tables
  to verify that nomination status alone cannot exclude them from seeding.

## Two W1 Draws in Managed Admin

The fourth opt-in synthetic profile, `synthetic-w52-atp-dense-finals-v1`,
binds the complete source, compiled graph, original world generation
and calendar. A matching name alone gives no authority. The Managed
creation catalogue is unchanged. The client checks the 138 scheduled
IDs, their order, Draw windows, confirmed cancellations and two W51
Finals reservations against this profile. It checks direct places and
the order of Race qualifiers, including passed-over retired players.
Full retains the required history. Compact is blocked at birth and
after play. No historical event is enabled.

To prepare two local Full archives run the following in a fresh shell.
Keep the directory private and outside the checkout.

```sh
private=$(mktemp -d)
export PYTHONPATH=.:src
python -m pytest -q tests/api/test_gen2_imported_dense_atp.py
SQUASH_GEN2_PROFILE=fast SQUASH_GEN2_HISTORY_ON_DEMAND=0 SQUASH_GEN2_MATCH_WORKERS=0 \
  python -m tests.support.atp_dense_archive --private-run "$private/fixtures"
npm --prefix web run build
SQUASH_MANAGED_BROWSER=1 SQUASH_GEN2_PROFILE=fast SQUASH_GEN2_HISTORY_ON_DEMAND=0 \
  SQUASH_GEN2_MATCH_WORKERS=0 python -m pytest -q -s tests/api/test_gen2_imported_dense_atp_browser.py
```

In `/admin/gen2` validate the intended file, select a distinct local
name and confirm the Full import. These files share a sporting identity.
Use separate installations for comparison or choose an independent copy.

* **`dense.sqg2`** has one revision. Schedule the roster and adopt the
  first pre-start Draw. Save each command. A cold restart now still
  requires the second Draw. Both play actions stay unavailable while
  either adoption is missing from Saved. After both adoptions and two
  Entry decisions, play the three Q slots of 24, 12 and 4 matches.
* **`dense-repaired.sqg2`** has nine revisions. It opens after 36 Q
  matches and a verified repair. The original seed 1 and qualifier Q1
  have withdrawn. The next two eligible players took positions 1 and 5
  without inheriting a seed. Admin shows both changes with their Q
  sections. Four Q matches remain at the second site. This Draw has
  already used its replacement window. Use the separate eight-revision
  fixture below to record offers before confirmation.

Advance to W2, save both Entry decisions, play the five Main slots
(28, 16, 8, 4 and 2 matches), confirm both results and advance to W3.

| Browser journey | Matches by site | Published player results | Rallies | Replay steps from creation |
|---|---|---|---:|---:|
| Before Schedule | 39 + 59 | 40 + 60 | 5,140 | 19 |
| After the two replacements | 39 + 59 | 39 + 60 | 5,161 | 20 |

Both journeys passed after a cold restart. The repaired field awarded
zero results to the withdrawn direct entrant, retained the qualifier's
20 Q points and published one combined result per LL. Each Replay
checked every successor revision with no anchor. Chromium used a local
Playwright launcher and the built app against real loopback servers.

The two server tests passed. Early Preview and Execute return 409 for
both Next Slot and Next Match, with an unchanged snapshot and response.
This also holds during the second adoption's Draft. Once both Draws
and decisions are Saved, the same calls to Preview return 24 matches
and one match respectively. The guard is specific to this imported
profile. The shared slot service and Replay format are unchanged.

The client selection passed 360 tests. A separate local projection
checked 1,067 Saved positions and 1,066 Drafts against the client
guards, plus four actual public responses. An independent simulation
of the action choices found a next action at every one of the 1,046
remaining steps after W3, including both season changes and both
Finals. It checked the 138 confirmations using the Saved match log.
Intermediate UI states for this longer check were reconstructed.
The browser covered the W1–W3 journeys separately.

### Review a frozen Lucky Loser replacement in Managed Admin

The optional offer screen is limited to the exact Full test source
above, its W1 M28/Q16 site and its original v14 Draw. It uses the
existing template seat command and leaves an explicit Working Draft.
It requires the complete Saved qualification of that site, both
opening Draws, all due Entry decisions and a future Main week. Four
Q matches at the other site may still be outstanding. The synthetic
window uses the third Main window and two completed Q windows.
No historical event inherits this timing or replacement decision.

```sh
export PYTHONPATH=.:src
SQUASH_GEN2_PROFILE=fast SQUASH_GEN2_HISTORY_ON_DEMAND=0 SQUASH_GEN2_MATCH_WORKERS=0 \
  python -m tests.support.atp_dense_archive --private-run "$private/offers" --offers-only
python -m pytest -q tests/experiment_gen2/test_managed_atp_lucky_losers.py \
  tests/api/test_gen2_imported_atp_lucky_losers.py
```

Open `dense-offers.sqg2` from that directory. The following actions
reproduce one solution to the synthetic case.

1. Choose **Review Lucky Loser offers · M28 / Q16**. Check the original
   draw, 28 occupied Main places and 12 candidates. Priority uses
   the last completed Q round reached and the tournament ranking.
2. Enter withdrawals at physical positions 1 and 5 in this order.
   Select Declined for candidate 1, Unavailable for candidate 2 and
   Available for candidates 3–12. There are no defaults. If eligible
   candidates run out the flow stops before any external reserve.
3. Preview LL1 and LL2. Check the skipped players and their reasons.
   Candidates 3 and 4 take positions 1 and 5. Confirm the change,
   recover the unsaved Draft after restart, then Save. A closed
   window cannot be reopened by resubmitting its old confirmation.
4. Continue with the remaining Q slot and the W2 actions above.

The server checks the local Run and Branch, original owner, Saved
head and root, Draft version, exact template, ranking authority,
qualification results, draw, priority order and actual reviewed
responses. Preview and Execute are bound to this installation. A
second installation of the same source needs its own review. The
generic action cannot bypass review for the protected site.

A new Full import and an independent copy exercised the actual API
including stale and altered commands, malformed confirmations and
unavailable candidates. Only the copy received the change. The new
server recovered its Draft and the manual Save survived original-root
Replay through all eight commands. The first six-phase browser run
also completed the remaining sport, a final cold restart and a
20-command Replay. Read-only projections are compared with the
original and effective draws. The fixture after the existing repair
gives the same 99 results and 5,161 rallies.

Four further negative client checks reproduced swapped Q opponents,
an impossible pair of finalists from one opening match, a duplicated
rank across rounds and a stale preview. The revised client checks
the physical Q feeders and rank uniqueness. A failed preview returns
to Reload without sending a confirmation. The selected Edition follows
the M28/Q16 site while reviewing offers, even if the next slot belongs
to another site. The first rerun on the actual Saved data then caught
a distinction between the local slot index and the round sequence.
Slot indices restart in each Q section. The round sequence runs
across all four sections. After correcting that check the focused
client selection passed 231 tests. The production build completed
with the existing bundle size warning. The six browser phases
reproduced 98 matches and 5,161 rallies on a new installation and
again after a cold restart. Replay verified all 20 commands from
the creation revision on that installation.
