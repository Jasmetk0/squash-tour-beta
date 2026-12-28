"""Visible-history benchmark controls with small synthetic responses."""

import asyncio
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from tools import bench_gen2_recovery as lab


def _case():
    position = dict(run_id="r", branch_id="b", draft_version=1, saved_head_revision_id="h",
                    checkpoint_fingerprint="c", tour_fingerprint="t")
    editions = [{"edition_id": "closed"}]
    old = {"source_fingerprint": "a", "points": 2}
    live = {"source_fingerprint": "b", "points": 3}
    full = dict(**position, state=dict(receipts=[1, 2], rankings=[1, 2]),
                edition_evidence={"live": 3, "closed": 2}, contributions={"p": [old, old, live]})
    catalog = dict(schema_version="gen2_deferred_history.v2", complete=False,
                   seasons=[dict(season_index=0, editions=editions)], receipts=2, earlier_rankings=1)
    view = dict(**position, state=dict(rankings=[2]), deferred_history=catalog,
                edition_evidence={"live": 3}, contributions={"p": [live]})
    part = dict(**position, schema_version="gen2_closed_history.v1", editions=editions,
                edition_evidence={"closed": 2}, contributions={"p": [old, old]})
    return full, view, part


def _probe(view, part=None):
    async def detail(*, season_index, edition_id):
        assert season_index == 0 and edition_id is None
        return part

    routes = [] if part is None else [SimpleNamespace(name="closed_history", endpoint=detail)]
    return asyncio.run(lab._overview(SimpleNamespace(routes=routes), view, nullcontext))


def test_equal_projection_preserves_repeated_contributions():
    full, view, part = _case()
    original = _probe(full)
    assert original == _probe(view, part)
    assert original["contribution_rows"] == 3
    part["contributions"]["p"].pop()
    assert original != _probe(view, part)


def test_wrong_position_and_missing_evidence_are_rejected():
    _, view, part = _case()
    with pytest.raises(ValueError, match="position"):
        _probe(view, {**part, "draft_version": 2})
    with pytest.raises(ValueError, match="missing"):
        _probe(view, {**part, "edition_evidence": {}})
