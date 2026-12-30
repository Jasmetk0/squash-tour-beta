"""An opt-in v2 Entry result career against its v1 twin: HTTP, SQLite, Fork, Restore, Replay."""

from contextlib import closing as closing_
import json
import re
import subprocess

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument, canonical_hash
from beta_engine.experiment_gen2 import native_creation, runtime_l2
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.native_entry_portfolio import CONCRETE_AVAILABILITY, reviewed_package
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.experiment_gen2.test_native_finals_reservation import two_finals_document
from tests.support.gen2_http import call, run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario
from tools import bench_fax_v03_full_season as bench

V2 = "entry_portfolio_result.v2"
pytestmark = pytest.mark.smoke
A, B = "synthetic-portfolio-a", "synthetic-portfolio-b"


@pytest.fixture(autouse=True)
def l5_profile(monkeypatch):
    """The ledger reads its profile on import; another test may have imported it before."""
    monkeypatch.setattr(runtime_l2, "INCR", True)
    monkeypatch.setattr(runtime_l2, "SHARE", True)


def _create(folder, name, *options, seasons=2):
    """Edition B still takes Entries after Edition A was drawn (W7) and played (W9)."""
    scenario = NativeScenario(population=72)
    document = reviewed_package(RunCalendar.from_metadata(scenario.calendar)).model_dump(mode="json")
    second = document["entities"][1]["payload"]
    for field, week in (("week", 13), ("draw_week", 12)):
        second[field]["week"] = week
    second["entry_timing"]["main_open"]["week"] = 8
    source = folder / f"{name}.json"
    source.write_text(CanonicalPackageDocument.model_validate(document).model_dump_json())
    path = folder / f"{name}.sqlite"
    args = ("create", path, "--edition-package", source, "--name", scenario.name,
            "--world", "official_fax_world", "--players", 72, "--seed", 802,
            "--year", 2030, "--weeks", 52, "--offset", 1, "--seasons", seasons, *options)
    review = run_cli(*args)
    return review, NativeCareer(path, run_cli(*args, "--confirm", review["preview_fingerprint"]))


def _week(tour, week, slots):
    entries = finish_due(tour, week)
    if week in slots:
        while (slot := tour.view().get("next_slot")) is not None:
            tour.step("next-slot", f"w{week}-slot-{slot['number']}")
            tour.save()
        tour.step("confirm-result", f"confirm-{slots[week]}", edition_id=slots[week])
        tour.save()
    tour.step("transition", f"open-w{week + 1}")
    tour.save()
    return entries


def _past_list(tour, view, edition):
    head = view["saved_head_revision_id"]
    page = call("GET", f"{tour.url}/entry-lists/{edition}?expected_revision_id={head}", 200)
    assert page["next_offset"] is None and len(page["applications"]) == page["total_count"]
    return sorted(({name: app[name] for name in ("player_id", "origin", "status")} for app in page["applications"]),
                  key=lambda app: app["player_id"])


def _decisions(entries):
    return [row for row in entries if row["stage"] == "decide"]


def _masked(value):
    """Hashes name the complete decision, so they differ with its format. All else must not."""
    return json.loads(re.sub("[0-9a-f]{64}", "#", json.dumps(value)))


def _receipts(rt):
    keys = rt.closed["tour.receipts"].element_digests(rt.store)
    rows = [rt.store.get_json(digest) for digest in keys]
    return [*rows, *(row.model_dump(mode="json") for row in rt.signed.receipts)]


