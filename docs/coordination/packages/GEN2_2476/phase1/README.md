# Local W05 evidence

B is commit 31f0876e8a18c72537858a1a0c91d229c4e9c75d. A is 640fc6125fe6e09f2db79ba819ecd2d5e71cbfb0. The [Phase I report](../../../../testing/GEN2_DEEP_PERFORMANCE_20261227.md)
lists hashes, clocks, settings and measurement limits. Scripts are private
Windows diagnostics, without career databases, personal data or binaries.
Use the same retained DB and matching metadata for each leg. Put
fax.sqlite and fax.meta.json next to these scripts for v1. The v3 pair
belongs under vroot/ with the same names. Do not copy a live SQLite file.

Copy this folder outside the checkout before use. Run from the root of A or B with that tree's src and root on PYTHONPATH,
Python 3.12 and its verified native build, PYTHONHASHSEED=0 and
BETA_ENGINE_MATCH_WORKERS=0. Each destination directory must be new.
Substitute the path of these scripts before each file name. Run each
command in a new interpreter. The Windows watchdog terminates at 2650 MiB
process RSS or below 1050 MiB free RAM.

| Tree | Legacy command | v3 command |
|---|---|---|
| A | python measure.py dpA7 fax 66 | python vfax.py dpAv01 vroot 66 |
| B | python measure.py dpE1 fax 66 | python vfax.py dpEv01 vroot 66 |
| B | python measure.py dpE2 fax 66 | python vfax.py dpEv02 vroot 66 |
| A | python measure.py dpA8 fax 66 | python vfax.py dpAv02 vroot 66 |

Use python dp_verify.py W05 fax dpA7 dpE1 dpE2 dpA8 and
python dp_verify.py W05v3 vroot/fax dpAv01 dpEv01 dpEv02 dpAv02.
The original legacy JSON also includes intermediate and rejected runs.
Use python dp_stage.py for the slot component, python dp_round.py for
rounding, python dp_restore.py dpEv01 unused unused for backup Restore
and python morning_measure.py dpReplay06 dpEv02 audit for the prefix audit.
