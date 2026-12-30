"""Private index component tests. Real Gen II checks are in projection.exercise."""
from contextlib import closing
import json
import sqlite3

import pytest

from experiments.phase2_x_storage.projection import (
    FORMAT, PAGE, SHARD_BYTES, TREE_FORMAT, Reader, Row, Scope, _checked_rows,
    _encode, _publish, _read, build,
)


BASE = Scope("run", "branch", "owner", "save1", "root1", 0, 4)
ROWS = [
    Row(0, 4, i // 4 + 1, f"mid-{i:02}", f"edition-{i % 2}",
        "shared", f"other-{i}", f"event-{i // 4}", f"detail-{i}")
    for i in range(3 * PAGE + 3)
]


def _index(path, views):
    with closing(sqlite3.connect(path)) as db, db:
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 4 << 20)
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


def _wide(n):
    return [ROWS[0]._replace(mid=f"{i:064d}", slot=1 + i // 4) for i in range(n)]


def test_small_directory_keeps_single_lookup_and_format(tmp_path):
    path = tmp_path / "small"
    rows = _wide(40)
    pin, = _index(path, [(BASE, rows)])
    with closing(Reader(path, pin)) as reader:
        version, _, directory = _read(reader.db, pin)
        assert version == FORMAT and isinstance(directory, dict)
        queries = []
        reader.db.set_trace_callback(queries.append)
        assert reader.page(BASE, group="match", key=rows[-1].mid) == rows[-1:]
        assert len(queries) == 2  # unsharded directory and one row page


def test_25k_distinct_ids_exceed_old_limit_and_query_only_selected_paths(tmp_path):
    # 25k synthetic rows, two constant players, one edition. A lower bound on
    # the old directory needs no allocation of that entire JSON object.
    path = tmp_path / "large"
    rows = _wide(25_000)
    match_entry = len(_encode({"match:" + rows[0].mid: ["a" * 64]})) - 2
    # Four posting lists (all, two players and one edition), omit separators.
    assert len(rows) * match_entry + 4 * (len(rows) // PAGE) * 64 > 4 << 20
    pin, = _index(path, [(BASE, rows)])
    with closing(Reader(path, pin)) as reader:
        version, _, (depth, _) = _read(reader.db, pin)
        assert version == TREE_FORMAT and depth >= 3
        assert reader.db.execute("SELECT max(length(body)) FROM pages").fetchone()[0] <= SHARD_BYTES
        queries = []
        reader.db.set_trace_callback(queries.append)
        offset = len(rows) // 2 + 1
        assert reader.page(BASE, offset=offset) == rows[offset:offset + PAGE]
        assert len(queries) <= 1 + 2 * depth + 2  # root, two descents and two row pages
        for i in (0, 100, offset, len(rows) - 1):
            assert reader.page(BASE, group="match", key=rows[i].mid) == [rows[i]]
        assert reader.page(BASE, group="match", key=rows[0].mid + "x") == []
        assert reader.page(BASE, group="player", key="unknown") == []
        assert reader.page(BASE, group="edition", key=rows[0].edition, offset=len(rows)) == []
        assert reader.page(BASE, through=(0, 4, 1)) == rows[:4]
        with pytest.raises(ValueError, match="unavailable"):
            reader.details(BASE, None, [rows[0].mid, "missing"])
        with pytest.raises(ValueError, match="detached"):
            reader.page(BASE._replace(root="stale"), group="player", key="absent")


@pytest.mark.parametrize("damage", ["delete", "truncate", "substitute"])
def test_missing_or_changed_shard_never_proves_absence(tmp_path, damage):
    path = tmp_path / "shard"
    rows = _wide(400)
    pin, = _index(path, [(BASE, rows)])
    with closing(sqlite3.connect(path)) as db, db:
        _, _, (depth, root) = _read(db, pin)
        assert depth == 2
        children = _read(db, root)
        # The last leaf contains the player postings and the predecessor
        # for a missing key above them.
        key = children[-1][1]
        if damage == "delete":
            db.execute("DELETE FROM pages WHERE k=?", (key,))
        else:
            data = b"[]" if damage == "truncate" else _encode(_read(db, children[0][1]))
            db.execute("UPDATE pages SET body=? WHERE k=?", (data, key))
    with closing(Reader(path, pin)) as reader:
        assert reader.page(BASE) == rows[:PAGE]
        for name in (rows[0].left, "zz-unknown"):
            with pytest.raises(ValueError, match="corrupt"):
                reader.page(BASE, group="player", key=name, offset=len(rows) - PAGE)
