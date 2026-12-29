# Two synthetic W52 seasons with opening Draw, Q and Finals

This is a controlled integration of the existing ordinary and Finals
templates. The field sizes and seed counts exercise known implementation
boundaries. All dates, identities, applicants, ranking changes, point
tables and admission policies are synthetic. They confer zero historical
credit. See the [separate historical gate](ATP_EARTH_W52_2000_2001.md).

## Run locally

Use the locked Python 3.12 environment. The long test runs on explicit
invocation. Keep private SQLite databases and receipts outside the checkout.

```sh
set -eu
private=$(mktemp -d)
export PYTHONPATH=.:src
python -m pytest -q tests/api/test_gen2_atp_template_seasons.py
python -I tools/build_gen2_canonical.py
python -I tools/build_gen2_canonical.py --check
SQUASH_GEN2_PROFILE=fast SQUASH_GEN2_HISTORY_ON_DEMAND=0 SQUASH_GEN2_MATCH_WORKERS=0 \
  python -m tests.support.atp_template_seasons --private-run "$private/two-seasons"
```

The source fingerprint is
`2c1bee6f810d7ab715e5ca592377ef0fa4a9db1f78bdbac253da952cdfd71763`.
The 896-player pool uses generation seed 802 and starts in 2030.
The first two seasons run through S3 W1. The companion
[Managed HTTP driver](ATP_EARTH_SYNTHETIC_W52_20261229.md) uses a
different portfolio, 592 players and no Finals.

| Synthetic setting | Expected check |
|---|---|
| Initial Schedule and separate W1 adoption after restart | Exact pre-start Draw and prior Best 7 publication at ordinal −4. Both Finals already reserved. |
| Four Opens per season | Six M128 with 16 seeds, then two with 32. Every Q128 has 16 sections with two seeds per section. |
| First Draw | 112 direct players and all 16 Q winners in Main. |
| Next seven Draws | 104 direct players, eight Main WC and all 16 Q winners. Eight WC among the 128 Q players. Verify the four dated ranking references. |
| Official | Live Best 15 from W1, Best 5 from W6. Check each eligible result, publication and expiry against counted points. |
| Finals at W48 | Four feeder events per season. Race Best 4 then Best 2. One unconditional direct champion plus the highest seven other eligible players. |
| Played matches | Each Open has 112 Q and 127 Main matches. Each Finals has 12 group and three knockout matches. Expected cumulative totals are 971 and 1,942. |

Creation, Schedule, adoption, the first Q and the first weekly transition
use a native loopback server and explicit Save. Later weeks use the
existing native Preview, Execute and Save season runner. Each rollover
stops that process and opens a separate SQLite backup. A new server
reads the Saved head and the official standings. A separate reader
checks every player, pair, slot, winner, scoring format and number of
rallies against Saved match details. At the second rollover, it repeats
the first-season checks, compares the earlier publication and requires
the complete first-season result digest to be unchanged.

The fast controls passed ten tests. They reject invalid seats, missing
or repeated players, a different equal-point result at the Race cutoff,
incorrect completion dates and reassigned group or knockout wins even
when total points still match. Only a final `summary.json` includes the
audit from the actual creation revision without an anchor.

## Local staged observations

The initial Schedule and adoption passed across a server restart. S1 W2
held 112 played Q matches. The first Open reached 239 matches and 12,787
rallies. The first two together reached 478 and 25,664. After the first
rollover the stopped copy reopened at S2 W1 with 971 matches and 811
ranking rows. The cold match reader checked 51,712 ordinary rallies and
679 Finals rallies. The first-season result digest was
`f92930ca7f2961eda458f9beb4694b581ac9e9edbba87d89e9d1f08e466297d2`.
This is a receipt from that copy. Installation-specific identities may
affect the digest in a new run.

At the second stop the new server reopened S3 W1 with 839 ranking
rows and 1,942 completed matches. The reader rechecked both seasons.
S2 had 54,083 ordinary rallies and 600 Finals rallies, bringing both
years to 107,074. The first season retained the same digest. The S2
digest was `5fd99ef113f8c1bda4f4d26e7c194f1da5b73da767ff22b7826995403899a3c0`.

The separate original-root Replay then passed on that S3 W1 copy.
It started at the creation revision, used no anchor and verified
259 commands and 259 successor revisions up to the exact second
Saved head. The staged run wrote its final `summary.json` with
source `2c1bee6f810d7ab715e5ca592377ef0fa4a9db1f78bdbac253da952cdfd71763`
and zero historical credit. Its last ranking digest was
`6f80d6175579f3959ba257d603f49acaa334dfc1057c0dfc8adec57ccf06d9d8`.

