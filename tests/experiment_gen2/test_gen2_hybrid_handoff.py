"""Real, independent L5 processes switch writers across draft, Save and replay."""

from contextlib import closing
import gc
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest


def _copy(source, target, mutation=None):
    with closing(sqlite3.connect(source)) as src, closing(sqlite3.connect(target)) as dst:
        src.backup(dst)
        if mutation:
            assert dst.execute(mutation).rowcount == 1
            dst.commit()


def _child(database, mode, action):
    env = {**os.environ, "SQUASH_GEN2_CPP_CANONICAL": mode, "SQUASH_GEN2_SERIAL_RESULT_BYTES": "1"}
    if mode == "off":
        env.pop("SQUASH_GEN2_TERMINAL_DIGEST_REUSE", None)  # its proof mode needs the compiled writer
    result = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), str(database), action],
        capture_output=True, text=True, timeout=120, env=env,
    )
    assert result.returncode == 0, (result.stderr, result.stdout)
    proof = json.loads(result.stdout.splitlines()[-1])
    counts, generators = proof.pop("stats"), proof.pop("generators")
    print("HANDOFF", action, mode, counts, proof)
    if action not in {"damaged_draft", "damaged_head"}:
        compiled = env.get("SQUASH_GEN2_NATIVE_MATCH_RNG")
        assert bool(generators) == (compiled == "verify" or (compiled == "1" and action != "audit"))
        assert bool(counts.get("calls")) == (mode in {"verify", "on"})
        if mode == "verify":
            assert counts["verified"] == counts["calls"]
    return proof


def _migrate(directory):
    from tests.api.test_calendar_global_slots import ready
    from tests.api.test_calendar_tour_flow import inspect
    from tests.api.test_gen2_internal import invoke
    from tests.api.test_saved_revision_history_api import ApiServer

    source = directory / "source.sqlite"
    target = directory / "base.sqlite"
    with ApiServer(database_url="sqlite:///" + source.as_posix()) as server:
        ready(server, width=8)
        head = inspect(server)["saved_head_revision_id"]
    digest = hashlib.sha256(source.read_bytes()).digest()
    subprocess.run(
        invoke("migrate", source, target, "--run", "run", "--branch", "branch", "--saved-head", head),
        env={**os.environ, "SQUASH_GEN2_CPP_CANONICAL": "off"}, check=True, timeout=120,
    )
    _reject_partial_migration(source, directory / "failed.sqlite", head)
    assert digest == hashlib.sha256(source.read_bytes()).digest()
    return target


def _reject_partial_migration(source, destination, head):
    """A native library error must not leave the private migration database locked."""
    script = """
import sys
from pathlib import Path
from unittest.mock import patch
from beta_engine.experiment_gen2.internal import migrate
with patch('beta_engine.experiment_gen2.l5hash._crypto', side_effect=RuntimeError('test provider error')):
    try:
        migrate(Path(sys.argv[1]), Path(sys.argv[2]), run_id='run', branch_id='branch', expected_head=sys.argv[3])
    except RuntimeError as error:
        if str(error) != 'test provider error':
            raise
    else:
        raise AssertionError('Migration accepted a failed provider')
"""
    subprocess.run([sys.executable, "-c", script, str(source), str(destination), head],
                   timeout=120, check=True)
    assert not destination.exists()
    assert not list(destination.parent.glob("squash-gen2-*"))


def _roundtrip(source, target, modes):
    _copy(source, target)
    draft = _child(target, modes[0], "draft")
    damaged = target.with_suffix(".draft.sqlite")
    _copy(target, damaged, "UPDATE l5_drafts SET body = '{}' WHERE seq = 1")
    assert _child(damaged, modes[1], "damaged_draft")["rejected"]
    saved = _child(target, modes[1], "save")
    assert saved["recovered_cp"] == draft["cp"]
    audit = _child(target, modes[2], "audit")
    assert audit["root"] == saved["root"]
    damaged = target.with_suffix(".head.sqlite")
    _copy(target, damaged, "UPDATE l5_revisions SET header = '{}' WHERE revision_id = 'switch-save'")
    assert _child(damaged, modes[2], "damaged_head")["rejected"]
    return draft, saved, audit


