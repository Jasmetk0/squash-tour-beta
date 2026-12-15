"""Play fresh second-season editions with the existing Saved v2 and L5 HTTP paths."""

import argparse
import gzip
import json
import os
import platform
import resource
import sqlite3
import subprocess
import sys
import time
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from hashlib import file_digest
from pathlib import Path
from types import SimpleNamespace

from edition_checks import equal

from tests.api import gen2_season_pair as pair
from tests.api import test_native_season_archive_wide as wide
from tests.api.test_gen2_internal import TOUR, call, invoke, serve
from tests.api.test_saved_revision_history_api import _request

PIN = "72c4602a4be85dae75602747ee0a2aecc2955d00"
REFERENCE = {
    "dry-boundary.json": "3d36b91a9e53027451e1c6aa77ea156ebf5b10c8a1c8c5c482f2de032a453c3d",
    "source.json": "0f58a59802e255d549964be046306677f34186af510a665e2e7c9d0da7b489a5",
    "seed.db": "f1d6cad51959b3c25ea975ef62880e725f0192eae5d8d1d4ffd32c4f2619aef7",
    "dry-v2.db": "aa8cd84c0de059f9a51b44dc2129784cec46835e7a1932a6d5fab70b779a63c0",
    "dry-l5.db": "4956ddf27b7aee28d61784c270e11359c5d8a8d4d2df4622623193b25bc99ecf",
}
ARMS = ("stock", "ledger")
ACTIONS = (
    pair.TourOperation("next-slot", "s2-a-slot-1"),
    pair.TourOperation("next-slot", "s2-a-slot-2"),
    pair.TourOperation("confirm-result", "s2-a:confirm", "s2-a"),
    pair.TourOperation("confirm-result", "s2-b:confirm", "s2-b"),
    pair.TourOperation("transition", "s-1-w5"),
)


def sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def dump(path, body):
    with path.open("x", encoding="utf-8") as f:
        json.dump(body, f, indent=2, allow_nan=False)
        f.write("\n")


def fingerprint(directory):
    """Read files as bytes only. Never attach an external database to SQLite."""
    result = {}
    for name, expected in REFERENCE.items():
        path = directory / name
        assert not path.is_symlink() and sha(path) == expected, name
        result[name] = expected
        if not name.endswith(".db"):
            continue
        for suffix in ("-wal", "-journal", "-shm"):
            sidecar = directory / (name + suffix)
            assert not sidecar.is_symlink()
            try:
                size = sidecar.stat().st_size
            except FileNotFoundError:
                result[sidecar.name] = None
                continue
            if size and suffix != "-shm":
                raise ValueError(
                    "The reference must have no pending WAL or rollback journal"
                )
            result[sidecar.name] = {"bytes": size, "sha256": sha(sidecar)}
    return result


def verify_standalone(path, expected):
    equal(sha(path), expected)
    for suffix in ("-wal", "-journal"):
        other = Path(str(path) + suffix)
        if other.exists() and other.stat().st_size:
            raise ValueError("Source file has an active SQLite sidecar")


def private_start(work, reference):
    if not reference:
        db, initial = pair.prepare_pair(work)
        with pair.servers(db) as urls:
            _, result = pair.play_to_boundary(urls, initial)
        return (
            db,
            initial["saved_head_revision_id"],
            tuple(step.saved for step in result),
        )
    for name, expected in REFERENCE.items():
        target = work / name
        with target.open("xb") as fp:
            fp.write((reference / name).read_bytes())
        assert sha(target) == expected
    initial = json.loads((work / "source.json").read_bytes())
    result = json.loads((work / "dry-boundary.json").read_bytes())["boundary"]
    db = pair.Databases(
        work / "dry-v2.db", work / "dry-l5.db", work / "seed.db", REFERENCE["seed.db"]
    )
    return db, initial["saved_head_revision_id"], tuple(step[-1] for step in result)


