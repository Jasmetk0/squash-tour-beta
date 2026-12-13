"""Same-host process comparison, using the #2161 driver and #2096 schedule."""
import hashlib
import json
import os
from collections import Counter
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time

ROOT = Path.cwd()
WORK = ROOT / "work"
D = ROOT / "hybrid"
C = ROOT / "serial"
WINDOWS = sys.platform == "win32"
LIMIT = 53
PLAYERS = 128
SEGMENTS = [13, 13, 13, 10, 4, 0]


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def digest(values):
    return hashlib.sha256(json.dumps(values, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def setup():
    WORK.mkdir()
    original = D / "tools/gen2_controlled_bench/segment.py"
    source = original.read_text(encoding="utf-8")
    assert original.read_bytes() == (C / "tools/gen2_controlled_bench/segment.py").read_bytes()
    script = (ROOT / "schedule/scripts/experiment_gen2_season.py").read_text(encoding="utf-8")
    # Windows lacks resource. Use the same self CPU clock and report its OS peak
    # working set in KiB. No child CPU measurement is claimed in this serial run.
    source = source.replace("import resource\n", "from portable_rss import peak_kib\n")
    source = source.replace("resource.getrusage(resource.RUSAGE_SELF).ru_maxrss", "peak_kib()")
    source = source.replace("    children = resource.getrusage(resource.RUSAGE_CHILDREN)\n", "")
    source = source.replace("child_cpu=children.ru_utime + children.ru_stime", "child_cpu=None")
    assert "resource." not in source
    source = source.replace('pool=dict(self.pool.stats) if self.pool else {})',
                            'pool=dict(self.pool.stats) if self.pool else {}, native=dict(self.store.serial_encoding_stats))')
    source = source.replace('report=replay, pool=', 'report=replay, native=dict(store.serial_encoding_stats), pool=')
    assert source.count("native=dict(") == 2
    source = source.replace('inspected=inspected["checkpoint_fingerprint"]',
                            'view_digest=digest(inspected), inspected=inspected["checkpoint_fingerprint"]')
    # Adapt only our disposable fixture. Keep both pinned checkouts intact.
    api_import = "from tests.api.test_saved_revision_history_api import ApiServer"
    assert source.count(api_import) == 1
    source = source.replace(api_import, "from platform_fixture import managed_server as ApiServer")
    shutil.copyfile(ROOT / "probe/tools/platform_fixture.py", WORK / "platform_fixture.py")
    (WORK / "segment.py").write_text(source, encoding="utf-8")
    # The imported _Driver methods never call the Linux-only diagnostic functions.
    if WINDOWS:
        script = script.replace("\nimport resource\n", "\n")
    (WORK / "experiment_gen2_season.py").write_text(script, encoding="utf-8")
    shutil.copyfile(ROOT / "probe/tools/portable_rss.py", WORK / "portable_rss.py")
    print("HOST", platform.platform(), platform.machine(), sys.version, "CPUs", os.cpu_count(),
          "segment", sha(original), "instrumented", sha(WORK / "segment.py"), flush=True)
    for tree in (C, D):
        print("SOURCE", tree.name, subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=tree, text=True).strip())


def launch(tree, mode, database, label, offset, count, prepare=False):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "BETA_ENGINE_", "SQUASH_GEN2_"))}
    env.update(PYTHONHASHSEED="0", PYTHONUTF8="1", BETA_ENGINE_MATCH_WORKERS="0",
               BETA_ENGINE_NEW_RUN_SAVED_STORAGE="saved_v2", PYTHONPATH=os.pathsep.join(map(str, (tree / "src", tree))),
               G2_L5="1", G2_SHARE="1", G2_INCR="1", G2_K27="1", G2_SERIAL_RESULT_BYTES="1",
               G2_PARALLEL="0", G2_SLOT_RANKING="0", G2_CPP_CANONICAL=mode)
    path = WORK / f"{label}-{offset}.jsonl"
    args = [sys.executable, "-u", str(WORK / "segment.py"), "prepare" if prepare else "segment", str(database),
            "--weeks", str(count), "--offset", str(offset), "--population", str(PLAYERS), "--width", "52",
            "--editions", "2", "--size", "8"]
    start = time.perf_counter()
    with path.open("xb") as file:
        subprocess.run(args, cwd=tree, env=env, stdout=file, check=True)
    elapsed = time.perf_counter() - start
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.startswith('{"op":')]
    print("PROCESS", label, tree.name, mode, offset, count, elapsed, flush=True)
    if prepare:
        assert len(rows) == 1 and rows[0]["op"] == "source"
    else:
        expected = ["week"] * count if count else ["restart_inspect", "replay"]
        assert [x["op"] for x in rows] == ["open", *expected, "closed"]
        natives = [x["native"] for x in rows if "native" in x]
        assert natives and not any(x.get("pool") for x in rows)
        calls = natives[-1].get("calls", 0)
        assert bool(calls) == (mode in {"on", "verify"}), (label, mode, calls)
        if mode == "verify":
            assert natives[-1]["verified"] == calls
    return rows, elapsed


