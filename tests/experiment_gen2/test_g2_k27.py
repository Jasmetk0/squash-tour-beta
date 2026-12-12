"""EXPERIMENT — DO NOT MERGE. K-27, genuine commands over disposable SQLite stores."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from beta_engine.experiment_gen2 import k27
from beta_engine.experiment_gen2.l5hash import STATE_KIND, Sha256State
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.pr_critical
def test_canonical_health_array_survives_each_split_and_bad_context_fails_closed():
    values = [{"n": i, "text": "hráč šampion" * i} for i in range(9)]
    expected = hashlib.sha256(u_text(values).encode()).hexdigest()
    for cut in range(10):
        prefix = k27._extend(Sha256State().update(b"["), 0, values[:cut])
        data = {"kind": STATE_KIND, "closed": cut, "state": base64.b64encode(prefix.raw()).decode()}
        state = k27._health_prefix(data, cut)
        assert k27._extend(state, cut, values[cut:]).update(b"]").hexdigest() == expected
        bad = base64.b64encode(prefix.raw()[:104] + b"\xff" * 8).decode()
        for change in ({"closed": cut + 1}, {"kind": "other"}, {"state": "!"}, {"state": bad}):
            with pytest.raises(G2IntegrityError):
                k27._health_prefix({**data, **change}, cut)


def _environment(enabled):
    return {**{k: v for k, v in os.environ.items() if not k.startswith("G2_")},
            "PYTHONPATH": os.pathsep.join(map(str, (ROOT / "src", ROOT / "scripts", ROOT))),
            "G2_L5": "1", "G2_SHARE": "1", "G2_INCR": "1", "G2_L5_PAGE": "2",
            "G2_K27": str(int(enabled)), "PYTHONHASHSEED": "0"}


def _run(script, *args, enabled=False):
    return subprocess.run([sys.executable, ROOT / "scripts" / f"experiment_gen2_{script}.py", *args],
                          env=_environment(enabled), cwd=ROOT, check=True, stdout=subprocess.PIPE).stdout


def _migrate(folder, source):
    l2, base = folder / "base.l2", folder / "base.l5"
    _run("season", "l2-replay", source, l2, "--log", folder / "import", "--start-seq", "1000", "--compress")
    _run("season", "l5-migrate", l2, base)
    return base


@pytest.fixture(scope="module")
def scenario(tmp_path_factory):
    folder = tmp_path_factory.mktemp("k27")
    source = folder / "ref.db"
    _run("season", "ref-build", source, "--log", folder / "build", "--population", "16",
         "--width", "6", "--seasons", "3", "--weeks", "0")
    base = _migrate(folder, source)
    traces = []
    for enabled in (False, True):
        path = folder / f"{enabled}.sqlite"
        shutil.copyfile(base, path)
        first = _run("k27_check", "trace", path, "--weeks", "2", enabled=enabled)
        if enabled:
            assert not Path(str(path) + "-wal").exists()
            shutil.copyfile(path, folder / "before-season.sqlite")
        second = _run("k27_check", "trace", path, "--weeks", "3", "--branches", "--audit", enabled=enabled)
        traces.append(first + second)
    return folder, traces


@pytest.mark.smoke
def test_week_season_restart_fork_restore_continue_and_exact_replay(scenario):
    folder, (a, b) = scenario
    assert a == b
    rows = [json.loads(line) for line in a.splitlines()]
    assert {"transition", "season-transition", "next-slot", "draw"} <= {r.get("action") for r in rows}
    assert [r["pointer"] for r in rows if r["op"] == "replay"] == ["branch", "alternate"]
    assert sum(r["op"] == "isolation" for r in rows) == 1
    # Logical trace is identical despite different physical roots.
    roots = []
    for mode in (False, True):
        db = sqlite3.connect(folder / f"{mode}.sqlite")
        roots.append(db.execute("SELECT head_root FROM l5_branches WHERE branch_id='branch'").fetchone()[0])
        db.close()
    assert roots[0] != roots[1]


@pytest.fixture
def store(scenario, tmp_path, monkeypatch):
    from beta_engine.experiment_gen2 import l5store, runtime_l2

    for key, value in _environment(True).items():
        if key.startswith("G2_"):
            monkeypatch.setenv(key, value)
    monkeypatch.setattr(l5store, "PAGE", 2)
    monkeypatch.setattr(runtime_l2, "INCR", True)
    monkeypatch.setattr(runtime_l2, "SHARE", True)
    path = shutil.copyfile(scenario[0] / "before-season.sqlite", tmp_path / "copy.sqlite")
    db = l5store.L5Store(path)
    try:
        yield db
    finally:
        db.close()


@pytest.mark.smoke
@pytest.mark.parametrize("name", [k27.LIFE, k27.HEALTH])
@pytest.mark.parametrize("damage", [
    "missing_page", "corrupt_page", "missing_segment", "corrupt_segment", "missing_body", "corrupt_body",
])
def test_damage_refused_on_open_or_authenticated_read_and_audit(store, name, damage):
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    rt = L5Runtime.open(store, "run", "branch")
    original_head = store.branch_head("run", "branch")
    assert rt.closed[name].pages  # both pages and segments are exercised
    segment = rt.closed[name].segments(store)[0]
    targets = {"page": rt.closed[name].pages[0], "segment": segment, "body": store.get_json(segment)["elements"][0]}
    target = targets[damage.split("_")[1]]
    assert rt.history_at(0)[0].week.ordinal == 0
    if damage.startswith("missing"):
        store.db.execute("DELETE FROM l5_blobs WHERE digest=?", (target,))
    else:
        store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (b"damaged", target))
    with pytest.raises(G2IntegrityError):
        rt.history_at(0)
    with pytest.raises(G2IntegrityError):
        k27.audit_history(rt)
    if damage.endswith(("page", "segment")):
        with pytest.raises(G2IntegrityError):
            L5Runtime.open(store, "run", "branch")
    else:
        # Even with an untouched window the target must not be installed.
        with pytest.raises(G2IntegrityError):
            rt.restore(rt.ancestors()[1][0], "bad-restore")
    assert store.branch_head("run", "branch") == original_head
    rt.close()


@pytest.mark.smoke
@pytest.mark.parametrize("name", [k27.LIFE, k27.HEALTH])
def test_replay_checks_old_bodies_abandoned_by_a_restore(store, name):
    """Re-execution must not hide a missing body by re-creating it in the sink."""
    from beta_engine.experiment_gen2.l5audit import replay_audit
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    rt = L5Runtime.open(store, "run", "branch")
    last_closed = rt.closed[name].element_digests(store)[-1]
    ordinal = rt.closed[name].base - 1
    rt.restore(rt.ancestors()[-1][0], "back-to-migration")
    rt.close()
    assert store.db.execute("DELETE FROM l5_blobs WHERE digest=?", (last_closed,)).rowcount == 1
    restored = L5Runtime.open(store, "run", "branch")
    assert restored.cp.week.ordinal < ordinal
    with pytest.raises(ValueError):
        restored.history_at(ordinal)
    restored.close()
    with pytest.raises(G2IntegrityError, match=last_closed[:12]):
        replay_audit(store, "run", "branch")
    assert store.branch_head("run", "branch")[0] == "back-to-migration"


@pytest.mark.smoke
def test_recovery_reexecutes_transition_and_refuses_implicit_downgrade(store, monkeypatch):
    from beta_engine.application.calendar_tour_service import CalendarTourCommand
    from beta_engine.experiment_gen2.l5audit import replay_audit
    from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    from tests.api.test_calendar_tour_flow import command

    monkeypatch.delenv("G2_K27")
    with pytest.raises(G2Unsupported, match="G2_K27"):
        L5Runtime.open(store, "run", "branch")
    monkeypatch.setenv("G2_K27", "1")
    rt = L5Runtime.open(store, "run", "branch")
    # Finish the scheduled editions and interrupt the confirmed Season
    # Transition after the durable journal write but before its Save.
    assert rt.cp.week.week == 6
    from scripts.experiment_gen2_season import _Driver

    driver = _Driver.__new__(_Driver)
    driver.rt, driver.counter, driver.sport = rt, store.revision_numbering(), False
    driver.write = lambda rec: None
    driver.args = type("Args", (), {"size": 4})
    week = rt.cp.week.model_dump(mode="json")
    driver.enter_due_editions(week)
    driver.play_slots(week)
    driver.confirm_results()
    cmd = CalendarTourCommand.model_validate(command(rt.tour_view(), "season-transition", name="rollover"))
    request = {"command": cmd.model_dump(mode="json"), "explicit_confirmation": True,
               "expected_preview_fingerprint": rt.preview(cmd)[0]["preview_fingerprint"]}
    result = rt.execute(request)
    cp = rt.cp_fp
    rt.close()
    recovered = L5Runtime.open(store, "run", "branch")
    assert recovered.recovery == {"status": "recovered", "entries": 1}
    # Production returns tuples in the immediate impact. A saved receipt
    # contains the equivalent JSON arrays, also on unsegmented L5.
    assert recovered.cp_fp == cp
    assert u_text(recovered.execute(request)) == u_text(result)
    assert len(recovered.pending) == 1
    _retry_interrupted_save(recovered, monkeypatch)
    recovered.save("resumed")
    with pytest.raises(ValueError, match="Nothing to Save"):
        recovered.save("duplicate")
    recovered.close()
    reopened = L5Runtime.open(store, "run", "branch")
    assert reopened.recovery is None and reopened.cp_fp == cp
    assert reopened.history_at(6)[0].week.season_index == 1
    assert k27.audit_history(reopened)["weeks"] == 7
    reopened.close()
    assert replay_audit(store, "run", "branch")["head"] == "resumed"


def _retry_interrupted_save(rt, monkeypatch):
    """Retry the same draft in-process, including a refused BEGIN and a rolled-back HEAD."""
    db = rt.store.db
    before = rt.store.branch_head("run", "branch")
    index = list(rt.summary["_index"])
    blobs = set(rt.sink.pending)
    assert blobs and index
    lock = sqlite3.connect(rt.store.path)
    try:
        lock.execute("BEGIN IMMEDIATE")
        db.execute("PRAGMA busy_timeout=0")
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            rt.save("resumed")
    finally:
        lock.close()
    assert rt.summary["_index"] == index
    for point in ("save_after_entries", "save_after_revision", "save_before_commit"):
        with monkeypatch.context() as fault:
            fault.setenv("G2_FAULT", point)
            with pytest.raises(RuntimeError, match=point):
                rt.save("resumed")
        assert not db.in_transaction and rt.store.branch_head("run", "branch") == before
        assert not db.execute("SELECT 1 FROM l5_revisions WHERE revision_id='resumed'").fetchone()
        assert blobs <= rt.sink.pending.keys() and rt.summary["_index"] == index
        assert len(rt.pending) == 1
        assert rt.history_at(6)[1] == rt.health


@pytest.mark.smoke
@pytest.mark.parametrize("field", ["submissions", "health"])
def test_resigned_summary_disagrees_with_replay(store, field):
    from beta_engine.experiment_gen2.l5audit import replay_audit
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    rid, root = store.branch_head("run", "branch")
    header = store.read_header("run", rid, root)
    summary = store.get_json(header["summary"])
    if field == "health":
        # Keep a structurally valid OpenSSL context but change one chaining bit.
        prefix = summary["k27"]["health"]
        raw = bytearray(base64.b64decode(prefix["state"]))
        raw[0] ^= 1
        prefix["state"] = base64.b64encode(raw).decode()
    else:
        summary["k27"]["submissions"] = "0" * 64
    header["summary"] = store.put_blob(u_text(summary))
    raw = u_text(header).encode()
    forged = hashlib.sha256(raw).hexdigest()
    store.db.execute("UPDATE l5_revisions SET root=?,header=? WHERE revision_id=?", (forged, raw, rid))
    store.db.execute("UPDATE l5_branches SET head_root=? WHERE branch_id='branch'", (forged,))
    if field == "health":
        with pytest.raises(G2IntegrityError, match="native checkpoint"):
            L5Runtime.open(store, "run", "branch")
    else:
        rt = L5Runtime.open(store, "run", "branch")
        with pytest.raises(G2IntegrityError, match="applications changed"):
            k27.audit_history(rt)
        rt.close()
    with pytest.raises(G2IntegrityError, match="summary"):
        replay_audit(store, "run", "branch")


@pytest.mark.smoke
def test_signed_birth_against_full_history_with_same_prospect_mirror(tmp_path, monkeypatch):
    """Supplementary oracle. Stock L5's SQL mirror lacks Run prospect rows."""
    import io
    from contextlib import redirect_stdout
    from types import SimpleNamespace

    from beta_engine.experiment_gen2 import l5store, runtime_l2
    from beta_engine.experiment_gen2.l5audit import replay_audit
    from tests.api import test_calendar_global_slots as slots
    from tests.api.test_calendar_native_birth_week_execution import sign_prospects
    from tests.api.test_saved_revision_history_api import ApiServer

    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from experiment_gen2_k27_check import TraceDriver

    path = tmp_path / "signed.db"
    setup = slots.setup

    def with_source(server, clock, count):
        repo, initial = setup(server, clock, count)
        sign_prospects(server, repo, clock, target_week=6)
        return repo, initial

    # Sign before the first native transition, using the fixture's real Save.
    monkeypatch.setattr(slots, "setup", with_source)
    monkeypatch.setenv("BETA_ENGINE_NEW_RUN_SAVED_STORAGE", "saved_v2")
    monkeypatch.setenv("BETA_ENGINE_MATCH_WORKERS", "0")
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        slots.ready(server, 8, seasons=3, population=16)
    base = _migrate(tmp_path, path)
    for key, value in _environment(True).items():
        if key.startswith("G2_"):
            monkeypatch.setenv(key, value)
    monkeypatch.setattr(l5store, "PAGE", 2)
    monkeypatch.setattr(runtime_l2, "INCR", True)
    monkeypatch.setattr(runtime_l2, "SHARE", True)
    traces = []
    for close in (False, True):
        clone = shutil.copyfile(base, tmp_path / f"signed-{close}.sqlite")
        log = io.StringIO()
        with redirect_stdout(log):
            driver = TraceDriver(SimpleNamespace(store=clone, editions=2, size=4), io.StringIO())
            # Both use the exact signed mirror. Only B closes old pairs.
            driver.rt._activate_k27 = close
            for _ in range(4):
                driver.advance()
            assert ("k27" in driver.rt.summary) == close
            assert len(driver.rt.health.players) == 17
            assert driver.rt.history_at(5)[0].birth_event.births[0].player_id == "born-native-15"
            assert len(driver.rt.history_at(4)[1].players) == 16
            driver.rt.close()
            assert replay_audit(driver.store, "run", "branch")["steps"] > 0
            driver.store.close()
        traces.append(log.getvalue())
    assert traces[0] == traces[1]


