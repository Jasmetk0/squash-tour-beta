# Gen II historical Finals Restore acceptance

Review-only, no production runtime changes. The existing native benchmark verifies Restore to the latest admitted Finals cutoff. For a multi-season career, this independent tool also verifies a previously completed older Finals cutoff where matches from the later seasons physically exist in SQLite but must not be visible on the restored live Branch.

Run on a disposable generated benchmark after at least two Finals are confirmed:

```sh
PYTHONPATH=src:. python tools/verify_fax_v03_historical_restore.py --db /path/to/generated.sqlite
PYTHONPATH=src:. python tools/verify_fax_v03_historical_restore.py --db /path/to/generated.sqlite --season-index 2
```

The source database must have the normal benchmark metadata and be quiescent. It is opened in SQLite read-only mode; the verifier uses a private temporary backup and never moves the source Branch. The exact target header/component identity, owned calendar cutoff, ranking, earlier Finals evidence, absence of future admission/Draw/results and unavailable future match IDs, and restored cold reopen are checked. The verifier prints only aggregate evidence and hashes. The temporary backup is disposed of automatically.

The generated two-Finals acceptance is intentionally separate from performance experiments. It does not claim release readiness or a 25-season gate. Full-size two-season evidence must be separately recorded after successful execution.


## Coordinator integration checkpoint — 21 December 2026

The original #2335 exact-head test and separate generated 1,040-player
two-season acceptance are recorded in [the PR discussion](https://github.com/Jasmetk0/squash-tour-beta/pull/2335).
Those earlier passes do not certify the #2353 successor. This isolated
integration copies the reviewed test/tool/docs into the frozen #2353 stack;
no production code or sporting rules change. The verifier additionally
brackets HEAD inspection with SQLite data-version observations, checks
after backup before semantic Restore, and repeats after cold reopen.
Two real SQLite connection regression cases cover a commit that does not
change HEAD and a commit during source identity observation. Require fresh
focused checks on the integration head before claiming verification.