def trial(label, tree, modes, seed):
    database = WORK / f"{label}.sqlite"
    shutil.copyfile(seed, database)
    assert sha(database) == sha(seed)
    trace, opens, cpu, peak, native = [], [], 0.0, 0, Counter()
    elapsed = 0.0
    offset = 0
    for count, mode in zip(SEGMENTS, modes, strict=True):
        rows, duration = launch(tree, mode, database, label, offset, count)
        if trace:
            assert rows[0]["logical"] == trace[-2]["logical"] and rows[0]["root"] == trace[-2]["root"]
        trace.extend(rows)
        offset += count
        elapsed += duration
        opens.append(rows[0]["wall"])
        cpu += rows[-1]["parent_cpu"]
        peak = max(peak, rows[-1]["parent_hwm_kib"])
        native.update(rows[-2]["native"])
    weeks = [x for x in trace if x["op"] == "week"]
    assert len(weeks) == LIMIT
    assert trace[0]["logical"]["week"] == [0,4] and weeks[-1]["logical"]["week"] == [1,5]
    assert trace[-2]["report"]["anchor"] == "not-used"
    cmds = sum(len(x["commands"]) for x in weeks)
    saved = sum(len(x["saved"]) for x in weeks)
    matches = sum(len(x["matches"]) for x in weeks)
    assert trace[-2]["report"]["steps"] == cmds and trace[-2]["report"]["revisions"] == saved and matches > 0
    totals = Counter()
    for row in weeks:
        totals.update(row["times"])
    contract = [{k: row[k] for k in ("op", "logical", "root", "view_digest", "inspected", "commands",
                                    "matches", "saved", "report") if k in row} for row in trace]
    result = dict(label=label, inputs=sha(seed), contract_sha=digest(contract), start=trace[0]["logical"]["week"],
                  end=weeks[-1]["logical"]["week"], commands=cmds, saves=saved, matches=matches,
                  db_bytes=database.stat().st_size, peak_db_wal_bytes=max(x["db_wal_bytes"] for x in weeks),
                  wall=elapsed, cpu=cpu, peak_kib=peak, times=totals, opens=opens, modes=modes, native=native,
                  play=sum(x["wall"] for x in weeks), restart_inspect=trace[-3]["wall"], replay=trace[-2]["wall"])
    print("MEASURED", json.dumps(result, sort_keys=True), flush=True)
    return contract


def main():
    setup()
    seed = WORK / "base.sqlite"
    launch(D, "off", seed, "base", 0, 0, prepare=True)
    # Unpatched buuk cannot open its OpenSSL dependency on Windows.
    control = trial("S" if WINDOWS else "C", D if WINDOWS else C, ["off"] * 6, seed)
    candidate = trial("D", D, ["on"] * 6, seed)
    assert control == candidate
    print("PAIRED", digest(candidate), flush=True)
    switched = trial("X", D, ["verify", "off", "on", "off", "verify", "off"], seed)
    assert switched == control
    print("ALL_VERIFIED", digest(control), flush=True)


if __name__ == "__main__":
    main()