@contextmanager
def trace(work, stage, arm, url):
    """Observe only the existing client. No patched services or generated responses."""
    assert sys.getprofile() is None
    rows = []

    def record(frame, event, response):
        if (
            event == "return"
            and frame.f_code is _request.__code__
            and response is not None
        ):
            args = frame.f_locals
            assert args["url"].startswith(url)
            status, body = response
            rows.append(
                [args["method"], args["url"][len(url) :], status, args["payload"], body]
            )

    try:
        sys.setprofile(record)
        yield
    finally:
        sys.setprofile(None)
        with gzip.open(
            work / f"{stage}-{arm}.json.gz", "xt", compresslevel=1
        ) as stream:
            json.dump(rows, stream, separators=(",", ":"), allow_nan=False)
        if rows:
            method, route, status, _, body = rows[-1]
            print(stage, arm, len(rows), status, flush=True)
            if status >= 400:
                dump(
                    work / "rejection.json",
                    {
                        "stage": stage,
                        "arm": arm,
                        "method": method,
                        "route": route,
                        "status": status,
                        "response": body,
                    },
                )


def plan(work, db, boundary):
    ends = []
    with pair.servers(db) as urls:
        start = pair.reopen(urls, boundary)
        pair.assert_parity(*start)
        equal(start[0], boundary[0])
        equal(start[1], dict(boundary[1], draft_version=0))
        for label, url in zip(ARMS, urls, strict=True):
            visited = []
            with trace(work, "plan", label, url):
                names = wide.plan_second_season(
                    SimpleNamespace(base_url=url.removesuffix(TOUR)), 6, visited
                )
                assert names == ("s2-a", "s2-b") and visited == [(1, 2), (1, 3), (1, 4)]
                ends.append(call("GET", url, 200))
    assert ends[0]["checkpoint_fingerprint"] == ends[1]["checkpoint_fingerprint"]
    return tuple(ends)


def migrate_again(work, stock, head):
    """Separately test an L5 that inherits the exact two S2 draws and their IDs."""
    snapshot, control = work / "drawn.db", work / "remigrated.db"
    with (
        closing(
            sqlite3.connect(stock.resolve().as_uri() + "?mode=ro", uri=True)
        ) as src,
        closing(sqlite3.connect(snapshot)) as dst,
    ):
        src.backup(dst)
        assert dst.execute("PRAGMA quick_check").fetchall() == [("ok",)]
    digest = sha(snapshot)
    verify_standalone(snapshot, digest)
    result = subprocess.run(
        invoke("migrate", snapshot, control, *pair.IDENTITY, "--saved-head", head),
        timeout=240,
        text=True,
        capture_output=True,
        check=False,
    )
    verify_standalone(snapshot, digest)
    dump(
        work / "migration.json",
        {"head": head, "sha256": digest, "exit": result.returncode},
    )
    if result.returncode:
        dump(
            work / "remigration-error.json",
            {
                "exit": result.returncode,
                "stderr": result.stderr,
                "published": control.exists(),
            },
        )
        return None
    assert json.loads(result.stdout)["revision_id"] == head
    return control


def play(work, label, url, current):
    with trace(work, "play", label, url):
        equal(call("GET", url, 200), current)
        for operation in ACTIONS:
            print(label, operation.name, flush=True)
            current = pair.commit(url, current, operation).saved
    return current


def replay(file, root, head, steps, revisions):
    result = subprocess.run(
        invoke("audit", file, *pair.IDENTITY),
        check=True,
        capture_output=True,
        timeout=300,
        text=True,
    )
    report = json.loads(result.stdout)
    assert report["started_at"] == root and report["head"] == head
    assert report["anchor"] == "not-used"
    assert (report["steps"], report["revisions"]) == (steps, revisions)
    return report


