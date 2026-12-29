"""The schedule index retains complete immutable ledger evidence."""
from types import SimpleNamespace as NS

import pytest

from beta_engine.domain.tournaments import calendar_global_slots as gs, native_cross_week as cross
from beta_engine.domain.tournaments.configured_qmain import CROSS_BINDING_SCHEMA


def authority(eid, *, fingerprint=None):
    return NS(
        edition=NS(edition_id=eid, schema_version="calendar_tournament_edition.v4"),
        canonical_binding=NS(
            schema_version=CROSS_BINDING_SCHEMA, main_repair=None, post_draw_revision_fingerprints=(),
        ),
        tournament_fingerprint=None, execution_fingerprint=fingerprint or eid,
        draw=object(),
    )


def slot(*ids, authorities=()):
    return gs.GlobalSlot.model_construct(
        scheduled=tuple(NS(edition_id=eid, match_id=f"{eid}:{i}") for i, eid in enumerate(ids)),
        authorities=authorities,
    )


@pytest.mark.parametrize("wanted", [set(), {"a"}, {"a", "b", "missing"}])
def test_slot_index_preserves_shared_slot_identity_and_repetitions(wanted):
    shared = slot("a", "b", "a", "foreign")
    second = slot("b")
    unrelated = slot("foreign")
    history = (shared, second, unrelated, shared, NS())
    expected = {
        eid: tuple(s for s in history if isinstance(s, gs.GlobalSlot)
                   and any(m.edition_id == eid for m in s.scheduled))
        for eid in wanted
    }
    expected = {eid: entries for eid, entries in expected.items() if entries}
    observed = gs._slots_by_edition(history, wanted)
    assert observed.keys() == expected.keys()
    for eid, entries in expected.items():
        assert tuple(map(id, observed[eid])) == tuple(map(id, entries))
    if "a" in wanted:
        assert observed["a"][0].scheduled[-1].edition_id == "foreign"


def test_many_editions_read_each_scheduled_match_once():
    reads = []

    class Match:
        def __init__(self, eid):
            self.eid = eid

        @property
        def edition_id(self):
            reads.append(self.eid)
            return self.eid

    ids = {str(i) for i in range(80)}
    history = tuple(gs.GlobalSlot.model_construct(
        scheduled=tuple(Match(eid) for eid in sorted(ids))
    ) for _ in range(5))
    observed = gs._slots_by_edition(history, ids)
    assert len(reads) == 400
    assert len(observed) == 80
    assert all(tuple(map(id, entries)) == tuple(map(id, history)) for entries in observed.values())


def test_completed_canonical_projection_passes_full_selected_evidence(monkeypatch):
    a, b = authority("a"), authority("b")
    shared = slot("a", "b", "a", authorities=(a, b))
    extra = slot("b", authorities=(b,))
    seen = []

    def result(authority, relevant, *, owner):
        seen.append((authority.edition.edition_id, tuple(map(id, relevant)), owner))
        return authority.edition.edition_id

    monkeypatch.setattr(gs, "completed_canonical_result", result)
    assert gs.completed_tournaments((shared, extra, shared), owner="branch") == ("a", "b")
    assert seen == [
        ("a", (id(shared), id(shared)), "branch"),
        ("b", (id(shared), id(extra), id(shared)), "branch"),
    ]
    seen.clear()
    assert gs.completed_tournaments((shared, extra), edition_ids={"b"}) == ("b",)
    assert seen == [("b", (id(shared), id(extra)), None)]


def test_cross_week_schedule_still_rejects_foreign_authority(monkeypatch):
    a, b = authority("a"), authority("b")
    foreign = authority("a", fingerprint="foreign")
    shared = slot("b", "a", authorities=(b, foreign))
    # Only the actual cross-week validator decides whether a selected slot
    # can be consumed; the indexing layer never filters foreign authorities.
    monkeypatch.setattr(cross, "expected_positions", lambda *args: {})
    state = NS(editions=(a, b), week=NS(ordinal=3))
    checkpoint = NS(global_slots=(), history_global_slots=(shared,))
    with pytest.raises(ValueError, match="foreign frozen Edition authority"):
        gs.next_schedule(state, checkpoint)


def test_repaired_q_slot_requires_a_matching_revision_prefix_without_template_replacement():
    current, earlier = authority("a"), authority("a", fingerprint="earlier")
    current.draw = earlier.draw = NS(qualification_brackets=(NS(nodes=(NS(node_id="q"),)),))
    for binding in (current.canonical_binding, earlier.canonical_binding):
        binding.saved_revision_id = "rev-1"
        binding.saved_content_hash = "b" * 64
    current.canonical_binding.post_draw_revision_fingerprints = ("a" * 64, "c" * 64)
    earlier.canonical_binding.post_draw_revision_fingerprints = ("a" * 64,)
    assert cross._compatible_slot_authority(earlier, current, {"q"})
    assert not cross._compatible_slot_authority(earlier, current, {"main"})
    earlier.canonical_binding.main_repair = object()
    assert not cross._compatible_slot_authority(earlier, current, {"q"})
    earlier.canonical_binding.main_repair = None
    earlier.canonical_binding.post_draw_revision_fingerprints = ("d" * 64,)
    assert not cross._compatible_slot_authority(earlier, current, {"q"})
