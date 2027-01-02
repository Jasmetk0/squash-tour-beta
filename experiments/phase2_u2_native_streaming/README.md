# U2 · Offline lossless history laboratory · #2498

**Single Linux run PASS on `10c5753e` · integration HOLD. Keep stock.**
The owner approved one Ubuntu 24.04 job. The authorization has been used.
[Results](RESULTS.md) · [exit ledger and measurements](evidence/actions-53292610624.json)
· [resume](RESUME.md) · [format](FORMAT.md) · [live checkpoints](https://github.com/Jasmetk0/squash-tour-beta/issues/2498#issuecomment-8293203934).
The subsequent [bounded selection candidate](RESUME.md) has no Python or native
execution evidence. Do not retry the workflow.

## Reproduction on a dedicated Linux Codex Cloud executor

Use one idle cloud host and one command at a time. Never use a user's PC or
GitHub Actions. No package installation, production data or feature switches.
Requires the existing I1 Python 3.11+ environment, SQLite with dbstat,
zlib headers, Bash, git, coreutils and at least one GCC/Clang C++17 toolchain
for the native cases. The Python reference and converter do not need a compiler.
Keep at least 4 GiB free under TMPDIR for the test runner. Use a private
directory outside Git. Keep the fixture owner, both repositories and all
input files quiescent. Never ingest an untrusted file.

Start in the clean U2 checkout. If the pristine I1 and X objects are already
present, omit the fetch. If an I1 worktree already exists, use its absolute
path instead of creating another. Fetching is read-only on the remote.

```bash
set -euo pipefail
umask 077
export U2="$PWD/experiments/phase2_u2_native_streaming"
export U="$PWD/experiments/phase2_u_lossless_footprint"
export PYTHONDONTWRITEBYTECODE=1 GIT_OPTIONAL_LOCKS=0
unset U_NATIVE U_ENCODER U2_LIBRARY
LAB=$(mktemp -d)
git fetch --no-tags origin coord/phase2-I-integration lab/phase2-X-storage-physical
git worktree add --detach "$LAB/i1" 836e2281ea38ac667b2d9be35febacff4c8d0d9d
cd "$LAB/i1"
export PYTHONPATH="$U:$PWD/src:$PWD"
```

Prefer already verified closed X/I1 copies. Point D to their private directory
and set SHA61 and SHA52 from the independent receipts. For the exact U files
those are the two `main_sha256` values in
[W61](../phase2_u_lossless_footprint/evidence/w61.json) and
[W52](../phase2_u_lossless_footprint/evidence/w52.json).
If both are absent, this generates the tiny scenarios only. If one is absent,
run the corresponding single builder in a new private directory and retain
the existing verified copy. No full season, FAX5 rerun or new ATP collection.

```bash
export D="$LAB/generated"
mkdir "$D"
for w in 61 52; do
  (ulimit -Sv 2097152; ulimit -Sf 524288; timeout 600 python -B "$U/fixtures.py" "$D" "$w") > "$D/generated-$w.json"
done
sha256sum "$D/w61.sqlite" "$D/w52.sqlite" > "$D/origin.sha256"
export SHA61=$(awk 'NR==1 {print $1}' "$D/origin.sha256")
export SHA52=$(awk 'NR==2 {print $1}' "$D/origin.sha256")
```

Preserve these first receipts separately. A new hash means a separate
regenerated series. Matching aggregate counts alone cannot prove provenance.
The runner checks engine location and revision, fixture identity, counts and
the unchanged U subtree. Each invocation writes an isolated temporary output
directory with stdout, stderr, revision, tool versions and an exit ledger.
Only reviewable aggregates belong in the repository. Treat a timeout or
missing report as incomplete. Inspect failed stderr privately before retry.

```bash
bash "$U2/reproduce.sh" check
bash "$U2/reproduce.sh" proof
bash "$U2/reproduce.sh" timing
bash "$U2/reproduce.sh" profile
bash "$U2/reproduce.sh" synthetic 1
```

Inspect time, RSS, PSS and disk headroom before each larger series.
Advance through `synthetic 32` and `synthetic 100` on held-out objects.
`synthetic 1024` is optional only with demonstrated headroom and an
unanswered scaling question. A larger run has one candidate per invocation
of the inner harness. The script runs them serially. Do not mix profiles,
hosts, compilers or regenerated inputs in a pair.

* [Encoder](encoder/README.md) and [decoder](decoder/README.md) describe
  the ABI, capacity checks and the separate GCC/Clang sanitizer executables.
  `decoder/check.py` returns 2 if neither compiler exists. Missing MSVC is
  NOT RUN. The JS checks below are separate from compiler acceptance.
* [Codec benchmark](bench/README.md) compares stock, original U Python UC4,
  native UC4 and adaptive UA1. Native counters time scan, selection,
  separation, compression, reserve, inflate, dictionary and reconstruction.
  Python CPU and allocation profiles, SQLite lookup, verified decode,
  exact envelope restoration and boundary copies are part of the assessment.
* `closed.py paired` measures full-file A/A and balanced ABBA/BAAB stock
  versus UC4 and stock versus UA1. It compares with both the original file
  and a same-path stock copy. Includes preflight, graph, per-object checks,
  indexing, fsync, publish and reverse conversion. Each operation gets a
  fresh interpreter. The wall timer inside the CLI excludes interpreter
  startup. Parent elapsed time includes it. RSS/PSS, cgroup and work space
  are sampled at about 25 ms. Peak sampling can miss brief journals.
  I/O from /proc includes monitoring and waited children. No cold-cache claim.
* `closed.py proof` requires one independently verified hit and runs the
  [pinned U oracle](../phase2_u_lossless_footprint/ORACLE.md) against stock,
  wide and adaptive reconstructions. Compare all SQLite values, typed
  inventory, canonical bytes, original envelopes, all checkpoints, branch
  heads, command traces and new match details. Require zero differently
  repacked bodies both before and after the continuation. A green codec
  test cannot substitute for this run.

## Individual CLI operations

Use the same clean I1 shell. Set LIB to an absolute, trusted build only.
Omit `--library "$LIB"` for compiler-free use. The single-body operation
uses independent identities from an already verified index and returns
metadata only. Keep the archive SHA-256 separately after each pack.

```bash
OUT=$(mktemp -d)
LIB="$OUT/u2.so"
(ulimit -Sv 2097152; timeout 120 g++ -std=c++17 -Wall -Wextra -Werror -pedantic -O3 \
    -shared -fPIC -fvisibility=hidden "$U2/encoder/encode.cpp" "$U2/decoder/decode.cpp" -lz -o "$LIB")
python -B "$U2/transcode.py" plan "$D/w61.sqlite" "$SHA61"
python -B "$U2/transcode.py" scan "$D/w61.sqlite" "$SHA61" "$OUT/original.idx"
python -B "$U2/transcode.py" --library "$LIB" pack "$D/w61.sqlite" "$SHA61" "$OUT/history.u2" --mode wide > "$OUT/pack.json"
receipt=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha256"])' "$OUT/pack.json")
python -B "$U2/transcode.py" scan "$OUT/history.u2" "$receipt" "$OUT/history.idx" > "$OUT/index.json"
read -r key frame envelope < <(python - "$OUT" <<'PY'
from pathlib import Path
import hashlib, json, sqlite3, sys
d = Path(sys.argv[1])
p = d / "history.idx"
with p.open("rb") as f:
    if hashlib.file_digest(f, "sha256").hexdigest() != json.loads((d/"index.json").read_text())["manifest_sha256"]:
        raise ValueError("manifest changed")
db = sqlite3.connect(p.as_uri()+"?mode=ro&immutable=1", uri=True)
print(*db.execute("SELECT digest,frame_sha,envelope_sha FROM objects ORDER BY raw_bytes DESC,digest LIMIT 1").fetchone())
db.close()
PY
)
python -B "$U2/transcode.py" inspect "$OUT/history.u2" "$key" "$frame" "$envelope"
python -B "$U2/transcode.py" unpack "$OUT/history.u2" "$receipt" "$OUT/rebuilt.sqlite"
```

Use a new name per operation. To resume an interrupted pack or unpack, add
`--resume` to the same invocation, retaining the exact source, mode, receipt,
build, destination and private stage. Leave the original untouched. Existing
outputs and sidecars are refused. A failed stage may remain for diagnosis.
An operator must identify its owner before any cleanup. No migration.

## Resource bounds

The converter admits at most 512 MiB per file, 120,000 bodies, 200,000 stock
rows, 2,048 branches and 2,048 revisions. The three U2 keys are additional.
At most 16 MiB per raw object, 17 MiB per stored body and 1 GiB total raw.
The frame API permits larger individual records than this I1 adapter.
There is a 16 MiB aggregate budget per branch, revision and metadata table,
plus the three private keys. Cap role visits and segment links at two million
each, cumulative graph metadata at 128 MiB. The admission proxy
`raw_bytes × (16 + 2 × revisions)` is capped at 64 GiB. CPU and elapsed
limits are separate. The CLI caps address space at 2 GiB and time at
600 s by default, at most 900 s. Reserve 1,088 MiB for stage and journal,
plus 64 MiB free margin. A manifest gets a 64 MiB file limit, with 144 MiB
reserved. Smaller disk budgets are refused. The proof runner uses tiny
inputs only, a 3 GiB sampled work cap and a 5 GiB process tree ceiling.

Streaming cursors and native blocks bound the transfer. Python SQLite,
canonical verification and envelope comparison can materialize one whole
object and several temporary copies. CP-005 and I1 additionally retain bounded
graph and role indexes. Constant total RSS has not been demonstrated.

## Recheck portable calculations if Node is already available

```bash
cd "$U2"
node capacity.cjs | diff -u evidence/capacity.json -
node baseline.cjs | diff -u evidence/baseline.json -
node encoder/model.cjs | diff -u evidence/model.json -
node vectors.cjs | diff -u evidence/vectors.json -
node check_vectors.cjs
```
