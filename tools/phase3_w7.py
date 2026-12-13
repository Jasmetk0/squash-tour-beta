"""Instrument real unchanged W7, including replay to create a detached proof on this host."""
from contextlib import closing, ExitStack, contextmanager
import json
from pathlib import Path
import resource
import secrets
import socket
import sqlite3
import subprocess
import sys
import time
from unittest.mock import patch
from urllib.error import URLError

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2 import edition_proof as ep
from beta_engine.experiment_gen2.l5store import L5Store
from tools.gen2_fax_w2 import request
from tools.gen2_fax_w7 import RUN, BRANCH, sha
from tools.verify_fax_stack import inspect_evidence

SOURCE = Path("fax-verification/seed.db").resolve()
PRIVATE = Path("private").resolve()
PROOF = ep.LocalProof(PRIVATE / "secret", PRIVATE / "proof")
INPUT = "c4b251085ad4ef7f1122a7a9282cbcb941501e181037676784f542998d4bbfb3"
EXPECTED = ("d24c8eba23677cbbfe3abb4139434b764790041e445bcc99e60da01cae2e99ef",
            "2a0003928cdcd4b66d79a70bc84a04c7cd3bccaa97a6d01c060f9ad07bc0f7d2")


def metrics():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.perf_counter(), time.process_time() + usage.ru_utime + usage.ru_stime


def end(start):
    elapsed = metrics()
    return dict(wall=elapsed[0]-start[0], cpu=elapsed[1]-start[1],
                rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                child_peak_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)


def issue():
    PRIVATE.mkdir(mode=0o700)
    PROOF.key.write_bytes(secrets.token_bytes(32))
    PROOF.key.chmod(0o600)
    def timed(label):
        original = getattr(ep, label)
        def run(*args, **kwargs):
            start = metrics()
            result = original(*args, **kwargs)
            print("ISSUE_PHASE", label, json.dumps(end(start)), flush=True)
            return result
        return run
    start = metrics()
    with ExitStack() as stack:
        for name in ("replay_audit", "audit_checkpoint", "binding", "_project"):
            stack.enter_context(patch.object(ep, name, timed(name)))
        store = stack.enter_context(closing(L5Store(SOURCE, run_id=RUN)))
        audit = PROOF.issue(store, RUN, BRANCH)
        assert audit["steps"] == 54 and audit["revisions"] == 21 and audit["anchor"] == "not-used"
    print("ISSUE_DONE", json.dumps(dict(audit=audit, size=PROOF.proof.stat().st_size,
                                        db_bytes=SOURCE.stat().st_size, **end(start))), flush=True)


@contextmanager
def serve(verified):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    module = "verified_admin" if verified else "internal"
    command = [sys.executable, "-m", "beta_engine.experiment_gen2." + module, "serve",
               str(SOURCE), "--run", RUN, "--branch", BRANCH, "--port", str(port)]
    if verified:
        command += ["--key", str(PROOF.key), "--proof", str(PROOF.proof)]
    child = subprocess.Popen(command)
    base = f"http://127.0.0.1:{port}"
    try:
        until = time.monotonic() + 120
        while child.poll() is None and time.monotonic() < until:
            try:
                assert request(base + "/health", 200)["engine"] == "gen2"
            except URLError:
                time.sleep(0.05)
                continue
            yield base + f"/admin/runs/{RUN}/branches/{BRANCH}/calendar-tour"
            return
        raise AssertionError("Server startup failed")
    finally:
        if child.poll() is None:
            child.terminate()
            child.wait(timeout=45)


def inspect(verified):
    start = metrics()
    with serve(verified) as url:
        opened = end(start)
        mark = metrics()
        view = request(url, 200)
        first = end(mark)
        ready = end(start)
        mark = metrics()
        for _ in range(3):
            assert request(url, 200) == view
        warm = end(mark)
        checked = inspect_evidence(view)
        assert (checked["evidence_hash"], checked["contributions_hash"]) == EXPECTED
        assert checked["matches"] == 344 and checked["slots"] == 46 and checked["results"] == 352
        assert view["saved"] and len(view["players"]) == 1000
        assert "saved_draw_required:FAX-ACCEPT-WT-009" in view["transition_blockers"]
        assert "saved_draw_required:FAX-ACCEPT-WT-010" in view["transition_blockers"]
    total = end(start)
    return dict(verified=verified, open_seconds=opened["wall"], first_get_seconds=first["wall"],
                open_and_get_seconds=ready["wall"], warm_seconds=warm["wall"]/3,
                view_hash=canonical_hash(view), **total)


def damage():
    from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError

    with closing(L5Store(SOURCE, run_id=RUN)) as store:
        with PROOF.open(store, RUN, BRANCH) as (runtime, reader):
            head = store.branch_head(RUN, BRANCH)
            view = reader.attach(runtime, {"edition_evidence": {}, "contributions": {}})
            assert (canonical_hash(view["edition_evidence"]), canonical_hash(view["contributions"])) == EXPECTED
            with closing(sqlite3.connect(SOURCE)) as writer, writer:
                for name in ("tour.editions", "tour.results", "cp.events"):
                    digest = runtime.closed[name].element_digests(runtime.sink)[0]
                    assert writer.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (b"tamper", digest)).rowcount == 1
            assert store.branch_head(RUN, BRANCH) == head
            try:
                reader.attach(runtime, {"edition_evidence": {}, "contributions": {}})
            except G2ConflictError as exc:
                print("REFUSED external writes at the same head", str(exc))
            else:
                raise AssertionError("Warm inspection accepted a corrupt source")
    with closing(L5Store(SOURCE, run_id=RUN)) as store:
        try:
            with PROOF.open(store, RUN, BRANCH):
                raise AssertionError("Cold inspection accepted a corrupt source")
        except (G2IntegrityError, G2ConflictError) as exc:
            print("REFUSED cold read at the same head", str(exc))


def main(mode):
    assert sha(SOURCE) == INPUT
    if mode == "damage":
        return damage()
    if mode == "issue":
        issue()
    else:
        result = inspect(mode.startswith("proof"))
        print("MEASURE", mode, json.dumps(result), flush=True)
        Path(f"fax-verification/{mode}.json").write_text(json.dumps(result, indent=2))
    assert sha(SOURCE) == INPUT


if __name__ == "__main__":
    main(sys.argv[1])