## Importable synthetic branches

The local developer command creates a new, private Full archive before
Schedule. It refuses to overwrite a file or write into the checkout.
Use a fresh destination for each generated file.

```sh
set -eu
private=$(mktemp -d)
export PYTHONPATH=.:src
for case_name in prestart live two-seasons
do
  python -m tests.support.atp_template_archive "$case_name" "$private/$case_name.sqg2"
done
python -m pytest -q tests/api/test_gen2_imported_atp_templates.py
```

In the local Admin, open `/admin/gen2` and **Import portable career**.
Choose an archive and a distinct target name. Validate the preview and
confirm the import into a new career. Review, execute and separately
save Schedule. Keep the original creation history for future transfers.
The three exact portfolios share these checks.

| Fixture | First live action after Schedule | Further play |
|---|---|---|
| `prestart` | Adopt the already sealed W1 Draw | Q16 in W1, M28 in W2, Finals in W11 |
| `live` | Draw from the previously frozen commitments in W1 | Q16 in W2, M28 in W3, Finals in W11 |
| `two-seasons` | Adopt the W1 Draw for the first M128 | 64, 32 and 16 Q matches, then Main. See the two-year checks above. |

These are internal test inputs. They remain `imported-native-v1` and
add no option to the creation catalogue. Only an authenticated original
root, matching source, edition evidence, graph, calendar and generation
enable automatic Entry. Names and archive labels grant no authority.
The UI distinguishes the Saved roster from the immediate result of an
unsaved Schedule or adoption. A Draft can be recovered and saved after
restart. Compact cannot preserve the required ancestry.

Seven checks passed using a fresh Full transfer for each case. Each one
scheduled the portfolio, transferred the Saved schedule as an independent
copy to another installation, verified the still pending Draw, saved it,
reopened it cold and audited both commands from the original creation.
The two pre-start Draws retained their exact inputs. The W1 live Draw
correctly had no Q slot to play until W2. Both installations refused
Compact. The Web contract and component selection passed 196 checks.

The ATP controls show the Saved Finals selection at cutoff. Each seed
is shown with the player, Race rank, points and route to the field.
The evidence is separate from the later Official publication. The
second Finals must have its own admission before drawing groups.
Current slot checks use the live Draw and round positions. Selecting
an earlier event for history does not authorize play in a later week.

An independent review identified a conflicting case in the roster
check. The server removes a live Edition that has too few applicants.
It retains that Saved outcome in the public Entry list through Main
week. The client previously rejected that omission and accepted the
cancelled Edition if it remained in the Schedule. The check now
allows only that precise absence and still requires the other events.
A sealed pre-start Draw cannot use this exception. A closing Draft
can still show the preceding Saved list until the next publication.

While a Draw is pending, the visible Saved outcome for that same event
must remain empty, including after Execute. Its disappearance from an
unsaved roster cannot by itself prove cancellation. No change was made
to the server's admission decisions or to the Finals field.

Two negative controls failed before the roster correction. The 12
focused contract tests passed after it. The joint client selection
passed 346 tests in 17 files and the production TypeScript and Vite
build completed. A separate reconstruction using the actual mixed
lineage accepted 260 Saved and 259 Draft projections. These were
projected memberships, outcomes and receipts. The cancellation cases
are synthetic controls. They do not imply that an event was cancelled
in the two completed seasons.

The local Chromium test on the first implementation recovered an
unsaved Schedule in a new server, saved it and adopted the W1 Draw.
The six phases saved 2, 10, 8 and 9 actions between the initial Draft
and final read-only restart. Saved history contained 39 knockout
matches, 40 results, 15 Finals matches and eight Finals results.
The S1 W12 ranking matched their combined points. The audit verified
29 commands without an anchor. The local sandbox used Playwright to
launch the system Chromium and drive the same browser assertions.
After adding the nomination table checks, the browser repeated all
six phases and the 29-command audit successfully. The last cold
read sent no commands.

After the cancellation guard, seven import checks passed again. They
also verify that Draft inspection retains the previous Saved Entry list
and pending command until the new Draw is saved. The Chromium script
now covers both opening types. Fresh installations of the two supplied
Full fixtures each passed all six browser phases and an independent
29-command original-root audit. The live opening saved 3, 10, 7 and 9
commands in the four writing phases. It had no playable W1 slot and
played Q in W2. The pre-start case saved 2, 10, 8 and 9 commands and
played Q in W1. Both reached S1 W12 with 39 knockout and 15 Finals
matches visible after the last restart.