@pytest.mark.smoke
def test_l5_slot_ranking_bytes_and_partial_restart(store, tmp_path, monkeypatch):
    """Reuse the real W6 fixture. Change match order only in the third run."""
    from types import SimpleNamespace

    from pydantic import ValidationError

    from beta_engine.application.calendar_global_slot_service import slot_inspection
    from beta_engine.application.calendar_tour_service import CalendarTourCommand
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
    from beta_engine.experiment_gen2 import slot_ranking
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    from scripts.experiment_gen2_season import _Driver
    from tests.api.test_calendar_tour_flow import command

    monkeypatch.delenv("G2_SLOT_RANKING", raising=False)
    setup = _Driver.__new__(_Driver)
    setup.rt = L5Runtime.open(store, "run", "branch")
    assert not setup.rt.slot_ranking
    setup.counter, setup.args, setup.sport = store.revision_numbering(), SimpleNamespace(size=4), False
    setup.write = lambda rec: None
    setup.enter_due_editions(setup.rt.cp.week.model_dump(mode="json"))
    setup.rt.close()
    original = GlobalSlot.model_validate_json

    def play(label, enabled, first):
        monkeypatch.setenv("G2_SLOT_RANKING", "1" if enabled else "0")
        db = L5Store(tmp_path / f"{label}.sqlite", create=True)
        store.db.backup(db.db)
        trace = []
        try:
            rt = L5Runtime.open(db, "run", "branch")
            assert rt.slot_ranking is enabled
            for i, action in enumerate(("next-match", "next-slot")):
                options = {}
                if not i:
                    options = {"match_id": slot_inspection(rt.state, rt.cp)["matches"][first]["match_id"]}
                cmd = CalendarTourCommand.model_validate(command(rt.tour_view(), action, data=options))
                preview, slot = rt.preview(cmd)
                trace.append((preview, slot.model_dump_json()))
                if not i:
                    a, b = [item.ranking_authority.ranking_snapshot for item in slot.authorities]
                    assert a.rows and a == b and a.run_calendar is not b.run_calendar
                    assert (a.rows is b.rows) is enabled
                    if label == "opt":
                        reject_bad_slot(slot)
                    # Preview is caller-owned. Never reuse its mutable metadata at Execute.
                    a.run_calendar["weeks_per_year"] = 101
                    assert b.run_calendar["weeks_per_year"] == 6
                request = {"command": cmd.model_dump(mode="json"), "explicit_confirmation": True,
                           "expected_preview_fingerprint": preview["preview_fingerprint"]}
                with pytest.raises(ValueError, match="stale"):
                    rt.execute({**request, "expected_preview_fingerprint": "0" * 64})
                assert GlobalSlot.model_validate_json == original
                result = rt.execute(request)
                assert rt.execute(request) == result
                if label == "opt":
                    before = db.branch_head("run", "branch")
                    with monkeypatch.context() as fault:
                        fault.setenv("G2_FAULT", "save_before_commit")
                        with pytest.raises(RuntimeError, match="save_before_commit"):
                            rt.save(f"slot-{i}")
                    assert not db.db.in_transaction and db.branch_head("run", "branch") == before
                rt.save(f"slot-{i}")
                trace.append((result, rt.cp_fp, rt.tour_fingerprint, rt.head_root))
                rt.close()
                rt = L5Runtime.open(db, "run", "branch")
                assert (rt.cp_fp, rt.tour_fingerprint, rt.head_root) == trace[-1][1:]
            assert not rt.cp.events[-1].remaining
            rt.close()
            return trace
        finally:
            db.close()

    def reject_bad_slot(slot):
        raw = slot.model_dump_json()
        decoder = slot_ranking.SlotDecoder()

        def optimized(text):
            return decoder(GlobalSlot, text)

        assert GlobalSlot.model_validate_json == original
        decoded = optimized(raw)
        assert decoded == slot
        for kind in ("points", "scope", "field", "order", "version", "unknown", "null"):
            damaged = json.loads(raw)
            edition = damaged["authorities"][1]
            binding = edition["ranking_authority"]
            snapshot = binding["ranking_snapshot"]
            if kind == "points":
                snapshot["rows"][0]["points"] += 1  # same declared input_fingerprint
            elif kind == "scope":
                binding["branch_id"] = "alien"
            elif kind == "field":
                edition["field"]["ranking_snapshot_fingerprint"] = "0" * 64
            elif kind == "order":
                damaged["scheduled"].reverse()
            elif kind == "version":
                snapshot["schema_version"] = "unrecognized.v2"
            elif kind == "unknown":
                snapshot["unknown"] = True
            else:
                binding["ranking_snapshot"] = None
            for decode in (original, optimized):
                with pytest.raises(ValidationError):
                    decode(json.dumps(damaged, separators=(",", ":")))
        assert optimized(raw).model_dump_json() == raw
        assert optimized(raw.encode()) == slot
        assert GlobalSlot.model_validate_json == original
        with monkeypatch.context() as layout:
            layout.setattr(slot_ranking, "_validator", lambda model: None)
            fallback = optimized(raw)
            assert fallback.model_dump_json() == raw
            left, right = fallback.authorities
            assert left.ranking_authority.ranking_snapshot.rows is not right.ranking_authority.ranking_snapshot.rows
        independent = original(raw).authorities
        assert independent[0].ranking_authority.ranking_snapshot.rows is not (
            independent[1].ranking_authority.ranking_snapshot.rows
        )

    control = play("control", False, 0)
    assert play("opt", True, 0) == control
    # Receipts and Save differ when selecting another first match. The complete
    # slot must still bind the same sporting results in the same canonical order.
    assert play("reverse", True, -1)[-1][1] == control[-1][1]