def _twins(tmp_path, monkeypatch, clock, **settings):
    """Play one career in both formats with the same identity and seeds; return all receipts."""
    monkeypatch.setattr(bench.RunCalendar, "fax_default", lambda **kw: clock)
    monkeypatch.setattr(bench, "load_fax_v03_design", lambda: {})
    # Only this test pins the identity: some sporting seeds include the Run ID.
    identities = native_creation._identities
    monkeypatch.setattr(native_creation, "_identities", lambda name, clock, setup, *rest: identities(
        name, clock, setup.model_copy(update={"entry_result_format": None}), *rest))
    stored, matches = [], []
    for result_format in (None, V2):
        db = tmp_path / f"{result_format}.sqlite"
        config = dict(players=72, seed=802, db_path=db, verbose=False, entry_result_format=result_format, **settings)
        report = bench.run_benchmark(**config)
        # The runner configures the runtime first; its modules read the environment on import.
        from beta_engine.experiment_gen2.l5audit import replay_audit
        from beta_engine.experiment_gen2.l5store import L5Store
        from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

        matches.append(report["sporting_counts"])
        owner = json.loads(db.with_suffix(".meta.json").read_text())
        with (closing_(L5Store(db, run_id=owner["run_id"])) as store,
              closing_(L5Runtime.open(store, owner["run_id"], owner["branch_id"])) as rt):
            assert rt.world.entry_result_format == result_format
            stored.append(_receipts(rt))
            if result_format == V2:  # Complete anchor-free Replay.
                assert replay_audit(store, owner["run_id"], owner["branch_id"])["head"] == rt.head_id
    # Without the pin the format is part of the career's identity, so a foreign one is rejected.
    with pytest.raises(subprocess.CalledProcessError):
        run_cli("audit", db, "--run", owner["run_id"], "--branch", owner["branch_id"])
    with pytest.raises(ValueError, match="frozen Saved career"):
        bench.run_benchmark(**{**config, "entry_result_format": None})
    assert matches[0] == matches[1]
    return stored


def _only_repeated_rows_differ(old, new):
    assert [row["command_id"] for row in old] == [row["command_id"] for row in new]
    closed, carried = {}, []
    for before, after in zip(old, new, strict=True):
        left, right = before["result"].get("entry") or {}, after["result"].get("entry") or {}
        if "portfolio_result" in left:
            full, live = left.pop("portfolio_result"), right.pop("portfolio_result")
            assert (full["schema_version"], live["schema_version"]) == ("entry_portfolio_result.v1", V2)
            for row in live["closed"]:
                closed[row["edition_id"]] = [a for a in carried if a["edition_id"] == row["edition_id"]]
                assert (row["applications"], row["fingerprint"]) == (
                    len(closed[row["edition_id"]]), canonical_hash(closed[row["edition_id"]]))
            # Identical rows, including application IDs and priority numbers.
            assert live["applications"] == [a for a in full["applications"] if a["edition_id"] not in closed]
            assert live["changed"] == full["changed"]
            carried, complete = live["applications"], full["applications"]
        assert _masked(before["result"]) == _masked(after["result"])
    assert closed and carried
    rebuilt = [*carried, *(a for rows in closed.values() for a in rows)]
    assert sorted(rebuilt, key=lambda a: (a["player_id"], a["edition_id"])) == complete
    return closed


def test_v2_twin_of_two_seasons_differs_from_v1_only_in_repeated_rows(tmp_path, monkeypatch):
    clock = RunCalendar(52, 1, 2030, 2)
    document = two_finals_document(clock)
    monkeypatch.setattr(bench, "build_fax_v03_multi_season_portfolio_document", lambda *a, **kw: document)
    # Includes a cold reopen and a Restore on a copy.
    _only_repeated_rows_differ(*_twins(tmp_path, monkeypatch, clock, planned_seasons=2, target_ordinal=67))


