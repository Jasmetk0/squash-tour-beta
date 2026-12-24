"""Small review/lineage controls. Real setup population is a separate witness."""

from contextlib import closing
from types import SimpleNamespace as Record

import pytest

from beta_engine.experiment_gen2 import fax_neutral_setup as neutral
from beta_engine.experiment_gen2 import fax_setup_four_opening as four
from beta_engine.experiment_gen2 import fax_setup_health as health
from beta_engine.experiment_gen2.l5audit import audit_fax_w1_pilot
from beta_engine.experiment_gen2.l5store import (
    FAX_SETUP_CREATION,
    FAX_SETUP_FOUR_FRESH_HEALTH,
    FAX_SETUP_FOUR_OPENING_FRAME,
    FAX_SETUP_FOUR_PRESTART_DRAW,
    FAX_SETUP_FRESH_HEALTH,
    FAX_SETUP_PRESTART_DRAW,
    FAX_SETUP_SOURCES,
    FAX_W1_PILOT_SAVE,
    L5Store,
    digest_text,
)
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text
from tests.experiment_gen2.test_fax_w1_pilot_authority import _append


def _receipt(command, body):
    return {
        "command": command,
        "review": body,
        "review_fingerprint": digest_text(u_text(body)),
    }


def _draw(kind):
    own = {"run_id": "run", "branch_id": "branch"}
    details = {
        "schema": "fax_setup_four_prestart_draw_review.v1",
        **own,
        "parent": ["entry", "b" * 64],
        "run_package_state": "c" * 64,
        **four._scope(),
    }
    receipt = _receipt("confirm_reviewed_four_prestart_draw.v1", details)
    header = {
        **own,
        "kind": kind,
        "sequence": 7,
        "revision_id": "draw",
        "parent_revision_id": "entry",
        "parent_root": "b" * 64,
        "components": {"run_package_state": "c" * 64, "player_lifecycle": "d" * 64},
        "steps": [digest_text(u_text(receipt))],
        "top": {"fax_setup_origin": "e" * 64},
        "checkpoint_fingerprint": None,
        "tour_fingerprint": None,
    }
    return header, receipt


def _install_health_spy(monkeypatch):
    component = {"states": [{"fixture_without_sport": True}]}
    calls = []

    def prepare(origin, parent, draw, population):
        calls.append((origin, parent, draw, population))
        return component, _receipt(
            health.COMMAND,
            {
                "schema_version": "fax_setup_fresh_opening_health_review.v1",
                **origin,
                "expected_parent": list(parent),
                "draw_step": draw["steps"][0],
                health.HEALTH: digest_text(u_text(component)),
            },
        )

    monkeypatch.setattr(health, "prepare_health", prepare)
    return component, calls


def test_four_health_keeps_stock_identity_component_and_exact_draw_binding(monkeypatch):
    component, calls = _install_health_spy(monkeypatch)
    origin = {"run_id": "run", "branch_id": "branch"}
    draw, reviewed = _draw(FAX_SETUP_FOUR_PRESTART_DRAW)
    parent = draw["revision_id"], digest_text(u_text(draw))

    header, summary, receipt, actual = neutral._health_projection(
        origin,
        parent,
        draw,
        {},
        four_draw_receipt=reviewed,
    )
    assert calls == [(origin, parent, draw, {})]
    assert actual is component
    assert receipt["command"] == four.FOUR_HEALTH_COMMAND
    assert summary["phase"] == four.FOUR_HEALTH_PHASE
    assert header["kind"] == FAX_SETUP_FOUR_FRESH_HEALTH
    assert (header["parent_revision_id"], header["parent_root"]) == parent
    assert header["tour_fingerprint"] is header["checkpoint_fingerprint"] is None
    assert header["components"] == {
        **draw["components"],
        health.HEALTH: digest_text(u_text(component)),
    }
    assert four.reviewed_frame_scope(header, receipt) == {
        **four._scope(),
        "draw_step": draw["steps"][0],
        "run_package_state": draw["components"]["run_package_state"],
    }


def test_pair_health_retains_legacy_header_receipt_and_model_bytes(monkeypatch):
    component, _ = _install_health_spy(monkeypatch)
    origin = {"run_id": "run", "branch_id": "branch"}
    draw, _ = _draw(FAX_SETUP_PRESTART_DRAW)
    parent = draw["revision_id"], digest_text(u_text(draw))
    _, stock = health.prepare_health(origin, parent, draw, {})
    header, summary, actual, model = neutral._health_projection(
        origin, parent, draw, {}
    )
    step = digest_text(u_text(stock))
    assert actual == stock and model is component
    assert header["kind"] == FAX_SETUP_FRESH_HEALTH
    assert header["revision_id"] == f"saved-revision-{step[:32]}"
    assert header["steps"] == [step]
    assert summary["phase"] == "fresh_opening_health_confirmed"


