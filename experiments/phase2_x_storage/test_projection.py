"""Private index component tests. Real Gen II checks are in projection.exercise."""
from contextlib import closing
import json
import sqlite3

import pytest

from experiments.phase2_x_storage.projection import (
    PAGE, Reader, Row, Scope, _checked_rows, _publish, build,
)


BASE = Scope("run", "branch", "owner", "save1", "root1", 0, 4)
ROWS = [
    Row(0, 4, i // 4 + 1, f"mid-{i:02}", f"edition-{i % 2}",
        "shared", f"other-{i}", f"event-{i // 4}", f"detail-{i}")
    for i in range(3 * PAGE + 3)
]


def _index(path, views):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE pages(k TEXT PRIMARY KEY, body BLOB NOT NULL) WITHOUT ROWID")
        return [_publish(db, scope, rows) for scope, rows in views]


def test_pages_cross_boundaries_with_inclusive_cut_and_authenticated_absence(tmp_path):
    path = tmp_path / "index"
    pin, = _index(path, [(BASE, ROWS)])
    with closing(Reader(path, pin)) as reader:
        assert reader.page(BASE, group="player", key="unknown") == []
        assert reader.page(BASE, through=(0, 3, 5)) == []
        assert reader.page(BASE, group="player", key="other-2") == [ROWS[2]]
        assert reader.page(BASE, group="edition", key="edition-1", offset=4) == ROWS[1::2][4:4 + PAGE]
        for offset in range(len(ROWS) + 2):
            assert reader.page(BASE, offset=offset) == ROWS[offset:offset + PAGE]
            assert reader.page(BASE, offset=offset, through=(0, 4, 3)) == ROWS[:12][offset:offset + PAGE]
        for invalid in (dict(offset=-1), dict(limit=0), dict(limit=PAGE + 1),
                        dict(through=(0, 5, 1)), dict(group="bogus", key="id")):
            with pytest.raises(ValueError):
                reader.page(BASE, **invalid)


def test_same_week_head_fork_nested_fork_and_restored_saved_rows(tmp_path):
    # Synthetic branch model. A repeated ID may have different bytes in an independent scope.
    path = tmp_path / "index"
    saved = BASE._replace(revision="save2", root="root2")
    fork = saved._replace(branch="child")
    nested = fork._replace(branch="grandchild")
    restored = BASE._replace(revision="restore", root="root3")
    variant = ROWS[-1]._replace(source="different-event", model="different-detail")
    scopes = [(BASE, ROWS[:4]), (saved, ROWS), (fork, ROWS[:-1] + [variant]),
              (nested, ROWS[:-1] + [variant]), (restored, ROWS[:4])]
    pins = _index(path, scopes)
    assert len(set(pins)) == len(scopes)
    for (selected, rows), pin in zip(scopes, pins, strict=True):
        with closing(Reader(path, pin)) as reader:
            expected = [r for r in rows if r.mid == ROWS[-1].mid]
            assert reader.page(selected, group="match", key=ROWS[-1].mid) == expected
            for other, _ in scopes:
                if selected != other:
                    with pytest.raises(ValueError, match="detached"):
                        reader.page(other, group="player", key="absent")


def test_batch_validates_every_id_and_cut_before_reading_any_detail(tmp_path):
    path = tmp_path / "index"
    pin, = _index(path, [(BASE, ROWS)])
    with closing(Reader(path, pin)) as reader:
        for bad in ([], "string", ["id", "id"], [str(n) for n in range(65)], [None]):
            with pytest.raises(ValueError, match="distinct"):
                reader.details(BASE, None, bad)
        for last in ("missing", ROWS[-1].mid):
            with pytest.raises(ValueError, match="unavailable"):
                reader.details(BASE, None, [ROWS[0].mid, last], through=(0, 4, 1))
        with pytest.raises(ValueError, match="detached"):
            reader.page(BASE._replace(season=False))


@pytest.mark.parametrize("field", Scope._fields)
def test_all_context_fields_participate_even_when_no_matches(tmp_path, field):
    path = tmp_path / "index"
    pin, = _index(path, [(BASE, [])])
    changed = BASE._replace(**{field: 2 if field in ("season", "week") else "foreign"})
    with closing(Reader(path, pin)) as reader:
        assert reader.page(BASE) == []
        with pytest.raises(ValueError, match="detached"):
            reader.page(changed)


@pytest.mark.parametrize("damage", ["drop-directory", "delete-page", "swap-page", "empty",
                                    "remove-posting", "reorder", "duplicate", "change-source"])
def test_damage_does_not_turn_partial_results_into_complete_ones(tmp_path, damage):
    path = tmp_path / "index"
    pin, = _index(path, [(BASE, ROWS)])
    with closing(sqlite3.connect(path)) as db, db:
        def body(key):
            return json.loads(db.execute("SELECT body FROM pages WHERE k=?", (key,)).fetchone()[0])

        directory = body(pin)
        pages = directory[2]["player:shared"]
        key = pages[1]
        data = body(key)
        if damage in ("drop-directory", "delete-page"):
            db.execute("DELETE FROM pages WHERE k=?", (pin if damage == "drop-directory" else key,))
        else:
            if damage == "swap-page":
                data = body(pages[0])
            elif damage == "empty":
                data = []
            elif damage == "remove-posting":
                del directory[2]["player:shared"]
                key, data = pin, directory
            elif damage == "reorder":
                data.reverse()
            elif damage == "duplicate":
                data[-1] = data[0]
            else:
                data[0][-2] = "foreign-event"
            db.execute("UPDATE pages SET body=? WHERE k=?", (json.dumps(data).encode(), key))
    with closing(Reader(path, pin)) as reader:
        with pytest.raises(ValueError, match="corrupt"):
            reader.page(BASE, group="player", key="shared", offset=PAGE - 1)
    rebuilt = tmp_path / "rebuilt"
    assert _index(rebuilt, [(BASE, ROWS)]) == [pin]
    with closing(Reader(rebuilt, pin)) as reader:
        assert reader.page(BASE, group="player", key="shared", offset=PAGE) == ROWS[PAGE:PAGE * 2]


def _view(rows):
    matches = [
        dict(time=r[:2], slot=r.slot, mid=r.mid, edition=r.edition, players=(r.left, r.right),
             digest=r.source, detail=r.model)
        for r in rows
    ]
    return dict(BASE._asdict(), matches=matches) | {"week": [0, 4]}


def test_previously_derived_slot_must_still_match_each_scope_and_full_scan():
    rows = ROWS[:4]
    slots = {rows[0].source: ((BASE.run, BASE.owner), rows)}
    assert _checked_rows(_view(rows[::-1]), None, slots) == (BASE, rows)
    for bad in (rows[:3], rows + rows[:1], rows[:3] + [rows[-1]._replace(model="wrong")]):
        with pytest.raises(ValueError):
            _checked_rows(_view(bad), None, slots)
    with pytest.raises(ValueError, match="wrong sporting owner"):
        _checked_rows(_view(rows) | {"owner": "wrong"}, None, slots)
    with pytest.raises(ValueError, match="future result"):
        _checked_rows(_view(rows) | {"week": [0, 3]}, None, slots)


def test_fresh_build_preserves_existing_file_and_reads_real_empty_index(tmp_path):
    path = tmp_path / "index"
    pins = build(path, [_view([])], None)
    with pytest.raises(FileExistsError):
        build(path, [_view([])], None)
    with closing(Reader(path, pins[BASE])) as reader:
        assert reader.page(BASE) == []