def test_v2_twin_keeps_collision_warnings_with_drawn_but_unplayed_editions(tmp_path, monkeypatch):
    """A is drawn in W7 and B in W12, both for the same slots of W13; C is over in W9."""
    clock = RunCalendar(52, 1, 2030, 2)
    document = reviewed_package(clock).model_dump(mode="json")
    first, second = document["entities"]
    third = json.loads(json.dumps(second))
    third["source_entity_id"] = third["payload"]["edition_id"] = "synthetic-portfolio-c"
    document["entities"].append(third)
    for entity, main_open, draw, week in ((first, 3, 7, 13), (second, 8, 12, 13), (third, 3, 7, 9)):
        payload = entity["payload"]
        payload["availability_policy"] = CONCRETE_AVAILABILITY
        payload["entry_timing"]["main_open"]["week"] = main_open
        payload["draw_week"]["week"], payload["week"]["week"] = draw, week
        payload.update(qualification_slots=[1, 2], main_slots=[3, 4])
    package = CanonicalPackageDocument.model_validate(document)
    monkeypatch.setattr(bench, "build_fax_v03_ordinary_portfolio_document", lambda *a, **kw: package)
    old, new = _twins(tmp_path, monkeypatch, clock, run_finals=False, target_ordinal=12)
    warned = [(w["timing"], *w["editions"]) for row in new
              for w in (row["result"].get("entry") or {}).get("cutoff_attention", ())]
    assert {"main_close", "final_commitment"} <= {timing for timing, *pair in warned if pair == [A, B]}
    assert set(_only_repeated_rows_differ(old, new)) == {"synthetic-portfolio-c"}


def test_v2_public_lists_stay_complete_after_an_edition_was_drawn(tmp_path):
    review, career = _create(tmp_path, "public", "--experimental-entry-result", V2)
    assert review["command"]["entry_result_format"] == V2
    entries = []
    with career.serve() as tour:
        for week in range(1, 10):
            entries += _decisions(_week(tour, week, {9: A}))
        view = tour.view()
        past = _past_list(tour, view, A)
    carried, final = [], {}
    for row in entries:
        for closed in row["portfolio_result"]["closed"]:
            final[closed["edition_id"]] = [a for a in carried if a["edition_id"] == closed["edition_id"]]
        carried = row["portfolio_result"]["applications"]
    assert set(final) == {A} and {a["edition_id"] for a in carried} == {B}
    final[B] = carried
    # A was played in the previous week: its complete list moved from the view to its own page.
    assert view["entry_portfolio"]["past_editions"] == 1
    current = {row["edition_id"]: row["applications"] for row in view["entry_portfolio"]["edition_lists"]}
    assert {**current, A: past} == {
        edition: [{name: a[name] for name in ("player_id", "origin", "status")}
                  for a in rows if a["status"] != "withdrawn"] for edition, rows in final.items()}