```sh
npm --prefix web run build
SQUASH_MANAGED_BROWSER=1 CHROME_BIN=/usr/bin/chromium PYTHONPATH=.:src python -m pytest -q -s \
  tests/api/test_gen2_imported_atp_browser.py
```

## Full transfer after two completed seasons

Use the stopped output of the two-season command above. Each destination
must be new and outside the checkout. The browser check needs a built web
client and Chrome. These are explicit local checks on disposable copies.

```sh
export SQUASH_GEN2_PROFILE=fast SQUASH_GEN2_HISTORY_ON_DEMAND=1
export SQUASH_GEN2_MATCH_WORKERS=0 SQUASH_GEN2_SAVED_READER=1
python -m tests.support.atp_template_transfer \
  --completed-run "$private/two-seasons" --private-copy "$private/moved"
npm --prefix web run build
CHROME_BIN=/usr/bin/chromium python -m tests.support.atp_template_transfer_browser \
  --completed-run "$private/two-seasons" --private-copy "$private/moved" \
  --private-browser "$private/browser"
```

The local Full file contained 260 revisions in 343,572,242 bytes. Its
SHA-256 was `32505a786a60216baa6b1add860478107355e8de34ac311fd896c87c970d8c69`.
Use the digest of each actual export for a new run.

* A renamed independent copy reopened at S3 W1. It preserved the ten
  events, both season digests, 1,942 matches, 107,074 rallies and the
  839-row ranking. Compact export was refused. Restore returned this
  copy to S2 W1 with 811 ranking rows. Reusing the stale decision failed.
  The displaced S3 W1 ranking remained readable to Admin. Viewer could
  read the surviving history and refused the displaced head.
* One new transition reached S2 W2, followed by another cold reopen.
  Replay from the original root verified 260 commands and 261 revision
  steps including Restore. The original database digest stayed identical.
* A fresh browser installation used the same Full file. A validation
  cancelled from the UI reached server status `cancelled` without a
  result. A new preview and explicit confirmation completed as two
  separate jobs with matching digests. Both on import and after a cold
  restart the browser opened the ten deferred histories, checked displayed
  match and rally totals against their rows and counted 839 ranking rows.
  The cold session sent no POST. The separate API check verified the
  ranking contents. The browser used a private Playwright launcher for
  system Chromium and the same check script, without intercepting uploads.
  The run used local loopback services only. No career was published.

## Additional control with two weeks of Main per event

This is a test of the existing native schedule. It uses no source
dates or historical WC or ranking assumptions. It has no Managed
import profile and does not change the Creation catalog. The source
digest is `3f3e8d485ffbd1ce327617a872f2634ee052a1cc669cfc5914560c476b1339dc`.

```sh
PYTHONPATH=.:src python -m pytest -q \
  tests/api/test_gen2_atp_multiweek_schedule.py tests/api/test_gen2_atp_template_seasons.py
private=$(mktemp -d)
PYTHONPATH=.:src SQUASH_GEN2_PROFILE=fast SQUASH_GEN2_HISTORY_ON_DEMAND=0 \
  SQUASH_GEN2_MATCH_WORKERS=0 python -m tests.support.atp_multiweek_seasons \
  --private-run "$private/three-weeks"
```

All eight Q128 draws have 16 sections of eight and 32 seeds. Six Main
draws have 16 seeds and two have 32. Each draw uses eight Main and
eight Q WCs. Q occupies one week. Main lasts two weeks with either
four rounds then three or three then four. The Q weeks are W1, W20,
W33 and W45 of each season. The Finals weeks are W48. A pre-start
publication covers the first W1. For the other seven events the four
reference dates are distinct. The S2 W1 draw has to be committed in
S1 W52 before the season transition. All its matches take place in S2.

The first schedule and Saved selection passed 29 tests. The local campaign
used separate invocations of the same phases on a single lineage.
The first W1 Q played 64, 32 and 16 matches. W2 played 64, 32, 16
and eight Main matches. A stopped copy reopened at W3. The independent
reader checked all 232 previous match IDs, players, winners and slot
receipts. All four announced quarterfinals matched the ordered winners.
Attempts to skip the outstanding matches and to confirm early returned
HTTP 409 in W2 and W3. The eventual 4, 2 and 1 matches brought the
total to 239 matches and 12,575 rallies. The 240 awards became visible
in the ranking at W4, with no ranking points credited at confirmation.