@pytest.mark.parametrize(
    "change", ["following", "materialize_003", "package", "stale_parent"]
)
def test_four_scope_rejects_rehashed_changed_review(monkeypatch, change):
    _install_health_spy(monkeypatch)
    draw, receipt = _draw(FAX_SETUP_FOUR_PRESTART_DRAW)
    reviewed = dict(receipt["review"])
    if change == "following":
        reviewed["following_plan_fingerprint"] = "0" * 64
    elif change == "materialize_003":
        reviewed["materialized_draw_edition_ids"] += ["FAX-ACCEPT-WT-003"]
    elif change == "package":
        reviewed["run_package_state"] = "0" * 64
    else:
        reviewed["parent"] = ["former-entry", "0" * 64]
    forged = _receipt(receipt["command"], reviewed)
    draw["steps"] = [digest_text(u_text(forged))]
    with pytest.raises(
        G2IntegrityError, match="foreign FOLLOWING|reviewed Stage 7 Draw"
    ):
        neutral._health_projection(
            {"run_id": "run", "branch_id": "branch"},
            ("draw", digest_text(u_text(draw))),
            draw,
            {},
            four_draw_receipt=forged,
        )


def test_four_preview_and_pair_preview_cannot_cross(monkeypatch):
    base = {"steps": 7, "phase": four.FOUR_HEALTH_PHASE}
    monkeypatch.setattr(neutral, "audit_setup", lambda *_a, **_kw: base)
    with pytest.raises(G2ConflictError, match="matching Health mode"):
        neutral.preview_reviewed_opening_frame(
            None, run_id="run", branch_id="branch", expected_head=("health", "root")
        )
    base["phase"] = "fresh_opening_health_confirmed"
    with pytest.raises(G2ConflictError, match="matching Health mode"):
        neutral.preview_reviewed_four_edition_opening_frame(
            None, run_id="run", branch_id="branch", expected_head=("health", "root")
        )


def test_four_frame_rejects_play_even_with_hash_valid_structural_headers(tmp_path):
    with closing(L5Store(tmp_path / "fake-shape.sqlite", create=True)) as store:
        head = _append(store, None, 1, FAX_SETUP_CREATION)
        for sequence in range(2, 7):
            head = _append(store, head, sequence, FAX_SETUP_SOURCES, steps=("forge",))
        draw = _append(store, head, 7, FAX_SETUP_FOUR_PRESTART_DRAW, steps=("forge",))
        health_head = _append(
            store, draw, 8, FAX_SETUP_FOUR_FRESH_HEALTH, steps=("forge",)
        )
        frame = _append(
            store, health_head, 9, FAX_SETUP_FOUR_OPENING_FRAME, steps=("forge",)
        )
        assert store.authenticated_lineage("run", "branch")[0][:2] == frame
        with pytest.raises(
            G2IntegrityError, match="stage-nine opening and bounded Saves"
        ):
            audit_fax_w1_pilot(store, "run", "branch", expected_head=frame)
        _append(store, frame, 10, FAX_W1_PILOT_SAVE, steps=("forge",))
        with pytest.raises(
            G2IntegrityError, match="terminal and inert|authenticated frame"
        ):
            store.authenticated_lineage("run", "branch")


def test_inert_frame_dispatch_shares_encoder_with_explicit_no_mirror(monkeypatch):
    from beta_engine.experiment_gen2 import fax_setup_opening_frame as frame
    from beta_engine.experiment_gen2 import runtime_l5

    _install_health_spy(monkeypatch)
    origin = {"run_id": "run", "branch_id": "branch"}
    draw, reviewed = _draw(FAX_SETUP_FOUR_PRESTART_DRAW)
    stage8, _, health_receipt, _ = neutral._health_projection(
        origin,
        ("draw", digest_text(u_text(draw))),
        draw,
        {},
        four_draw_receipt=reviewed,
    )
    parent = stage8["revision_id"], digest_text(u_text(stage8))
    in_memory = Record(closed={}, close=lambda: None)
    prepared = []

    def prepare_input(_store, owner, saved, header, *, four_scope=None):
        assert (owner, saved, header) == (origin, parent, stage8)
        assert four_scope == four.reviewed_frame_scope(stage8, health_receipt)
        return Record(head_id="frame", world=Record(players=("fixture",)))

    def encode(_opening, rt, run_id, branch_id, facts, *, use_stock_mirror):
        assert rt is in_memory and (run_id, branch_id) == ("run", "branch")
        assert not use_stock_mirror
        prepared.append(facts)
        return Record(
            top={"fax_setup_origin": "origin"},
            components={"physical": "manifest"},
            summary="summary",
            checkpoint_fingerprint="cp",
            tour_fingerprint="tour",
            index_rows=[],
        )

    monkeypatch.setattr(frame, "_prepare_input", prepare_input)
    monkeypatch.setattr(runtime_l5, "L5Runtime", lambda *_: in_memory)
    monkeypatch.setattr(runtime_l5, "prepare_starting_frame", encode)
    monkeypatch.setattr(runtime_l5, "enabled", lambda: True)
    monkeypatch.setattr(runtime_l5, "CHECK", False)
    monkeypatch.setattr(runtime_l5, "LIFE_WINDOW", 0)
    # No store buffer methods are available: frame encoding may only queue.
    store = Record(counters=None)
    with frame.prepare_opening_frame(
        store,
        origin,
        parent,
        stage8,
        inactive="inert",
        four_health_receipt=health_receipt,
    ) as (header, step, sink):
        assert prepared[0]["phase"] == four.FOUR_FRAME_PHASE
        assert header["kind"] == FAX_SETUP_FOUR_OPENING_FRAME
        assert (header["parent_revision_id"], header["parent_root"]) == parent
        assert (
            step["command"] == four.FOUR_FRAME_COMMAND
            and step["review"]["game_count"] == 0
        )
        assert all(step["review"][k] == v for k, v in four._scope().items())
        assert sink.pending == {header["steps"][0]: u_text(step)}
