"""Cross-Run transfer with standalone files and real Preview, Confirm and Save."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from beta_engine.domain.run_packages import canonical_hash
from tests.api.test_calendar_tour_flow import inspect
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_saved_revision_history_api import ApiServer
from tests.support.synthetic_squash_packages import (
    CATEGORY, CLOCK, HOST, PLAN, POINTS, RULES, SERIES, WORLD, edition_request, season_setup,
)
from tests.support.synthetic_squash_season import (
    apply_package, historical_packages, history_rows, package_confirmation, post, saved_packages,
)
from tests.support.synthetic_squash_transfer import (
    DESTINATION, ORDER, ORIGIN, SourceOrder, already_imported, authored_points, create_origin,
    export_six, origin_snapshot,
    recover_leaf, write_leaf,
)
from tests.support.synthetic_squash_updates import (
    EARLY, LABEL, SPRING, _edit, award, early_proof, play_imported_spring, play_spring, second_setup,
)


def _links(key):
    if key == CATEGORY.package:
        return {f"{s.package}/{s.key}->{CATEGORY.package}/{CATEGORY.key}" for s in (SERIES, SPRING)}
    edges = set()
    for plan, series in ((PLAN, SERIES), (EARLY, SPRING)):
        targets = {SERIES.package: series.key, RULES.package: RULES.key,
                   POINTS.package: POINTS.key, WORLD: HOST.source_entity_id}
        edges.add(f"{plan.package}/{plan.key}->{key}/{targets[key]}")
    return edges


def _check_plans(state):
    for plan, week in ((EARLY, 4), (PLAN, 52)):
        data = edition_request(state, CLOCK.to_metadata(), plan_key=plan)
        assert data["week"]["week"] == week
        assert data["point_table"]["champion"] == 120
        assert data["host_country_code"] == "XAA"


def _add_dependency(server, document, pending):
    key = document.package_id
    review = DESTINATION.review(server, document)
    assert not any(review[k] for k in ("invalid", "conflicts", "updates", "unchanged"))
    assert set(review["automatically_resolvable"]) == _links(key)
    remaining = pending - _links(key)
    if key == SERIES.package:
        remaining |= _links(CATEGORY.package)
    assert set(review["unresolved"]) == remaining
    head = DESTINATION.save(server, review)
    state = saved_packages(server, head)
    if remaining:
        with pytest.raises(ValueError, match="Unresolved"):
            edition_request(state, CLOCK.to_metadata(), plan_key=EARLY)
    return head, remaining


def _receive(server, files):
    pending = set().union(*(_links(k) for k in (SERIES.package, RULES.package, POINTS.package, WORLD)))
    calendar = files[PLAN.package].read()
    assert len(pending) == 8 and len(calendar.entities) == 2 and not calendar.children
    head = apply_package(server, calendar, unresolved=tuple(sorted(pending)))
    state = saved_packages(server, head)
    assert len(state.entities) == 2
    with pytest.raises(ValueError, match="Unresolved sample_series/spring"):
        edition_request(state, CLOCK.to_metadata(), plan_key=EARLY)
    trace = [len(pending)]
    for key in ORDER[1:]:
        head, pending = _add_dependency(server, files[key].read(), pending)
        trace.append(len(pending))
    assert trace == [8, 8, 6, 4, 2, 0]
    assert len(history_rows(server, head)) == 1 + len(files)
    print("SAMPLE_TRANSFER_LINKS", trace, flush=True)
    return head


def _mapping(state):
    return {(e.source_package_id, e.source_entity_id): e.run_local_id for e in state.entities}


def _verify_copy(server, head, source, files):
    copied = saved_packages(server, head)
    assert (source.run_id, source.branch_id) == (ORIGIN.run, ORIGIN.branch)
    assert (copied.run_id, copied.branch_id) == (DESTINATION.run, DESTINATION.branch)
    assert len(copied.package_versions) == len(files) == 6
    assert _mapping(source).keys() == _mapping(copied).keys()
    assert _mapping(source)[PLAN.package, PLAN.key] != _mapping(copied)[PLAN.package, PLAN.key]
    assert _mapping(copied)[PLAN.package, PLAN.key] == 1
    for key, file in files.items():
        doc = file.read()
        assert recover_leaf(copied, key, doc.source_version) == recover_leaf(source, key, doc.source_version)
    _check_plans(copied)
    return copied


def _transfer(tmp_path, target):
    with TemporaryDirectory(dir=tmp_path) as directory:
        folder = Path(directory)
        with ApiServer(database_url=f"sqlite:///{folder / 'origin.sqlite'}") as sender:
            files, source = export_six(sender, folder)
        with ApiServer(database_url=f"sqlite:///{target}") as receiver:
            head = _receive(receiver, files)
            copied = _verify_copy(receiver, head, source, files)
        with ApiServer(database_url=f"sqlite:///{target}") as reopened:
            before = _dump(target)
            assert saved_packages(reopened, head) == copied
            for file in files.values():
                already_imported(reopened, copied, file.read())
            assert _dump(target) == before
    assert not folder.exists()
    print("SAMPLE_TRANSFER", len(copied.entities), source.fingerprint, copied.fingerprint, flush=True)
    return head, copied.fingerprint


@pytest.mark.pr_critical
def test_six_detached_imports_survive_removal_and_repeat_without_writes(tmp_path):
    target = tmp_path / "independent.sqlite"
    head, fingerprint = _transfer(tmp_path, target)
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        restored = saved_packages(server, head)
        assert restored.fingerprint == fingerprint
        _check_plans(restored)


@pytest.mark.pr_critical
def test_modified_bytes_or_another_source_cannot_pass_transfer_checks(tmp_path):
    setup = season_setup()
    leaves = {doc.package_id: doc for doc in setup.children}
    original = write_leaf(tmp_path / "table.json", leaves[POINTS.package])
    other = write_leaf(tmp_path / "rules.json", leaves[RULES.package])
    with pytest.raises(ValueError, match="Unexpected source fingerprint"):
        replace(other, fingerprint=original.fingerprint).read()
    original.path.write_bytes(original.path.read_bytes().replace(b'"champion":100', b'"champion":101'))
    with pytest.raises(ValueError, match="Transfer byte mismatch"):
        original.read()
    with pytest.raises(ValueError, match="Only standalone"):
        write_leaf(tmp_path / "bundle.json", setup)
    assert not (tmp_path / "bundle.json").exists()


@pytest.mark.pr_critical
@pytest.mark.parametrize("first_key", [SERIES.key, SPRING.key])
def test_partial_leaf_is_not_exported_as_its_complete_source(tmp_path, first_key):
    series = next(d for d in second_setup(season_setup()).children if d.package_id == SERIES.package)
    with ApiServer(database_url=f"sqlite:///{tmp_path / 'partial.sqlite'}") as server:
        create_origin(server)
        first = ORIGIN.save(server, ORIGIN.review(server, series),
                            selected_entities=[f"{SERIES.package}/{first_key}"])
        incomplete = origin_snapshot(server, first)
        assert len(incomplete.entities) == 1
        with pytest.raises(ValueError, match="Cannot reproduce"):
            recover_leaf(incomplete, SERIES.package, 2)
        next_review = ORIGIN.review(server, series)
        remaining = ({SERIES.key, SPRING.key} - {first_key}).pop()
        assert next_review["additions"] == [f"{SERIES.package}/{remaining}"]
        final = ORIGIN.save(server, next_review, selected_entities=next_review["additions"])
        complete = origin_snapshot(server, final)
        assert len(complete.entities) == 2
        if first_key == SERIES.key:
            assert recover_leaf(complete, SERIES.package, 2) == series
        else:
            # Allocation order is reversed. The Saved applied IDs are sorted.
            # Neither should silently establish a new source ordering.
            with pytest.raises(ValueError, match="Cannot reproduce"):
                recover_leaf(complete, SERIES.package, 2)
        assert origin_snapshot(server, first) == incomplete


@pytest.mark.pr_critical
def test_new_authored_table_is_independent_and_does_not_redirect_existing_plans(tmp_path):
    setup = second_setup(season_setup())
    with ApiServer(database_url=f"sqlite:///{tmp_path / 'author.sqlite'}") as server:
        head = apply_package(server, setup)
        local = _edit(server, head)
        file = write_leaf(tmp_path / "copy.json", authored_points(server, local))
        original = recover_leaf(historical_packages(server, head), POINTS.package, 2)
        review = DESTINATION.review(server, original)
        restored = DESTINATION.save(server, review, conflict_resolutions={LABEL: "use_source"})
        _check_plans(saved_packages(server, restored))
        assert file.read() == authored_points(server, local)
    with ApiServer(database_url=f"sqlite:///{tmp_path / 'reader.sqlite'}") as server:
        create_origin(server)
        initial = ORIGIN.save(server, ORIGIN.review(server, setup))
        doc = file.read()
        assert doc.provenance["revision_id"] == local
        proposal = ORIGIN.review(server, doc)
        assert proposal["additions"] == ["synthetic_local_points/opening-awards"]
        assert not proposal["updates"] and not proposal["conflicts"]
        final = ORIGIN.save(server, proposal)
        copied = origin_snapshot(server, final)
        assert award(copied) == award(origin_snapshot(server, initial))
        added, = recover_leaf(copied, doc.package_id, 1).entities
        assert added.payload["point_table"]["champion"] == 110
        _check_plans(copied)


@pytest.mark.pr_critical
def test_fresh_no_change_confirm_records_a_receipt_but_retry_is_read_only(tmp_path):
    target = tmp_path / "retry.sqlite"
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        setup = season_setup()
        head = apply_package(server, setup)
        state = saved_packages(server, head)
        with pytest.raises(ValueError, match="Select one known leaf"):
            recover_leaf(state, setup.package_id, 1)
        with pytest.raises(ValueError, match="Select one known leaf"):
            recover_leaf(state, POINTS.package, 99)
        document = recover_leaf(state, POINTS.package, 1)
        review = DESTINATION.review(server, document)
        assert review["unchanged"] == [LABEL]
        request = package_confirmation({"document": review["document"]}, review, "repeat-table")
        url = DESTINATION.packages(server) + "/confirm"
        before = _dump(target)
        receipt = post(url, request, 200)
        assert receipt["already_applied"] and receipt["draft_version"] == review["draft_version"]
        assert receipt["state_fingerprint"] == state.fingerprint
        after = _dump(target)
        delta, = set(after) - set(before)
        assert "repeat-table" in delta and "receipt" in delta.lower()
        assert not set(before) - set(after)
        assert post(url, request, 200) == receipt
        assert _dump(target) == after
        assert len(history_rows(server, head)) == 2


@pytest.mark.pr_critical
@pytest.mark.parametrize(("choice", "expected"), [("keep_run", 110), ("use_source", 120)])
def test_same_version_transfer_needs_review_after_local_edit(tmp_path, choice, expected):
    target = tmp_path / "conflict.sqlite"
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        head = apply_package(server, second_setup(season_setup()))
        original = recover_leaf(saved_packages(server, head), POINTS.package, 2)
        file = write_leaf(tmp_path / "original.json", original)
        edited = _edit(server, head)
        local = saved_packages(server, edited)
        with pytest.raises(ValueError, match="Local change"):
            recover_leaf(local, POINTS.package, 2)
        before = _dump(target)
        review = DESTINATION.review(server, file.read())
        assert review["conflicts"] == [LABEL + ":local_divergence"]
        request = package_confirmation({"document": review["document"]}, review, "no-choice")
        post(DESTINATION.packages(server) + "/confirm", request, 409)
        assert _dump(target) == before
        saved = DESTINATION.save(server, review, conflict_resolutions={LABEL: choice})
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        final = saved_packages(server, saved)
        assert award(final).run_local_id == award(local).run_local_id
        assert award(final).payload["point_table"]["champion"] == expected
        assert historical_packages(server, edited) == local
        assert recover_leaf(historical_packages(server, head), POINTS.package, 2) == file.read()


@pytest.mark.smoke
@pytest.mark.long_season
def test_transferred_leaf_run_matches_independent_setup_through_w5(tmp_path):
    target = tmp_path / "tour.sqlite"
    head, fingerprint = _transfer(tmp_path, target)
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        transported = play_imported_spring(server, head)
        assert transported["setup"] == fingerprint
        view = inspect(server)
        assert view["state"]["week"]["week"] == 5
        after = view["tour_fingerprint"]
    with ApiServer(database_url=f"sqlite:///{target}") as server:
        restored = inspect(server)
        assert restored["saved"] and restored["tour_fingerprint"] == after
        assert early_proof(server, restored) == transported
    control = tmp_path / "setup.sqlite"
    with ApiServer(database_url=f"sqlite:///{control}") as server:
        baseline = play_spring(server, control)
    assert baseline["setup"] != transported["setup"]
    assert baseline["source"] != transported["source"]
    assert baseline["sport"] == transported["sport"]
    print("SAMPLE_TRANSFER_SPORT", canonical_hash(transported["sport"]), flush=True)


def _split_in_reverse(server, index_path):
    series = next(d for d in second_setup(season_setup()).children if d.package_id == SERIES.package)
    create_origin(server)
    preview = ORIGIN.review(server, series)
    order = SourceOrder.from_preview(preview)
    index_path.write_text(order.model_dump_json(), encoding="utf-8")
    initial = ORIGIN.save(server, preview, selected_entities=[f"{SPRING.package}/{SPRING.key}"])
    with pytest.raises(ValueError, match="Saved members"):
        recover_leaf(origin_snapshot(server, initial), SERIES.package, 2, order=order)
    final = ORIGIN.save(server, ORIGIN.review(server, series),
                        selected_entities=[f"{SERIES.package}/{SERIES.key}"])
    return final, series.source_fingerprint


def _check_altered_order(state, order):
    keys = order.ids
    for invalid in (keys[:1], keys + ("extra",), (keys[0],) * 2, (keys[0], "unknown")):
        bad = order.model_copy(update={"ids": invalid})
        with pytest.raises(ValueError, match="Saved members"):
            recover_leaf(state, SERIES.package, 2, order=bad)
    with pytest.raises(ValueError, match="different source"):
        recover_leaf(state, SERIES.package, 2, order=order.model_copy(update={"fingerprint": "0" * 64}))
    with pytest.raises(ValueError, match="Cannot reproduce"):
        recover_leaf(state, SERIES.package, 2, order=order.model_copy(update={"ids": keys[::-1]}))


@pytest.mark.pr_critical
def test_saved_source_order_survives_reverse_selection_and_a_second_transfer(tmp_path):
    path = tmp_path / "reverse.sqlite"
    index_path = tmp_path / "source-order.json"
    with ApiServer(database_url=f"sqlite:///{path}") as sender:
        head, expected = _split_in_reverse(sender, index_path)
    with ApiServer(database_url=f"sqlite:///{path}") as sender:
        before = _dump(path)
        state = origin_snapshot(sender, head)
        assert [e.source_entity_id for e in state.entities] == [SPRING.key, SERIES.key]
        order = SourceOrder.model_validate_json(index_path.read_bytes())
        assert order.ids == (SERIES.key, SPRING.key)
        _check_altered_order(state, order)
        doc = recover_leaf(state, SERIES.package, 2, order=order)
        assert doc.source_fingerprint == expected
        file = write_leaf(tmp_path / "series.json", doc)
        assert before == _dump(path)
    index_path.unlink()
    with ApiServer(database_url=f"sqlite:///{tmp_path / 'receiver.sqlite'}") as receiver:
        unresolved = tuple(sorted(_links(CATEGORY.package)))
        head = apply_package(receiver, file.read(), unresolved=unresolved)
        restored = recover_leaf(saved_packages(receiver, head), SERIES.package, 2)
        assert restored.source_fingerprint == expected
        print("SAMPLE_ORDER_RECOVERED", expected, flush=True)