def run(work, reference):
    db, root, boundary = private_start(work, reference)
    verify_standalone(db.seed, db.seed_sha256)
    original = pair.verify_history(db, boundary)
    assert original["closed_seasons"] == [0] and original["life_health_weeks"] == 7
    print("S2W1", original["checkpoint"], flush=True)
    drawn = plan(work, db, boundary)
    control = migrate_again(work, db.stock, pair.heads(drawn)[0])
    with pair.servers(db) as urls:
        reopened = pair.reopen(urls, drawn)
        played = tuple(
            play(work, label, url, current)
            for label, url, current in zip(ARMS, urls, reopened, strict=True)
        )
    with pair.servers(db) as urls:
        final = pair.reopen(urls, played)
        equal(final[0], played[0])
        equal(final[1], dict(played[1], draft_version=0))
    data = {
        "root": root,
        "seed": db.seed_sha256,
        "boundary": original,
        "databases": {
            "stock": db.stock.name,
            "ledger": db.ledger.name,
        },
    }
    data["replay"] = {"ledger": replay(db.ledger, root, pair.heads(final)[1], 23, 19)}
    dump(work / "primary.json", data)
    if control:
        with serve(control, *pair.IDENTITY) as (base, health):
            assert health["engine"] == "gen2"
            url = base + TOUR
            initial = call("GET", url, 200)
            for key in (
                "saved_head_revision_id",
                "checkpoint_fingerprint",
                "edition_evidence",
                "players",
            ):
                equal(initial[key], drawn[0][key])
            saved = play(work, "control", url, initial)
        with serve(control, *pair.IDENTITY) as (base, _):
            assert saved["draft_version"] > 0
            equal(call("GET", base + TOUR, 200), dict(saved, draft_version=0))
        data["databases"]["control"] = control.name
        data["replay"]["control"] = replay(
            control, pair.heads(drawn)[0], saved["saved_head_revision_id"], 5, 5
        )
    verify_standalone(db.seed, db.seed_sha256)
    dump(work / "capture.json", data)


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--reference", type=Path, help="Optional archived, fixed S2W1 input directory"
    )
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    root = Path.cwd()
    assert Path(pair.__file__).resolve() == root / "tests/api/gen2_season_pair.py"
    assert not git("status", "--porcelain")
    assert not git("diff", "--name-only", PIN, "HEAD", "--", ".", ":!docs")
    flags = {
        k: v
        for k, v in os.environ.items()
        if k.startswith(("BETA_ENGINE_", "SQUASH_", "GLOBAL_SLOT_", "G2_", "SAVED_V2_"))
    }
    if flags != {"BETA_ENGINE_MATCH_WORKERS": "0"}:
        raise ValueError("Set only BETA_ENGINE_MATCH_WORKERS=0 among engine options")
    work = args.output.resolve()
    work.mkdir(mode=0o700)
    start = time.monotonic()
    reference = args.reference
    source = fingerprint(reference) if reference else None
    receipt = {
        "checkout": git("rev-parse", "HEAD"),
        "source": PIN,
        "tree": git("rev-parse", "HEAD^{tree}"),
        "scripts": {p.name: sha(p) for p in Path(__file__).parent.glob("*.py")},
        "reference": source,
        "start": datetime.now(UTC).isoformat(),
        "python": platform.python_version(),
        "sqlite": sqlite3.sqlite_version,
        "platform": platform.platform(),
        "affinity": sorted(os.sched_getaffinity(0)),
        "settings": flags,
        "lock_sha256": sha(root / ".github/requirements/fast-ci-linux.lock.txt"),
    }
    try:
        run(work, reference)
    finally:
        receipt["elapsed_s"] = time.monotonic() - start
        for label, who in (
            ("main", resource.RUSAGE_SELF),
            ("waited_children", resource.RUSAGE_CHILDREN),
        ):
            usage = resource.getrusage(who)
            receipt[label] = {
                name: getattr(usage, "ru_" + name)
                for name in ("utime", "stime", "maxrss", "inblock", "oublock")
            }
        if reference:
            assert fingerprint(reference) == source
            receipt["external_source_unchanged"] = True
        assert (
            not git("status", "--porcelain")
            and git("rev-parse", "HEAD") == receipt["checkout"]
        )
        dump(work / "environment.json", receipt)


if __name__ == "__main__":
    main()
