"""Independent replay, proof issuance and invalidation on a real Gen II prefix."""

from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
from unittest.mock import patch

import pytest

from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_calendar_tour_flow import inspect
from tests.api.test_gen2_closed_editions import _publish, _step
from tests.api.test_gen2_internal import TOUR, call, invoke, serve
from tests.api.test_saved_revision_history_api import ApiServer

pytestmark = pytest.mark.skipif(os.name != "posix", reason="Pilot requires POSIX file permissions")


def _layout(root):
    from beta_engine.experiment_gen2.edition_proof import LocalProof

    private, runs = root / "operator", root / "runs"
    private.mkdir(mode=0o700)
    runs.mkdir()
    proof = LocalProof(private / "key", private / "proof")
    proof.key.write_bytes(secrets.token_bytes(32))
    proof.key.chmod(0o600)
    return proof, runs / "internal.sqlite"


@pytest.mark.pr_critical
def test_same_head_blob_replacement_and_concurrent_write_are_detected(tmp_path):
    from beta_engine.experiment_gen2.edition_source import _ledger, snapshot
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError

    path = tmp_path / "source.sqlite"
    with closing(L5Store(path, create=True)) as store:
        digest = store.put_blob("payload")
        first = _ledger(store.db, verify=store.get_blob)
    with closing(L5Store(path)) as store, closing(sqlite3.connect(path)) as writer:
        with pytest.raises(G2ConflictError, match="changed during inspection"):
            with snapshot(store):
                with writer:
                    writer.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (b"tamper", digest))
                assert _ledger(store.db, verify=None) == first
        assert _ledger(store.db, verify=None) != first
        with pytest.raises(G2IntegrityError, match="does not inflate"):
            _ledger(store.db, verify=store.get_blob)


@pytest.mark.pr_critical
def test_proof_refuses_bad_mac_unsafe_key_and_run_controlled_secret(tmp_path):
    from beta_engine.experiment_gen2.edition_proof import LocalProof
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.ledger import G2IntegrityError

    proof, path = _layout(tmp_path)
    with closing(L5Store(path, create=True)) as store:
        proof.proof.write_bytes(b"broken")
        proof.proof.chmod(0o600)
        with pytest.raises(G2IntegrityError, match="authentication"):
            proof._read(store)
        proof.key.chmod(0o644)
        with pytest.raises(G2IntegrityError, match="Unsafe mode"):
            proof._read(store)
        with pytest.raises(G2IntegrityError, match="outside"):
            LocalProof(path, proof.proof)._read(store)
        alias = proof.key.with_name("link")
        alias.symlink_to(proof.key)
        with pytest.raises(OSError):
            LocalProof(alias, proof.proof)._read(store)


def _migrate(prepared, target):
    source = target.parent / "original.sqlite"
    copy_database(prepared, source)
    with ApiServer(database_url=f"sqlite:///{source}") as admin:
        head = inspect(admin)["saved_head_revision_id"]
    subprocess.run(invoke("migrate", source, target, "--run", "run", "--branch", "branch",
                          "--saved-head", head), check=True, timeout=120)
    return _publish(target)


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _issue(proof, path):
    command = [sys.executable, "-m", "beta_engine.experiment_gen2.verified_admin",
               "issue", str(path), "--run", "run", "--branch", "branch",
               "--key", str(proof.key), "--proof", str(proof.proof)]
    report = subprocess.run(command, capture_output=True, text=True, timeout=120)
    assert report.returncode == 0, report.stderr
    result = json.loads(report.stdout)
    assert result["steps"] == result["revisions"] == 5 and result["anchor"] == "not-used"
    return result


@pytest.mark.smoke
def test_projection_is_bound_to_one_verified_revision(prepared_slots, tmp_path):
    proof, path = _layout(tmp_path)
    saved = _migrate(prepared_slots, path)
    digest = _digest(path)
    audit = _issue(proof, path)
    assert saved["saved_head_revision_id"] == audit["head"]
    assert _digest(path) == digest
    # Fresh process isolates runtime configuration and all memory caches.
    subprocess.run([sys.executable, "-m", "tests.api.test_gen2_edition_proof",
                    str(path), str(proof.key), str(proof.proof)], check=True, timeout=180)


def _reject(proof, store, reason):
    from beta_engine.experiment_gen2.ledger import G2IntegrityError

    with pytest.raises(G2IntegrityError, match=reason):
        with proof.open(store, "run", "branch"):
            pytest.fail("An unrelated proof was accepted")