def test_v2_public_lists_reject_missing_foreign_or_changed_closed_evidence(tmp_path, monkeypatch):
    _, career = _create(tmp_path, "evidence", "--experimental-entry-result", V2)
    with career.serve() as tour:
        for week in range(1, 9):
            _week(tour, week, {})
    bench.configure_benchmark_runtime()  # The runtime modules read the environment on import.
    from beta_engine.experiment_gen2 import closed_seasons, native_entry_portfolio as portfolio
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    # These cases replace ``receipt``. The kept decisions read their rows directly, see the next test.
    monkeypatch.delenv(closed_seasons.FLAG, raising=False)
    genuine = portfolio.receipt
    # Week ordinals start at 0: A's Draw in W7 reads the last decision, of W5; the first W8 one closes the list.
    consumed, closing = portfolio.key(4, "decide", 2), portfolio.key(7, "decide", 1)
    with (closing_(L5Store(career.database, run_id=career.run)) as store,
          closing_(L5Runtime.open(store, career.run, career.source)) as rt):
        expected = portfolio.public_inspection(rt)
        assert {row["edition_id"] for row in expected["edition_lists"] if row["applications"]} == {A, B}

        def reject(command, change, message="Closed Entry lists differ", read=portfolio.public_inspection):
            def tampered(owner, command_id):
                row = genuine(owner, command_id)
                if command_id != command:
                    return row
                if change is None:
                    return None
                row = row.model_copy(deep=True)
                change(row.result["entry"]["portfolio_result"])
                return row
            monkeypatch.setattr(portfolio, "receipt", tampered)
            with pytest.raises(G2IntegrityError, match=message):
                read(rt)
            monkeypatch.setattr(portfolio, "receipt", genuine)

        def record(**changes):
            return lambda result: result["closed"][0].update(changes)

        reject(closing, None, "lacks exact Saved history")
        reject(consumed, None, "lacks exact Saved history")
        reject(closing, lambda result: result["closed"].clear())
        reject(closing, record(edition_id="synthetic-portfolio-foreign"))
        reject(closing, lambda result: result["closed"].append(
            {**result["closed"][0], "edition_id": "synthetic-portfolio-foreign"}))
        reject(closing, record(applications=1))
        reject(closing, record(fingerprint="0" * 64))
        reject(consumed, lambda result: result["applications"].pop(
            next(i for i, a in enumerate(result["applications"]) if a["edition_id"] == A)))
        reject(consumed, lambda result: next(
            a for a in result["applications"] if a["edition_id"] == A).update(priority=99))
        reject(consumed, lambda result: result.update(applications=[
            a for a in result["applications"] if a["edition_id"] != A]))

        # Three receipts that agree about A having no list, while the last decision still carries one.
        last = portfolio.key(7, "decide", 2)
        of_a = [a for a in genuine(rt, consumed).result["entry"]["portfolio_result"]["applications"]
                if a["edition_id"] == A]

        def late(owner, command_id):
            row = genuine(owner, command_id)
            if command_id not in (consumed, closing, last):
                return row
            row = row.model_copy(deep=True)
            result = row.result["entry"]["portfolio_result"]
            rows = [a for a in result["applications"] if a["edition_id"] != A] + (of_a if command_id == last else [])
            result.update(applications=sorted(rows, key=lambda a: (a["player_id"], a["edition_id"], a["origin"])))
            if command_id == closing:
                result["closed"].clear()
            return row
        monkeypatch.setattr(portfolio, "receipt", late)
        with pytest.raises(G2IntegrityError, match="Closed Entry lists differ"):
            portfolio.public_inspection(rt)
        monkeypatch.setattr(portfolio, "receipt", genuine)
        assert portfolio.public_inspection(rt) == expected

    # Once A is past, the view no longer reads its list, but its own pages check the same evidence.
    with career.serve() as tour:
        _week(tour, 9, {9: A})
        assert tour.view()["entry_portfolio"]["past_editions"] == 1
    from beta_engine.experiment_gen2 import entry_lists

    with (closing_(L5Store(career.database, run_id=career.run)) as store,
          closing_(L5Runtime.open(store, career.run, career.source)) as rt):
        reads = (entry_lists.past_page, lambda owner: entry_lists.edition_page(owner, A))
        before = [read(rt) for read in reads]
        assert before[1]["total_count"] == len(
            next(row for row in expected["edition_lists"] if row["edition_id"] == A)["applications"])
        for read in reads:
            reject(closing, None, "lacks exact Saved history", read)
            reject(consumed, None, "lacks exact Saved history", read)
            reject(closing, lambda result: result["closed"].clear(), read=read)
            reject(closing, record(edition_id="synthetic-portfolio-foreign"), read=read)
            reject(closing, record(applications=1), read=read)
            reject(closing, record(fingerprint="0" * 64), read=read)
            reject(consumed, lambda result: next(
                a for a in result["applications"] if a["edition_id"] == A).update(priority=99), read=read)
        assert [read(rt) for read in reads] == before


