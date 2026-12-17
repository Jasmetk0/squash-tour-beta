# Phase 10E — managed native career storage and process recovery

This is a **local, disposable, single-operator** acceptance slice. It changes no
production mode, licenses, remotes or real career data. Test only a new local
root assigned to this run. The same catalogue may be exercised by two test
processes on the same host; this is not multi-user authorization or network
share support. Never run these failure cases on an existing, uploaded or
reference career. Fixing capacity or changing users is not a request to copy or
repair an unknown SQLite file.

## What the proof checks

| Boundary | Positive/negative invariant |
| --- | --- |
| Create | Existing native registry cases cut the process after the durable reservation and on both sides of publication. Restart verifies the exact reviewed fingerprint before making a file ready, and never accepts differently reviewed bytes or a second lifetime for a cancelled command. |
| Execute / Save | A fresh test subprocess is killed exactly before or immediately after the real native SQLite COMMIT, for both operations (four cases). Before: no partial journal or Save; after: the committed result persists before an acknowledgement could return. Exact Execute retries are idempotent and final independent replay verifies three commands, two post-opening revisions and an empty journal. |
| Insufficient capacity | SQLite's per-connection page ceiling causes a genuine `SQLITE_FULL` at manual Save without filling a device. No new Saved root or partial revision appears, and the previous exact match draft can be reopened and saved normally. The original FULL error must survive auto-rollback. On the prior Phase 10D implementation, SQLite had already rolled back and an unconditional second rollback instead surfaced the generic "cannot rollback - no transaction is active" error. |
| Lock contention | Catalogue writer contention uses a real independent SQLite connection; the test shortens only the competing connection's wait. A busy result must leave no reservation; release followed by exact retry succeeds once. No production timeout or fallback is changed. |
| Multiple Runs | Two real loopback Admin processes share one generated catalogue, concurrently confirm the same pinned opening, then act on three distinct Czech-named careers under nested Unicode directories. No cross-Run Branch ID resolves. The same command ID in different Runs does not couple results. An outdated process must reject a stale write, later see the new exact draft, and retry an already-committed Execute without duplication. Hard process loss followed by fresh server startup preserves the isolated saved and draft positions. |
| Bad storage | A deliberately non-SQLite file in one closed, generated Run fails open without touching that file. Other Runs reopen and audit. The list is catalogue metadata, not an assurance that every file is currently healthy. Earlier linked/reparse/type and unsupported schema tests remain required. |
| Windows file sharing | A Windows-only test holds a real Win32 staging-file handle without delete sharing. A denied rename must leave no Ready file and retain the exact pending review; releasing the handle permits the same request to finish once. This test is intentionally skipped outside Windows. |

The tests use real generated L5, SQLite and (for the process isolation) the real
loopback HTTP app. No browser, externally accessible server, process-external
replay anchor, cross-machine migration, power-loss fault, or real filesystem
capacity failure is certified by this suite. Native package transfer tests
remain the responsibility of the existing checkpoint archive boundary; this
suite adds no parallel import or restore format.

## Run locally (Linux, or other existing supported checkout)

From the repository root with its locked Python dependencies installed:

```bash
PYTHONPATH=src:. python -m pytest -o addopts='' -q -rs \
  tests/api/test_gen2_managed_recovery.py \
  tests/experiment_gen2/test_managed_registry.py
```

Record the exact Git SHA/tree, OS, Python and `sqlite3.sqlite_version`, test
counts and paths classification (local filesystem, no content). This result
cannot stand in for NTFS. The Windows-only case must be reported as skipped
when local platform is Linux. Crash outcomes concern process loss, not an
unplugged drive or machine power loss.

## Authorized Windows run (not executed from Linux)

1. Use a short checkout path and a fresh checkout of the exact approved
   candidate tree on local NTFS. Use ordinary test-user rights and a
   demonstrably private inherited ACL. Do not select OneDrive, a network
   share, a junction/reparse point or a production/archived Run directory.
   Record the Windows/NTFS, Python and SQLite versions and long-path policy;
   don't change OS/registry/ACL policy from this procedure.
