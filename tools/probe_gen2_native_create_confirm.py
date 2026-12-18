"""Fresh-process paired native creation confirmation timing (generated World)."""

import argparse
import hashlib
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def _create(code, path, *, players, fingerprint=None):
    cmd = [
        sys.executable, "-m", "beta_engine.experiment_gen2.internal", "create", str(path),
        "--name", "Generated paired native confirmation probe", "--world", "official_fax_world",
        "--seed", "802", "--players", str(players), "--weeks", "52",
    ]
    if fingerprint is not None:
        cmd += ["--confirm", fingerprint]
    env = {**os.environ, "PYTHONHASHSEED": "0", "PYTHONPATH": str(code / "src")}
    for flag in (
        "SQUASH_GEN1_DATABASE_URL", "SQUASH_GEN2_CPP_CANONICAL",
        "SQUASH_GEN2_SERIAL_RESULT_BYTES", "SQUASH_GEN2_READ_V2",
    ):
        env.pop(flag, None)
    with tempfile.TemporaryFile() as logs:
        started = time.monotonic()
        child = subprocess.Popen(
            cmd, cwd=code, env=env, stdout=logs, stderr=subprocess.STDOUT,
        )
        _, status, usage = os.wait4(child.pid, 0)
        child.returncode = os.waitstatus_to_exitcode(status)
        elapsed = time.monotonic() - started
        logs.seek(0)
        output = logs.read()
    if child.returncode:
        raise RuntimeError(output.decode())
    return json.loads(output), {
        "wall_s": round(elapsed, 6), "cpu_s": round(usage.ru_utime + usage.ru_stime, 6),
        "peak_rss_kib": usage.ru_maxrss,
    }


def _bench(base, candidate, directory, players):
    snapshot = None
    samples = []
    preview, _ = _create(base, directory / "unused.sqlite", players=players)
    assert preview["preview_only"] and not any(directory.iterdir())
    pin = preview["preview_fingerprint"]
    for index, key in enumerate("ABBABAAB"):
        code = base if key == "A" else candidate
        path = directory / f"{index}.sqlite"
        report, metrics = _create(code, path, players=players, fingerprint=pin)
        assert not report["preview_only"] and report["preview_fingerprint"] == pin
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        disk = path.stat().st_size
        assert not any(path.with_name(path.name + suffix).exists() for suffix in ("-wal", "-shm", "-journal"))
        if snapshot is None:
            snapshot = report, digest, disk
        else:
            assert (report, digest, disk) == snapshot, "Reviewed genesis, exact disk bytes or identity changed"
        samples.append({"arm": key, **metrics})
    return {
        "samples": samples,
        "medians": {key: {
            metric: statistics.median(sample[metric] for sample in samples if sample["arm"] == key)
            for metric in ("wall_s", "cpu_s", "peak_rss_kib")
        } for key in ("A", "B")},
        "players": players, "preview_fingerprint": pin, "root": snapshot[0]["root"],
        "db_sha256": snapshot[1], "db_bytes": snapshot[2],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, type=Path)
    parser.add_argument("--candidate", required=True, type=Path)
    parser.add_argument("--temp-root", required=True, type=Path)
    parser.add_argument("--players", default=256, type=int, choices=(8, 256))
    args = parser.parse_args()
    base, candidate = args.base.resolve(strict=True), args.candidate.resolve(strict=True)
    if base == candidate:
        parser.error("Use two independent checkouts")
    with tempfile.TemporaryDirectory(dir=args.temp_root, prefix="paired-native-create-") as directory:
        print(json.dumps(_bench(base, candidate, Path(directory), args.players), sort_keys=True))


if __name__ == "__main__":
    main()
