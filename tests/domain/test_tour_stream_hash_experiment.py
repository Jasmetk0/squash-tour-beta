"""Streaming Tour canonical hash preserves byte equivalence and memo order."""
import hashlib
import json

import pytest
from pydantic import BaseModel, ConfigDict
from beta_engine.domain.tournaments import calendar_global_slots as slots


class Item(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    label: str
    value: int


class Tour(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    receipts: tuple[Item, ...]
    rankings: tuple[Item, ...]
    transitions: tuple[Item, ...]
    run_id: str = 'rč"😀'
    metadata: dict[str, str] = {"x": "\nč"}


@pytest.mark.parametrize("cap", [0, 1, 7, 65536])
@pytest.mark.parametrize("n", [0, 1, 7, 31])
def test_streamed_tour_hash(monkeypatch, cap, n):
    monkeypatch.setattr(slots, "GlobalTourState", Tour)
    monkeypatch.setattr(slots, "MAX_TOUR_ELEMENT_ENCODINGS", cap)
    items = tuple(Item(label=f"i{i}č", value=i) for i in range(n))
    tour = Tour(receipts=items, rankings=items[::-1], transitions=items[:1])
    scope = {}
    for value in (tour, tour.model_copy(update={"rankings": items}), tour):
        expected = hashlib.sha256(json.dumps(value.model_dump(mode="json"), sort_keys=True,
                            separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
        assert slots._incremental_tour_fingerprint(value, scope) == expected
        assert len(scope["tour_element_json"]) <= cap
    class Sub(Tour):
        pass
    assert slots._incremental_tour_fingerprint(Sub(**tour.model_dump()), {}) is None


@pytest.mark.parametrize("size", [0, 1024, 1024*1024-1, 1024*1024+1])
def test_hybrid_size_branches(monkeypatch, size):
    monkeypatch.setattr(slots, "GlobalTourState", Tour)
    item = Item(label="x"*size+"č", value=1)
    tour = Tour(receipts=(item,), rankings=(), transitions=())
    scope = {}
    expected = hashlib.sha256(json.dumps(tour.model_dump(mode="json"), sort_keys=True,
                            separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
    assert slots._incremental_tour_fingerprint(tour, scope) == expected
    assert slots._incremental_tour_fingerprint(tour, scope) == expected
