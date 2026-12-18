"""Focused read-only selector fences. No optimizer, game, or live runtime."""

from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from beta_engine.domain.saved_run_package_component import RUN_PACKAGE_COMPONENT_KEY
from beta_engine.experiment_gen2 import fax_four_w1_draw as selector
from beta_engine.experiment_gen2.l2 import CP_KEY, TOUR_KEY
from beta_engine.experiment_gen2.l5store import FAX_SETUP_SCHEMA, digest_text
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text

_FIRST = ("opening", "a" * 64)
_CURRENT = ("after-adopt", "b" * 64)


def _inputs():
    week = Mock()
    week.model_dump.return_value = {"season_index": 0, "week": 1}
    week.ordinal = 0
    root = Mock()
    root.model_dump.return_value = {
        "schema_version": "fax_sporting_root.v1",
        "run_id": "run",
    }
    proof = SimpleNamespace(
        run_id="run",
        branch_id="branch",
        head=_CURRENT,
        allowed_review_heads=(_FIRST, _CURRENT),
        clock=object(),
        competition_root=root,
        checkpoint_fingerprint="c" * 64,
        package_fingerprint="p" * 64,
    )
    frame = {
        "run_id": "run",
        "branch_id": "branch",
        "competition_root_saved_head": _FIRST[0],
        "week": week.model_dump.return_value,
        "slot_cursor": 0,
    }
    tour = {"frame": frame, "seqs": {}}
    header = {
        "sequence": 9,
        "run_id": "run",
        "branch_id": "branch",
        "sporting_branch_id": "branch",
        "checkpoint_fingerprint": proof.checkpoint_fingerprint,
        "tour_fingerprint": digest_text(u_text(tour)),
        "payload_schema_version": FAX_SETUP_SCHEMA,
        "components": {
            RUN_PACKAGE_COMPONENT_KEY: "packages",
            CP_KEY: "checkpoint",
            TOUR_KEY: "tour",
        },
    }
    signed = SimpleNamespace(
        week=week,
        slot_cursor=0,
        editions=(),
        competition_root_saved_head=_FIRST[0],
    )
    blobs = {
        "packages": {"checked": "package"},
        "tour": tour,
        "root": root.model_dump.return_value,
        "checkpoint": {"root_cp": "root", "seqs": {"cp.events": {"count": 0}}},
    }
    store = Mock()
    store.read_header.return_value = header
    store.get_json.side_effect = blobs.__getitem__
    runtime = SimpleNamespace(
        header={**header, "sequence": 10},
        signed=signed,
        state=signed,
        saved=SimpleNamespace(events=()),
        pending=[],
        store=store,
        _logical=lambda x: x,
    )
    return runtime, proof, {_FIRST: deepcopy(header)}, blobs


def test_new_review_uses_original_signed_cursor_and_keeps_003_future(monkeypatch):
    runtime, proof, lineage, blobs = _inputs()
    eid = selector.FOUR_W1_DRAW_IDS[-1]
    src = SimpleNamespace(
        schema_version="fax_reference_player_draw.v1",
        source_event=SimpleNamespace(
            start_season_week=2, end_season_week=2, event_id=eid, season="2000/2001"
        ),
        draw=SimpleNamespace(run_id="run", branch_id="branch", event_id=eid),
        live_qualification=None,
        run_package_state_fingerprint=proof.package_fingerprint,
    )
    extract = Mock(return_value=src)
    freeze = Mock()
    monkeypatch.setattr(selector, "read_saved_fax_draw", extract)
    monkeypatch.setattr(selector, "freeze_knockout_feeder_plan", freeze)
    selector._saved_plan(runtime, proof, "2000/2001", lineage, _FIRST, eid)
    runtime.store.read_header.assert_called_once_with("run", *_FIRST)
    assert (
        extract.call_args.args[0]["content"][TOUR_KEY]["state"]
        is blobs["tour"]["frame"]
    )
    freeze.assert_called_once_with(
        source=src,
        source_saved_revision_id=_FIRST[0],
        source_saved_content_hash=_FIRST[1],
        calendar=proof.clock,
    )
    assert selector._pending(runtime, proof, "2000/2001", lineage) == (
        "FAX-ACCEPT-WT-001",
        "FAX-ACCEPT-WT-002",
        "FAX-ACCEPT-WT-003",
    )
    assert selector.FOUR_W1_PLAY_IDS == selector.FOUR_W1_DRAW_IDS[:2]


@pytest.mark.parametrize(
    "case", ["004", "unlisted", "advanced", "foreign", "changed_package"]
)
def test_selector_rejects_bad_original_source_before_stock_extraction(
    monkeypatch, case
):
    runtime, proof, lineage, blobs = _inputs()
    eid = selector.FOUR_W1_DRAW_IDS[-1]
    source = _FIRST
    if case == "004":
        eid = "FAX-ACCEPT-WT-004"
    elif case == "unlisted":
        source = ("foreign-root", "e" * 64)
    elif case == "advanced":
        blobs["tour"]["frame"]["slot_cursor"] = 1
        # The persisted cursor itself, not a bad physical fingerprint, must reject.
        committed = runtime.store.read_header.return_value
        committed["tour_fingerprint"] = digest_text(u_text(blobs["tour"]))
        lineage[_FIRST] = deepcopy(committed)
    elif case == "foreign":
        committed = runtime.store.read_header.return_value
        committed["branch_id"] = "foreign"
        lineage[_FIRST] = deepcopy(committed)
    elif case == "changed_package":
        runtime.header["components"] = {RUN_PACKAGE_COMPONENT_KEY: "other"}
    extract = Mock(side_effect=AssertionError("Must not reach the stock extractor"))
    monkeypatch.setattr(selector, "read_saved_fax_draw", extract)
    with pytest.raises(G2IntegrityError):
        selector._saved_plan(runtime, proof, "2000/2001", lineage, source, eid)
    extract.assert_not_called()


