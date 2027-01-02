"""The pages of public scores share the strictly decoded slots of their Edition, and refuse what they refused."""

import os
import subprocess
import sys

import pytest

_CHECK = """
import sys
from contextlib import closing
from pathlib import Path
from beta_engine.experiment_gen2.internal import configure_internal_runtime
configure_internal_runtime()
from beta_engine.api import gen2_managed_viewer_results as viewer
from beta_engine.experiment_gen2 import archive_facts, closed_seasons, history_lookup
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
from tests.experiment_gen2.test_gen2_sport_rng_v3 import _phase
from tests.support.gen2_legacy_rng import CUP

path, mode = Path(sys.argv[1]), sys.argv[2]
run, branch, _ = identity = _phase(path, "create", "source", ("52", "1"))
played = _phase(path, "play", "source", identity)["sport"]["matches"]
expected = {mid: {k: match[k] for k in ("player_a_id", "player_b_id", "winner_player_id")}
            for mid, match in played.items()}
pages = [dict(list(expected.items())[start:start + 1]) for start in range(len(expected))]
decoded, texts = [], []
decode, unpack = history_lookup.decode_event, history_lookup.read_all
strict = closed_seasons._decode_event

def decode_event(text, model):
    decoded.append(text)
    return decode(text, model)

def read_all(sink, digests, **options):
    digests = tuple(digests)
    texts.extend(digests)
    return unpack(sink, digests, **options)

history_lookup.decode_event, history_lookup.read_all = decode_event, read_all

def refused(slots, page, reason):
    try:
        viewer._actual_slots(probe, CUP, page, slots)
    except G2IntegrityError as failure:
        assert reason in str(failure), failure
    else:
        raise AssertionError("shown: " + reason)

with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, branch)) as probe:
    plain = viewer._actual_slots(probe, CUP, expected)
    assert len(plain) == len(expected) > 1, len(plain)
    assert viewer._edition_slots(probe, CUP) is not viewer._edition_slots(probe, CUP)  # no kept reader, nothing to keep
    probe.shown_facts = {}
    slots = viewer._edition_slots(probe, CUP)
    assert slots is viewer._edition_slots(probe, CUP) and slots.covers(expected) and not slots.covers(["other:1"])

    def show():
        decoded.clear(), texts.clear()
        rows = [viewer._actual_slots(probe, CUP, page, slots) for page in pages]
        assert {mid: row for page in rows for mid, row in page.items()} == plain
        assert all(page.keys() == row.keys() for page, row in zip(pages, rows, strict=True))
        return len(decoded), len(texts)

    first, again = show(), show()
    holders = [digest for digest, matches in slots.played.items() if matches]
    assert sum(len(slots.played[digest]) for digest in holders) == len(expected)
    if mode == "1":  # each slot once, then only the proof of its row
        assert first[0] == len(slots.played) and again == (0, 0)
    else:
        assert again == first and first[0] >= len(pages)

    # The evidence of the Edition has decoded the same slots just before.
    learnt = viewer._EditionSlots(CUP)
    digests = [digest for digest in probe._segment_element("cp.events", "match:" + next(iter(expected)))["elements"]]
    with closed_seasons.watched_slots(learnt.learn):
        reader = closed_seasons._Slots(probe, {CUP: ""}, digests)
        for item in reader:
            reader.load(probe, item, None)
    reader.load(probe, next(iter(closed_seasons._Slots(probe, {CUP: ""}, holders[:1]))), None)  # nobody watches
    assert {digest: learnt.played[digest] for digest in holders if digest in digests} == {
        digest: slots.played[digest] for digest in holders if digest in digests}
    slots, kept = learnt, slots
    count, _ = show()
    assert count == (sum(digest not in digests for digest in kept.played) if mode == "1" else first[0])
    slots = kept

    page = pages[0]
    mid, summary = next(iter(page.items()))
    other = next(iter({summary["player_a_id"], summary["player_b_id"]} - {summary["winner_player_id"]}))
    refused(slots, {**page, mid: {**summary, "winner_player_id": other}}, "does not reproduce")
    holder = next(digest for digest in holders if mid in slots.played[digest])
    original = slots.played[holder]
    row = original[mid]
    foreign = viewer._Owner("other", row.owners[1].branch_id)
    if mode == "1":
        for changed, reason in (({"owners": (row.owners[0], foreign)}, "another Run or Branch"),
                                ({"frozen": None}, "does not reproduce"),
                                ({"sets_won": {}}, "two exact public game totals"),
                                ({"match_week": None}, "Conflicting")):
            slots.played[holder] = {**original, mid: row._replace(**changed)}
            refused(slots, page, reason)
        slots.played[holder] = {digest: match for digest, match in original.items() if digest != mid}
        refused(slots, page, "no verified played slot")
        slots.played[holder] = original
        twin = next(digest for digest in digests if digest != holder)
        before = slots.played.get(twin)
        slots.played[twin] = {mid: row}
        refused(slots, page, "Conflicting")
        slots.played.pop(twin) if before is None else slots.played.update({twin: before})
    else:
        slots.played[holder] = {**original, mid: row._replace(number=row.number + 1)}
        refused(slots, page, "other matches than before") if mode == "verify" else None
        slots.played[holder] = original
    show()
    with store.db:  # what is kept never replaces the proof of the stored row
        store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (b"damaged", holder))
    refused(slots, page, "does not inflate")
"""