The first check at S2 W1 exposed two mistakes in the test. Native
adoption already sets `played_saved_head` to the source of the Draw.
The revised check requires the actual S1 W52 parent of the Draw,
the season transition immediately after it, no completed results
and all 64 next matches with ordered players from the signed bracket.

The live roster can also grow between decision slots. In the first
four live Draws, including S2 W1, there were 795, 804, 810 and 810
applications. Two arrived later in the Main window. Three entered
through the Q window. Each had to match a new validation, its original
week, slot, owner and reproducible application ID in every subsequent
decision. The check ranks only Main applicants for direct places.
It then combines the remaining pool with Q entrants. An applicant
without an Entry rank follows ranked players, ordered by decision
slot and the recorded tie-break token. The check compares the entire
list below the cutoff as well as both fields. The dense fixture
still requires all applications in the first slot and a rank in
each publication. Rechecking its 2,831 applications reproduced all
eight fields.
The expanded local selection passed 234 checks, including negative
cases for stale Draw references, substituted entrants and late entries.

The first cold rollover passed at S2 W1. It checked 971 matches,
51,460 ordinary rallies, 709 Finals rallies, 968 result rows and
811 ranked players. The season digest was
`2f29b37e1422bbbf67c299b00f72cd20b4f6a52d311ad7ca85cccebce5d1cec4`.

The independent review also required the complete prepared Draw
shown by HTTP to match the Saved authority. Checking the 64 due
Q matches alone could miss a substitution in Main. A second stopped
copy of the same S2 W1 revision reproduced both the HTTP view and
the verified record byte for byte, including the original clock
and week. The five added negative checks cover the clock, season,
week, value type and a swapped pair of Main players.

The following focused selection passed 239 tests locally in 42.78 s.
It includes the earlier 234 checks. The elapsed time excludes the
long campaigns and browser journeys.

```bash
PYTHONPATH=.:src python -m pytest -q \
  tests/api/test_gen2_{atp_dense_schedule,dense_w52,atp_template_seasons,atp_multiweek_schedule}.py \
  tests/application/test_atp_{dense_crossing,finals_standings,dense_fields,dense_slots}.py \
  tests/experiment_gen2/test_{managed_atp_lucky_losers,entry_draw_snapshot}.py \
  tests/experiment_gen2/test_atp_{lucky_loser_eligibility,template_contract_boundaries}.py \
  tests/domain/test_atp_fallback_occupancy.py \
  tests/api/test_gen2_imported_dense_atp.py::test_exact_dense_transfer_has_its_own_synthetic_binding
```

The second rollover passed at S3 W1. The final three live draws
received 813, 818 and 826 applications. The seven live draws across
both seasons had 5,676 applications in total, including five later
Main entries and four Q entries. The first draw used its own
pre-start list. The reader reconciled 90 global slots, ten
confirmations and 1,936 results with the signed receipts. It checked
the original S1 award through S2 W3, its expiry at S2 W4, and the
new S2 publication in that same week.

| Cold position | Matches in season | Ordinary rallies | Finals rallies | Ranking rows |
|---|---:|---:|---:|---:|
| S2 W1 | 971 | 51,460 | 709 | 811 |
| S3 W1 | 971 | 53,832 | 753 | 834 |

The total was 1,942 matches and 106,754 rallies. The S2 season digest
was `e7f2d63d4959d9ceca7f3542a63c1e209933ba53ab5ac9dcc2661b6aab47bbb7`.
The final ranking digest was
`490005ef841a728a1837705a696b5d49cf8a102da3e0acf286e6aa487b9d6a08`.
This scenario and the shorter Main schedule above have the same number
of matches and different draws, competition weeks, results and rankings.

Replay verified all 259 steps and 259 successor revisions from
`saved-revision-023338d8a25c456599663ef8fcb75bf0` to
`template-save-291eb20f2ba649edb71a8951c608b8f0` with `anchor=not-used`.
The audit took 2,076.77 s wall time, 2,031.02 s user CPU and 38.48 s
system CPU. Peak RSS was 1,590,812 KiB. These local measurements
cover the audit subprocess only. The stopped database passed
SQLite `quick_check`. All 260 revisions, including creation, were
contiguous and every successive parent ID matched. Both cold
checkpoints and the original creation and final head matched the
separate summary.