def test_v2_open_career_reads_each_shown_decision_once_and_still_refuses_a_damaged_one(tmp_path, monkeypatch):
    _, career = _create(tmp_path, "kept", "--experimental-entry-result", V2)
    with career.serve() as tour:
        for week in range(1, 9):
            _week(tour, week, {})
    bench.configure_benchmark_runtime()
    from beta_engine.experiment_gen2 import closed_seasons, native_entry_portfolio as portfolio
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    monkeypatch.delenv(closed_seasons.FLAG, raising=False)
    decoded, genuine = [], portfolio.entry_evidence.read_result
    monkeypatch.setattr(portfolio.entry_evidence, "read_result",
                        lambda rt, entry: decoded.append(entry["week"]) or genuine(rt, entry))
    consumed, closing = portfolio.key(4, "decide", 2), portfolio.key(7, "decide", 1)
    with (closing_(L5Store(career.database, run_id=career.run)) as store,
          closing_(L5Runtime.open(store, career.run, career.source)) as rt):
        expected = portfolio.public_inspection(rt)
        monkeypatch.setenv(closed_seasons.FLAG, "1")
        assert portfolio.public_inspection(rt) == expected
        assert {consumed, closing} <= rt.shown_applications.keys()
        del decoded[:]
        assert portfolio.public_inspection(rt) == expected and decoded == []
        # The kept lists hold no private column, and another package never gets them.
        kept = [app for _, _, decision in rt.shown_applications.values()
                for apps in (decision.lists or {}).values() for app in apps]
        assert kept and {app._fields for app in kept} == {("player_id", "origin", "status")}

        # Changed content of the consumed decision is refused on this path as well.
        digest, row = rt.history_receipt_row(consumed)
        archived = L5Runtime.history_receipt_row
        for change in (lambda rows: rows.pop(next(i for i, a in enumerate(rows) if a["edition_id"] == A)),
                       lambda rows: next(a for a in rows if a["edition_id"] == A).update(priority=99),
                       lambda rows: rows.__setitem__(slice(None), [a for a in rows if a["edition_id"] != A])):
            changed = row.model_copy(deep=True)
            change(changed.result["entry"]["portfolio_result"]["applications"])
            monkeypatch.setattr(L5Runtime, "history_receipt_row", lambda owner, command: (
                (digest, changed) if command == consumed else archived(owner, command)))
            rt.shown_applications = None
            with pytest.raises(G2IntegrityError, match="Closed Entry lists differ"):
                portfolio.public_inspection(rt)
        monkeypatch.setattr(L5Runtime, "history_receipt_row", archived)
        assert portfolio.public_inspection(rt) == expected

        # What was read before does not hide later damage of its archived row.
        with store.db:
            assert store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (b"damaged", digest)).rowcount == 1
        with pytest.raises(G2IntegrityError):
            portfolio.public_inspection(rt)


def test_v2_restore_fork_and_replay_across_a_closed_list(tmp_path):
    _, career = _create(tmp_path, "career", "--experimental-entry-result", V2)
    with career.serve() as tour:
        for week in range(1, 8):
            _week(tour, week, {})
        before = tour.view()  # W8: the next decision closes Edition A.
        closing = finish_due(tour, 8)
        assert [[row["edition_id"] for row in r["portfolio_result"]["closed"]] for r in _decisions(closing)] == [[A], []]
        parent = tour.view()
    career.fork(branch="v2-child", revision="v2-child-r1")
    with career.serve(branch="v2-child") as child:
        assert child.view()["entry_portfolio"] == parent["entry_portfolio"]
        child.restore(before["saved_head_revision_id"])
        assert child.view()["entry_portfolio"] == before["entry_portfolio"]
        again = finish_due(child, 8)
        assert [r["portfolio_result"] for r in again] == [r["portfolio_result"] for r in closing]
        child_head = child.view()["saved_head_revision_id"]
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == parent["saved_head_revision_id"]
    assert career.audit(branch="v2-child")["head"] == child_head
    assert career.audit()["head"] == parent["saved_head_revision_id"]


def test_v2_requires_an_owned_portfolio(tmp_path):
    with pytest.raises(subprocess.CalledProcessError):
        run_cli("create", tmp_path / "none.sqlite", "--name", "No portfolio", "--world", "official_fax_world",
                "--players", 8, "--seed", 802, "--experimental-entry-result", V2)
    assert not (tmp_path / "none.sqlite").exists()