2. Install the same **Windows x64 Python 3.12** dependency closure already
   used by the repository. Check the actual embedded SQLite version before
   testing concurrent WAL activity. The official [SQLite WAL guidance](https://sqlite.org/wal.html#the_wal_reset_bug)
   describes upstream fixed versions 3.51.3 or later and documented backports
   3.50.7 and 3.44.6; use one of those or a release/vendor build whose
   backport you can verify. If you cannot, stop the concurrent process suite,
   record the missing platform gate and never generalize a passing single
   connection to two writers. WAL is same-host only.
3. Run this in PowerShell from the approved checkout root and keep the raw
   synthetic JUnit output for the operator. Every passed case must execute;
   a skip/fail/timeout is not acceptance. POSIX ownership checks correctly
   skip on Windows, where ACL inspection is a separate acceptance row.

```powershell
$ErrorActionPreference = 'Stop'
git rev-parse HEAD
git status --porcelain
$qa = Join-Path $env:LOCALAPPDATA ("SquashGen2-QA-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $qa | Out-Null
$volume = Get-Volume -DriveLetter ((Get-Item -LiteralPath $qa).PSDrive.Name)
if ($volume.FileSystem -ne 'NTFS' -or $volume.DriveType -ne 'Fixed') {
  throw 'This acceptance requires a fixed local NTFS volume'
}
Get-Acl -LiteralPath $qa | Format-List Owner,AccessToString
Get-ItemPropertyValue 'HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem' `
  -Name LongPathsEnabled -ErrorAction SilentlyContinue
# Stop here unless the operator has confirmed ACL and physical path ownership.
py -3.12 -m venv (Join-Path $qa 'venv')
if ($LASTEXITCODE) { throw 'Windows Python setup failed' }
$python = Join-Path $qa 'venv\Scripts\python.exe'
& $python -m pip install --only-binary=:all: --require-hashes `
  -r .github/requirements/windows-preview-win-amd64.lock.txt
if ($LASTEXITCODE) { throw 'Pinned dependency setup failed' }
& $python -m pip check
if ($LASTEXITCODE) { throw 'Windows dependency check failed' }
& $python -c 'import platform, sqlite3, sys; print(platform.platform(), sys.version, sqlite3.sqlite_version); v=sqlite3.sqlite_version_info; sys.exit(0 if v >= (3,51,3) or v in ((3,50,7),(3,44,6)) else 2)'
if ($LASTEXITCODE) { throw 'SQLite WAL correctness gate not verified; see the upstream backports note' }
$env:PYTHONPATH = "$(Join-Path $PWD 'src');$PWD"
$suite = @('tests/api/test_gen2_managed_recovery.py', 'tests/experiment_gen2/test_managed_registry.py')
# pytest may clear its basetemp: this must be a new child of this test-only root.
$short = Join-Path $qa 'pytest-krátká-cesta'
if (Test-Path -LiteralPath $short) { throw 'Do not reuse a basetemp directory' }
& $python -m pytest -o 'addopts=' -q -rs --basetemp $short `
  --junitxml (Join-Path $qa 'managed-recovery-short.xml') @suite
if ($LASTEXITCODE) { throw 'Managed native recovery on short NTFS path failed' }
```

4. **Separate long-path row.** Microsoft's [long path documentation](https://learn.microsoft.com/en-us/windows/win32/fileio/maximum-file-path-limitation)
   explains the usual MAX_PATH boundary and that both policy and the application
   opt-in matter. On an already authorized host with the required configuration,
   run the two filesystem-bound cases below under a longer freshly generated
   path. Inspect the longest actual generated career DB path; the pass counts
   as long path evidence only if the created file path exceeds 260 characters.
   If policies, Python distribution or filesystem blocks it, record a separate
   unsupported/failed long-path row, not a bypass or a general NTFS pass.

```powershell
$nested = Join-Path $qa 'Dlouhá cesta ke kariérám'
while ($nested.Length -lt 225) {
  $nested = Join-Path $nested 'Řetězec s českými znaky'
}
New-Item -ItemType Directory -Path $nested | Out-Null
$long = Join-Path $nested 'pytest-nová-kariéra'
if (Test-Path -LiteralPath $long) { throw 'Do not reuse a basetemp directory' }
& $python -m pytest -o 'addopts=' -q -rs --basetemp $long `
  --junitxml (Join-Path $qa 'managed-recovery-long.xml') `
  tests/api/test_gen2_managed_recovery.py `
  -k 'two_managed_processes or windows_sharing_denial'
if ($LASTEXITCODE) { throw 'Long NTFS path not accepted on this host' }
& $python -c 'from pathlib import Path; import sys; lengths=[len(str(p)) for p in Path(sys.argv[1]).rglob("career.sqlite")]; print("maximum observed career.sqlite path length", max(lengths, default=0)); sys.exit(0 if lengths and max(lengths) > 260 else 2)' $long
if ($LASTEXITCODE) { throw 'No generated career file past the MAX_PATH boundary was observed' }
```

5. **Permissions and low space remain separate.** A passing private-root test
   does not verify Windows ownership enforcement: the managed registry's
   runtime mode check is POSIX-specific. Record the test-user ACL of root,
   runs and final DB, and if an already-authorized separate low-privilege
   test account exists verify it cannot write within that test-only root.
   Never change ACLs on a real career. Win32 [rename/sharing rules](https://learn.microsoft.com/en-us/windows/win32/fileio/moving-and-replacing-files)
   are why the actual sharing-denial row matters. SQLite's [result code and transaction documentation](https://sqlite.org/rescode.html#full)
   distinguish FULL from a generic operation failure. The included page cap
   is safe and bounded, not actual NTFS disk or WAL volume exhaustion. An
   approved storage endurance run must use a separate dedicated capped
   synthetic test volume approved by its operator, never artificially fill
   the machine's system disk. No power-loss simulation is authorized here.

Collect exact SHA/tree, physical filesystem, Python/SQLite/Windows versions,
effective long-path state, observed path lengths, test pass/skip/fail counts,
ACL acceptance status and separately reasoned known limits. Share test
evidence without account-sensitive paths, directory data, raw careers or
credentials. Do not start hosted Actions to fill these platform gaps.