def test_consumed_binding_uses_earlier_source_not_current_cursor(monkeypatch):
    runtime, proof, lineage, _ = _inputs()
    eid = selector.FOUR_W1_DRAW_IDS[-1]
    authority = SimpleNamespace(
        edition=SimpleNamespace(edition_id=eid, week=SimpleNamespace(ordinal=1)),
        canonical_binding=SimpleNamespace(
            saved_revision_id=_FIRST[0], saved_content_hash=_FIRST[1]
        ),
        result_confirmed=False,
        tournament_fingerprint=None,
        draw=object(),
    )
    runtime.signed.editions = (authority,)
    src = SimpleNamespace(
        source_event=SimpleNamespace(start_season_week=2),
        draw=authority.draw,
    )
    plan = SimpleNamespace(source=src)
    read = Mock(return_value=plan)
    monkeypatch.setattr(selector, "_saved_plan", read)
    monkeypatch.setattr(selector, "opening_schedule", lambda _: "stock")
    binding_builder = Mock(return_value=authority.canonical_binding)
    monkeypatch.setattr(
        selector,
        "NativeCanonicalDrawBinding",
        SimpleNamespace(from_plan=binding_builder),
    )
    assert (
        selector._pending(runtime, proof, "2000/2001", lineage)
        == selector.FOUR_W1_PLAY_IDS
    )
    read.assert_called_once_with(runtime, proof, "2000/2001", lineage, _FIRST, eid)
    (
        authority.canonical_binding.saved_revision_id,
        authority.canonical_binding.saved_content_hash,
    ) = _CURRENT
    with pytest.raises(G2IntegrityError, match="earlier Saved source"):
        selector._pending(
            runtime, proof, "2000/2001", {**lineage, _CURRENT: runtime.header}
        )


def test_real_sqlite_replay_ancestry_uses_old_source_with_actual_newer_pointer(
    tmp_path,
):
    from contextlib import closing

    from beta_engine.experiment_gen2.fax_neutral_setup import create_neutral_setup
    from beta_engine.experiment_gen2.l5store import (
        FAX_SETUP_PACKAGES,
        FAX_SETUP_POPULATION,
        FAX_SETUP_SOURCES,
        L5Store,
    )
    from beta_engine.experiment_gen2.ledger import G2ConflictError
    from tests.experiment_gen2.test_fax_neutral_setup import _owner, _position

    path = tmp_path / "lineage.sqlite"
    created = create_neutral_setup(path, display_name="Replay offset witness")
    scope = _owner(created)
    origin = _position(created)
    with closing(L5Store(path, run_id=scope["run_id"])) as store:
        first_header = store.read_header(scope["run_id"], *origin)

        def append(kind, head, *, previous, sequence):
            header = {
                **first_header,
                "kind": kind,
                "sequence": sequence,
                "revision_id": head,
                "parent_revision_id": previous[0],
                "parent_root": previous[1],
            }
            root = store.put_revision(header)
            store.move_branch(**scope, revision_id=head, root=root, expected=previous)
            return head, root

        reviewed = append(FAX_SETUP_SOURCES, "reviewed", previous=origin, sequence=2)
        future = append(FAX_SETUP_PACKAGES, "future", previous=reviewed, sequence=3)
        rows = tuple(store.authenticated_lineage(**scope, expected_head=future))
        proof = SimpleNamespace(
            **scope, head=reviewed, allowed_review_heads=(origin, reviewed, future)
        )
        runtime = SimpleNamespace(
            store=store,
            header=store.read_header(scope["run_id"], *reviewed),
            _replay=True,
            _four_w1_replay_chain=rows,
        )
        ancestry = selector._review_ancestry(runtime, proof)
        assert tuple(ancestry) == (reviewed, origin)
        assert future not in ancestry
        assert store.branch_head(**scope) == future
        with pytest.raises(G2IntegrityError, match="unverified Saved source"):
            selector._saved_plan(
                runtime, proof, "2000/2001", ancestry, future, "FAX-ACCEPT-WT-003"
            )

        runtime._replay = False
        with pytest.raises(G2ConflictError, match="HEAD changed"):
            selector._review_ancestry(runtime, proof)
        runtime._replay = True
        runtime._four_w1_replay_chain = rows[1:]
        with pytest.raises(G2IntegrityError, match="actual authenticated tip"):
            selector._review_ancestry(runtime, proof)
        runtime._four_w1_replay_chain = (rows[0], rows[2])
        with pytest.raises(G2IntegrityError, match="one exact historic source"):
            selector._review_ancestry(runtime, proof)
        runtime._four_w1_replay_chain = rows
        append(FAX_SETUP_POPULATION, "newer-tip", previous=future, sequence=4)
        with pytest.raises(G2IntegrityError, match="actual authenticated tip"):
            selector._review_ancestry(runtime, proof)