def test_switch_at_recovery_save_and_full_replay(tmp_path, monkeypatch):
    pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
    source = _migrate(tmp_path)
    forward = _roundtrip(source, tmp_path / "forward.sqlite", ("off", "verify", "off"))
    reverse = _roundtrip(source, tmp_path / "reverse.sqlite", ("verify", "off", "on"))
    assert forward == reverse
    # Same career with the compiled match generator and no automatic collection
    # inside a step. The Replay audit computes its matches without the generator.
    monkeypatch.setenv("SQUASH_GEN2_STEP_GC_PAUSE", "1")
    for match_rng in ("1", "verify"):
        monkeypatch.setenv("SQUASH_GEN2_NATIVE_MATCH_RNG", match_rng)
        assert _roundtrip(source, tmp_path / f"match-{match_rng}.sqlite", ("on", "on", "on")) == forward


def _execute(rt, name):
    from beta_engine.application.calendar_tour_service import CalendarTourCommand
    from tests.api.test_calendar_tour_flow import command

    cmd = command(rt.tour_view(), "next-slot", name=name)
    checked = CalendarTourCommand.model_validate(cmd)
    preview = rt.preview(checked)[0]
    request = {"command": checked.model_dump(mode="json"), "expected_preview_fingerprint": preview["preview_fingerprint"],
               "explicit_confirmation": True}
    result = rt.execute(request)
    assert result["impact"]["selected_match_ids"]
    assert rt.execute(request) == result
    assert rt._slot_encoding is None
    return hashlib.sha256(json.dumps([preview, result], sort_keys=True).encode()).hexdigest()


def _play(store, action):
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    with closing(L5Runtime.open(store, "run", "branch")) as rt:
        if action == "damaged_draft":
            assert rt.recovery["status"] == "rejected" and not rt.pending
            assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (1,)
            return {"rejected": True}
        if action == "draft":
            assert not rt.pending and rt.recovery is None
            receipt = _execute(rt, "first")
            assert len(rt.pending) == 1
            return {"draft": rt.draft_link, "cp": rt.cp_fp, "receipt": receipt}
        assert action == "save"
        assert rt.recovery == {"status": "recovered", "entries": 1}
        recovered = rt.cp_fp
        receipt = _execute(rt, "second")
        assert len(rt.pending) == 2
        rt.save("switch-save")
        return {"recovered_cp": recovered, "root": rt.head_root, "cp": rt.cp_fp,
                "tour": rt.tour_fingerprint, "receipt": receipt}


def _audit(store, action):
    from beta_engine.experiment_gen2.l5audit import replay_audit
    from beta_engine.experiment_gen2.ledger import G2IntegrityError

    head = store.branch_head("run", "branch")
    if action == "damaged_head":
        with pytest.raises(G2IntegrityError, match="bound root"):
            replay_audit(store, "run", "branch", from_anchor=False)
        assert store.branch_head("run", "branch") == head
        return {"rejected": True}
    audit = replay_audit(store, "run", "branch", from_anchor=False)
    assert audit["anchor"] == "not-used" and audit["steps"] == 2 and audit["revisions"] == 1
    assert audit["head"] == "switch-save"
    return {"root": head[1], "report": audit}


def _main(database, action):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.core.rng import match_rng_source
    from beta_engine.domain.canonical_records import scoped_writer
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.native_module import native_module

    _g2_canonical = native_module()  # its own check draws numbers too, before they are counted
    generators, compiled = [], _g2_canonical.match_rng
    _g2_canonical.match_rng = lambda seed: generators.append(seed) or compiled(seed)
    with closing(L5Store(Path(database), run_id="run")) as store:
        run = _audit if action in {"audit", "damaged_head"} else _play
        proof = run(store, action)
        assert scoped_writer.get() is None and match_rng_source.get() is None
        assert gc.isenabled()
        print(json.dumps({**proof, "stats": store.serial_encoding_stats, "generators": len(generators)}))


if __name__ == "__main__":
    _main(*sys.argv[1:])
