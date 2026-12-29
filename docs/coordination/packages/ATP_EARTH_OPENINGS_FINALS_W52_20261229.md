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