@pytest.mark.smoke
@pytest.mark.parametrize("facts", ("1", "verify", "0"))
def test_pages_share_the_slots_of_their_edition(tmp_path, facts):
    env = {k: v for k, v in os.environ.items() if not k.startswith("SQUASH_GEN2_")}
    env.update(SQUASH_GEN2_SAVED_READER="1", SQUASH_GEN2_HISTORY_ON_DEMAND="1", SQUASH_GEN2_ARCHIVE_FACTS=facts)
    done = subprocess.run([sys.executable, "-c", _CHECK, str(tmp_path / "career.sqlite"), facts], text=True,
                          env=env, capture_output=True, timeout=180)
    assert done.returncode == 0, done.stderr[-3000:]


@pytest.mark.parametrize("writable", (True, False))
def test_entry_pages_read_only_the_requested_edition_again(monkeypatch, writable):
    from types import SimpleNamespace

    from beta_engine.api import gen2_saved_entries as entries

    reads = []

    def published(probe, edition_id, *, editions):
        reads.append((edition_id, [edition.edition_id for edition in editions]))
        return [{"player_id": "p"}], ({"slot": 1} if edition_id == "cup" else None)

    monkeypatch.setattr(entries, "published_entries", published)
    package = SimpleNamespace(editions=(SimpleNamespace(edition_id="cup"), SimpleNamespace(edition_id="open")))
    probe = SimpleNamespace(store=SimpleNamespace(writable=writable), shown_facts={}, native_qmain=package)
    rows, publication = entries.shown_entries(probe, "cup")
    rows[0]["player_id"], publication["slot"] = "changed by a page", 2
    assert entries.shown_entries(probe, "cup") == ([{"player_id": "p"}], {"slot": 1})
    assert entries.shown_entries(probe, "open") == ([{"player_id": "p"}], None)
    assert reads == [("cup", ["cup"]), ("cup", ["cup"]), ("open", ["open"])]


@pytest.mark.parametrize("writable", (True, False))
def test_viewer_publications_reject_invalid_receipts_on_a_later_page(monkeypatch, writable):
    from types import SimpleNamespace

    from beta_engine.api.gen2_managed_viewer import viewer_publication
    from beta_engine.experiment_gen2.ledger import G2IntegrityError
    from tests.api.test_gen2_saved_entries_lookup_reuse import _public_case

    monkeypatch.setenv("SQUASH_GEN2_SAVED_READER", "1")
    probe, _, latest, stored, calls, _, _, decision, _ = _public_case(monkeypatch)
    probe.store = SimpleNamespace(writable=writable)
    probe.shown_facts = {}
    first = viewer_publication(probe, latest.edition_id)
    assert first[0] == [{"player_id": "latest-published-applicant", "origin": "main", "status": "confirmed"}]
    calls.clear()
    assert viewer_publication(probe, latest.edition_id) == first
    assert calls[decision] == 1

    # A previous successful publication must never hide a now-invalid receipt.
    stored[decision].result["entry"]["stage"] = "draw"
    for _ in range(2):
        with pytest.raises(G2IntegrityError, match="does not match the Saved Edition position"):
            viewer_publication(probe, latest.edition_id)