def _invalid_inputs(store, proof):
    from beta_engine.experiment_gen2 import edition_source

    raw = proof.proof.read_bytes()
    proof.proof.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
    _reject(proof, store, "authentication failed")
    proof.proof.write_bytes(raw)
    secret = proof.key.read_bytes()
    proof.key.write_bytes(secrets.token_bytes(32))
    _reject(proof, store, "authentication failed")
    proof.key.write_bytes(secret)
    with patch.object(edition_source, "SCHEMA", "changed"):
        _reject(proof, store, "does not match")
    with patch.object(edition_source, "validator_manifest", lambda: "changed"):
        _reject(proof, store, "does not match")


def _restore_and_refuse(store, proof):
    from beta_engine.experiment_gen2.edition_inspection import EditionInspection
    from beta_engine.experiment_gen2.l5audit import replay_audit
    from beta_engine.experiment_gen2.ledger import G2ConflictError

    blank = {"edition_evidence": {}, "contributions": {}}
    with proof.open(store, "run", "branch") as (rt, reader):
        strict = EditionInspection().attach(rt, blank)
        shown = reader.attach(rt, blank)
        assert strict == shown and len(shown["edition_evidence"]) == 2
        shown["contributions"].clear()
        assert reader.attach(rt, blank) == strict
        with pytest.raises(G2ConflictError, match="another runtime"):
            reader.attach(object(), blank)
        with patch.object(rt, "cp_fp", "changed"):
            from beta_engine.experiment_gen2.ledger import G2IntegrityError

            with pytest.raises(G2IntegrityError, match="loaded sporting state"):
                reader.attach(rt, blank)
        # Even a Restore of identical sporting history has its own Saved root.
        rt.restore(rt.head_id, "restored-same-content")
        assert reader.attach(rt, blank) == strict
        assert reader.payload is None
        assert reader.strict.rows
    assert replay_audit(store, "run", "branch", from_anchor=False)["head"] == "restored-same-content"


def _main(path, key, report):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.edition_proof import LocalProof
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.ledger import G2ConflictError

    proof = LocalProof(key, report)
    with closing(L5Store(path)) as store:
        _invalid_inputs(store, proof)
        _restore_and_refuse(store, proof)
    with closing(L5Store(path)) as store:
        _reject(proof, store, "does not match")
        fresh = LocalProof(key, report.with_name("new-proof"))
        fresh.issue(store, "run", "branch")
        with fresh.open(store, "run", "branch") as (rt, reader):
            saved = fresh.proof.read_bytes()
            fresh.proof.unlink()
            with pytest.raises(G2ConflictError, match="unavailable"):
                reader.attach(rt, {"edition_evidence": {}, "contributions": {}})
            fresh.proof.write_bytes(saved)
            fresh.proof.chmod(0o600)
        with fresh.open(store, "run", "branch") as (rt, reader):
            with closing(sqlite3.connect(path)) as writer, writer:
                writer.execute("INSERT INTO l5_meta VALUES ('external','write')")
            with pytest.raises(G2ConflictError):
                reader.attach(rt, {"edition_evidence": {}, "contributions": {}})
    with closing(L5Store(path)) as store:
        _reject(fresh, store, "does not match")
    _http_transition(path, LocalProof(key, report.with_name("after-write")))
    print("VERIFIED independent replay, Restore, external writes and subsequent Save", flush=True)


def _http_transition(path, proof):
    def launch(*args):
        return [sys.executable, "-m", "beta_engine.experiment_gen2.verified_admin",
                *map(str, args), "--key", str(proof.key), "--proof", str(proof.proof)]

    report = subprocess.run(launch("issue", path, "--run", "run", "--branch", "branch"),
                            capture_output=True, text=True, timeout=120)
    assert report.returncode == 0, report.stderr
    assert json.loads(report.stdout)["revisions"] == 6
    options = ("--run", "run", "--branch", "branch")
    with serve(path, *options, launcher=launch) as (base, _):
        view = call("GET", base + TOUR, 200)
        later = _step(base + TOUR, view, "transition", "after-proof")
        assert later["edition_evidence"] == view["edition_evidence"]
        assert later["contributions"] == view["contributions"]
    with serve(path, *options) as (base, _):
        reopened = call("GET", base + TOUR, 200)
        # The local Working Draft counter restarts with a new process.
        assert later["draft_version"] == 1 and reopened["draft_version"] == 0
        assert reopened == {**later, "draft_version": 0}
    audit = subprocess.run(invoke("audit", path, *options), text=True, capture_output=True, timeout=120)
    assert audit.returncode == 0 and json.loads(audit.stdout)["head"] == later["saved_head_revision_id"]


if __name__ == "__main__":
    _main(*(Path(item) for item in sys.argv[1:]))
