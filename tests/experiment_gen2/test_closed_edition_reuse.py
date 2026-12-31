"""Opening a closed Edition only proves the rows whose content the open career already knows."""

import json

import pytest

from beta_engine.experiment_gen2 import archive_facts, archive_workers, closed_seasons, history_lookup, match_rng
from beta_engine.experiment_gen2.edition_inspection import _directory
from tests.experiment_gen2.test_reader_children import career, path  # noqa: F401


@pytest.fixture
def opened(career, monkeypatch):  # noqa: F811
    """``opened(edition)`` reads it as a click does. ``unpacked`` then holds the texts that were unpacked."""
    monkeypatch.setenv(archive_facts.FLAG, "1")
    monkeypatch.delenv("SQUASH_GEN2_SEALED_MATCHES", raising=False)
    # Its segments are read by this process, event by event, as those of a full calendar are.
    monkeypatch.setattr(closed_seasons.workers, "segment_rows", lambda *_: None)
    monkeypatch.setattr(closed_seasons, "_editions", lambda keys: ())
    store = career.store
    store.archive_facts = None
    authorities = {json.loads(store.get_blob(digest))["edition"]["edition_id"]: digest
                   for digest in _directory(career, "tour.editions")}
    events = _directory(career, "cp.events")
    unpacked, original = [], history_lookup.read_all

    def read_all(sink, digests, **form):
        digests = tuple(digests)
        unpacked.extend(digests)
        return original(sink, digests, **form)

    monkeypatch.setattr(history_lookup, "read_all", read_all)
    monkeypatch.setattr(closed_seasons, "read_all", read_all)

    def read(edition):
        unpacked.clear()
        return closed_seasons._project(career, {edition: authorities[edition]}, events)[edition]

    read.career, read.unpacked, read.editions, read.events = career, unpacked, tuple(authorities), events
    return read


def about(opened):
    """What each closed event is about, from its text."""
    return {digest: history_lookup.named_editions(opened.career.store.get_blob(digest)) for digest in opened.events}


def test_the_second_opening_unpacks_only_the_slots_of_the_edition(opened, monkeypatch):
    with monkeypatch.context() as patch:
        patch.delenv(archive_facts.FLAG)
        expected = {edition: opened(edition) for edition in opened.editions}
    assert len(expected) > 1
    texts = about(opened)
    assert frozenset() in texts.values()
    for edition in opened.editions:
        assert opened(edition) == expected[edition]
        assert opened(edition) == expected[edition]
        assert {texts[digest] for digest in opened.unpacked} and all(
            edition in texts[digest] for digest in opened.unpacked)


def test_validated_events_of_past_finals_need_no_unpacking_at_all(opened):
    career, facts = opened.career, archive_facts.archive_facts(opened.career)
    expected = {edition: opened(edition) for edition in opened.editions}
    facts._editions.clear()
    source = archive_workers.archive_of(career)
    with match_rng.active_match_rng(stream=source.stream):
        for digest in opened.events:  # as a child does
            facts.learn_editions(digest, archive_workers.validated_event(source, career.store, digest)[1])
    assert facts._editions == about(opened)
    for edition in opened.editions:
        assert opened(edition) == expected[edition]
        assert all(edition in facts._editions[digest] for digest in opened.unpacked)


@pytest.mark.parametrize("damage", ["changed", "foreign", "missing"])
@pytest.mark.parametrize("kind", ["boundary", "other", "own"])
def test_damage_in_a_known_row_is_reported_as_before(opened, damage, kind):
    db, texts = opened.career.store.db, about(opened)

    def chosen(edition, names):
        return {"boundary": not names, "own": edition in names, "other": bool(names) and edition not in names}[kind]

    edition, digest = next((edition, digest) for edition in opened.editions
                           for digest in sorted(_read_for(opened, edition)) if chosen(edition, texts[digest]))
    body = db.execute("SELECT body FROM l5_blobs WHERE digest=?", (digest,)).fetchone()[0]
    other = db.execute("SELECT body FROM l5_blobs WHERE digest<>? LIMIT 1", (digest,)).fetchone()[0]
    changed = {"changed": body[:-9] + bytes([body[-9] ^ 1]) + body[-8:], "foreign": other, "missing": b""}[damage]
    with db:
        db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (changed, digest))
    try:
        with pytest.raises(Exception) as known:
            opened(edition)
        opened.career.store.archive_facts = None
        with pytest.raises(Exception) as cold:
            opened(edition)
        assert (type(known.value), str(known.value)) == (type(cold.value), str(cold.value))
    finally:
        with db:
            db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (body, digest))


def _read_for(opened, edition):
    opened.career.store.archive_facts = None
    opened(edition)
    read = set(opened.unpacked)
    opened(edition)
    return read


def test_verify_unpacks_everything(opened, monkeypatch):
    edition = opened.editions[0]
    everything = _read_for(opened, edition)
    monkeypatch.setenv(archive_facts.FLAG, "verify")
    for _ in range(2):
        opened(edition)
        assert set(opened.unpacked) == everything


def test_another_answer_about_the_same_text_is_refused(opened):
    facts = archive_facts.archive_facts(opened.career)
    facts.learn_editions("digest", None)
    assert facts.editions("digest") is None
    facts.learn_editions("digest", frozenset({"a"}))
    with pytest.raises(ValueError, match="another answer"):
        facts.learn_editions("digest", frozenset())