@pytest.mark.pr_critical
def test_tagged_checkpoint_uses_exactly_the_supported_discriminators():
    from pydantic import ValidationError

    from beta_engine.domain.players.calendar_followup_knockout import (
        CalendarFollowupKnockout,
    )
    from beta_engine.experiment_gen2.runtime_l4 import (
        GLOBAL_SLOT_SCHEMAS,
        NATIVE_WEEK_SCHEMA,
    )
    from beta_engine.experiment_gen2.runtime_l5 import _tagged_event_adapter

    adapter = _tagged_event_adapter()
    tags = adapter.json_schema()["discriminator"]
    assert tags["propertyName"] == "schema_version"
    knockouts = CalendarFollowupKnockout.model_fields["schema_version"].annotation.__args__
    assert set(tags["mapping"]) == GLOBAL_SLOT_SCHEMAS.union(knockouts, (NATIVE_WEEK_SCHEMA,))
    for text in ('[]', 'null', '{}', '{"nested":{"schema_version":"calendar_global_slot.v1"}}',
                 '{"schema_version":"unknown"}', '{"schema_version":false}', '{"schema_version":["v1"]}'):
        with pytest.raises(ValidationError):
            adapter.validate_json(text)


def _ranking_attacks(store, changed, text):
    """Authenticated blob changes must fail at domain validation before the K-24 guard."""
    from pydantic import ValidationError

    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, _tagged_event_adapter

    valid = json.loads(text)
    first, second = valid["authorities"]
    left = first["ranking_authority"]
    right = second["ranking_authority"]
    assert left != right and left["ranking_snapshot"] == right["ranking_snapshot"]
    assert left["ranking_snapshot"]["rows"]
    for flaw in ("points", "duplicate_rank", "foreign", "branch", "scope", "edition", "field", "extra", "type"):
        bad = json.loads(text)
        item = bad["authorities"][1]
        binding = item["ranking_authority"]
        ranking = binding["ranking_snapshot"]
        if flaw == "points":
            ranking["rows"][0]["points"] += 1
        elif flaw == "duplicate_rank":
            ranking["rows"][1]["rank"] = 1
        elif flaw == "foreign":
            ranking["run_id"] = "alien"
        elif flaw == "branch":
            binding["branch_id"] = "foreign"
        elif flaw == "scope":
            binding["ranking_week"]["week"] = 1
        elif flaw == "edition":
            # Use a valid binding to the very same snapshot from the other Edition.
            item["ranking_authority"] = left
        elif flaw == "field":
            item["field"]["ranking_snapshot_fingerprint"] = "0" * 64
        elif flaw == "extra":
            ranking["extra"] = True
        else:
            ranking["rows"][0]["points"] = str(ranking["rows"][0]["points"])
        assert ranking["input_fingerprint"] == left["ranking_snapshot"]["input_fingerprint"]
        payload = u_text(bad)
        with pytest.raises(ValidationError) as original:
            _tagged_event_adapter().validate_json(payload)
        with changed(payload), pytest.raises(ValidationError) as tagged:
            L5Runtime.open(store, "run", "branch")
        assert original.value.errors(include_input=False, include_context=False) == tagged.value.errors(
            include_input=False, include_context=False)


def _check_detached_calendars(event, text):
    from beta_engine.experiment_gen2.checkpoint_ranking import validate_event
    from beta_engine.experiment_gen2.runtime_l5 import _tagged_event_adapter

    first, second = (a.ranking_authority for a in event.authorities)
    a, b = first.ranking_snapshot, second.ranking_snapshot
    assert a == b and a is not b and a.run_calendar is not b.run_calendar
    assert first.fingerprint != second.fingerprint
    expected = a.fingerprint, first.fingerprint, second.fingerprint
    a.run_calendar["weeks_per_year"] += 1
    assert a.fingerprint != expected[0] and first.fingerprint != expected[1]
    assert (b.fingerprint, second.fingerprint) == (expected[0], expected[2])
    fresh = validate_event(_tagged_event_adapter(), text)
    again = fresh.authorities[0].ranking_authority
    assert (again.ranking_snapshot.fingerprint, again.fingerprint) == expected[:2]
    assert u_text(fresh.model_dump(mode="json")) == text


@pytest.mark.smoke
@pytest.mark.parametrize("ranking", [False, True])
def test_tagged_checkpoint_open_strict_rejection_and_continuation(store, monkeypatch, ranking):
    """Resign the complete storage path so rejection must reach the decoder or K-24."""
    from contextlib import closing, contextmanager
    from types import SimpleNamespace

    from pydantic import ValidationError

    from beta_engine.experiment_gen2.l2 import CP_KEY
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, acc_fold
    from scripts.experiment_gen2_season import _Driver

    def play(rt, command_id):
        d = _Driver.__new__(_Driver)
        d.rt, d.counter, d.sport = rt, store.revision_numbering(), False
        d.args, d.write = SimpleNamespace(size=4), lambda rec: None
        d.enter_due_editions(rt.cp.week.model_dump(mode="json"))
        d.save(d.step("next-slot", command_id))

    monkeypatch.delenv("G2_CP_TAGGED", raising=False)
    monkeypatch.setenv("G2_CP_RANKING", "1" if ranking else "0")
    monkeypatch.setenv("G2_SLOT_RANKING", "1")
    with closing(L5Runtime.open(store, "run", "branch")) as rt:
        assert not rt.tagged_events and not rt.checkpoint_ranking
        play(rt, "first")
        expected = rt.cp_fp, rt.tour_fingerprint
        key = rt.windows["cp.events"].digests[-1]
    text = store.get_blob(key)
    value = json.loads(text)
    rid, root = store.branch_head("run", "branch")

    @contextmanager
    def changed(payload):
        db = store.db
        db.execute("SAVEPOINT edit")
        try:
            header = store.read_header("run", rid, root)
            manifest = store.get_json(header["components"][CP_KEY])
            seq = manifest["seqs"]["cp.events"]
            assert seq["window"][-1] == key
            seq["window"][-1] = store.put_blob(payload)
            seq["acc"] = acc_fold(seq["closed_acc"], seq["window"])
            header["components"][CP_KEY] = store.put_blob(u_text(manifest))
            raw = u_text(header).encode()
            forged = hashlib.sha256(raw).hexdigest()
            db.execute("UPDATE l5_revisions SET root=?,header=? WHERE revision_id=?", (forged, raw, rid))
            db.execute("UPDATE l5_branches SET head_root=? WHERE branch_id='branch'", (forged,))
            yield
        finally:
            db.execute("ROLLBACK TO edit")
            db.execute("RELEASE edit")

    version = json.dumps(value["schema_version"])
    duplicate = '{"schema_version":' + version + ',' + text[1:]
    # D accepts this identical duplicate after both JSON readers collapse the key.
    with changed(duplicate), closing(L5Runtime.open(store, "run", "branch")) as rt:
        assert (rt.cp_fp, rt.tour_fingerprint) == expected
    monkeypatch.setenv("G2_CP_TAGGED", "1")
    if ranking:
        _ranking_attacks(store, changed, text)
        with closing(L5Runtime.open(store, "run", "branch")) as detached:
            event = detached.cp.events[-1]
        _check_detached_calendars(event, text)
    no_version = dict(value)
    del no_version["schema_version"]
    damaged = json.loads(text)
    del damaged["accepted"][0]["result"]["rally_log"]
    for payload in (text[:-1], "[]", u_text(no_version), u_text(dict(value, schema_version="unknown")),
                    u_text(dict(value, number="1")), u_text(damaged)):
        with changed(payload), pytest.raises(ValidationError):
            L5Runtime.open(store, "run", "branch")
    nested = text.replace('"rally_log":', '"rally_log":null,"rally_log":', 1)
    assert nested != text
    for payload in (duplicate, duplicate.replace("schema_version", r"schema_\u0076ersion", 1), nested,
                    '{"schema_version":"calendar_native_sporting_week.v1",' + text[1:]):
        with changed(payload), pytest.raises((G2IntegrityError, ValidationError)):
            L5Runtime.open(store, "run", "branch")
    with changed(duplicate), pytest.raises(G2IntegrityError, match="ambiguous"):
        L5Runtime.open(store, "run", "branch")
    # Unique, valid JSON with an unchanged event must still authenticate its stored bytes.
    store.db.execute("SAVEPOINT corrupt")
    try:
        store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (b"damaged", key))
        with pytest.raises(G2IntegrityError, match="inflate"):
            L5Runtime.open(store, "run", "branch")
        store.db.execute("DELETE FROM l5_blobs WHERE digest=?", (key,))
        with pytest.raises(G2IntegrityError, match="missing"):
            L5Runtime.open(store, "run", "branch")
    finally:
        store.db.execute("ROLLBACK TO corrupt")
        store.db.execute("RELEASE corrupt")
    assert store.branch_head("run", "branch") == (rid, root)
    with closing(L5Runtime.open(store, "run", "branch")) as rt:
        assert rt.tagged_events and (rt.cp_fp, rt.tour_fingerprint) == expected
        assert rt.checkpoint_ranking is ranking
        assert u_text(rt.cp.events[-1].model_dump(mode="json")) == text
        play(rt, "following")
        saved = rt.head_root, rt.cp_fp, rt.tour_fingerprint
    monkeypatch.delenv("G2_CP_TAGGED")
    with closing(L5Runtime.open(store, "run", "branch")) as control:
        assert (control.head_root, control.cp_fp, control.tour_fingerprint) == saved


@pytest.mark.smoke
def test_tagged_checkpoint_keeps_native_followup_knockout_bytes():
    from beta_engine.domain.players.calendar_native_competition import (
        play_native_tournament,
    )
    from beta_engine.experiment_gen2.runtime_l4 import _event_model
    from beta_engine.experiment_gen2.runtime_l5 import _tagged_event_adapter
    from tests.domain.test_calendar_native_competition import fixture

    _, inputs = fixture()
    event, _ = play_native_tournament(**inputs)
    assert event.schema_version == "calendar_followup_knockout.v6"
    text = u_text(event.model_dump(mode="json"))
    original = _event_model(json.loads(text)).model_validate_json(text)
    tagged = _tagged_event_adapter().validate_json(text)
    assert type(original) is type(tagged) and len(tagged.matches) == 3
    assert original.model_dump_json() == tagged.model_dump_json()
    assert u_text(tagged.model_dump(mode="json")) == text
