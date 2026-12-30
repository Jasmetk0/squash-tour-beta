"""Private Saved accepted-match index, following HISTORY/WINDOW @ 4297c6753.

The trusted inputs are complete native snapshot scans and the caller's exact
Saved selection. A local pin comes from rebuilding against those scans. Never
load a pin from the index. This has no Viewer publication or H2H semantics.
"""

from bisect import bisect_right
from collections import defaultdict
from contextlib import closing
from hashlib import sha256
from itertools import islice
import json
from operator import itemgetter
from pathlib import Path
import sqlite3
from typing import NamedTuple

PAGE = 8  # Small enough to cross several pages in the 40-match career.
FORMAT = "x.saved-accepted.v1"
TREE_FORMAT = "x.saved-accepted.sharded.v1"
SMALL_ROWS = 128
SHARD_BYTES = 16 << 10


class Scope(NamedTuple):
    run: str
    branch: str
    owner: str
    revision: str
    root: str
    season: int
    week: int

    @classmethod
    def from_view(cls, view):
        return cls(view["run"], view["branch"], view["owner"],
                   view["revision"], view["root"], *view["week"])


class Row(NamedTuple):
    season: int
    week: int
    slot: int
    mid: str
    edition: str
    left: str
    right: str
    source: str
    model: str

    @classmethod
    def expected(cls, match):
        return cls(*match["time"], match["slot"], match["mid"], match["edition"],
                   *match["players"], match["digest"], match["detail"])


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _hash(raw):
    return sha256(raw).hexdigest()


def _derive(store, source):
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot

    raw = store.get(source)
    _require(_hash(raw) == source, "wrong slot content")
    event = GlobalSlot.model_validate_json(raw)
    plan = {m.match_id: m.edition_id for m in event.scheduled}
    _require(len(plan) == len(event.scheduled), "duplicate scheduled ID")
    owner = (event.run_id, event.branch_id)
    rows = []
    for m in event.accepted:
        _require((m.run_id, m.branch_id) == owner and m.week == event.week, "wrong match owner/time")
        rows.append(Row(m.week.season_index, m.week.week, event.number, m.match_id, plan[m.match_id],
                        m.result.player_a_id, m.result.player_b_id, source,
                        _hash(m.model_dump_json().encode())))
    return owner, rows


def _checked_rows(view, store, slots):
    scope = Scope.from_view(view)
    expected = sorted(map(Row.expected, view["matches"]))
    _require(len({r.mid for r in expected}) == len(expected), "duplicate ID in Saved view")
    rows = []
    for source in sorted({r.source for r in expected}):
        if source not in slots:
            slots[source] = _derive(store, source)
        owner, accepted = slots[source]
        _require(owner == (scope.run, scope.owner), "wrong sporting owner")
        rows.extend(accepted)
    rows.sort()
    _require(rows == expected, "different coverage or detail from Saved oracle")
    _require(all(r[:2] <= scope[-2:] for r in rows), "future result")
    return scope, rows


def _encode(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode()


def _put(db, value):
    body = _encode(value)
    key = _hash(body)
    db.execute("INSERT OR IGNORE INTO pages VALUES(?, ?)", (key, body))
    return key


def _postings(db, groups):
    # Split long lists as well as many short ones. A single "all" list could
    # itself exceed the SQLite read ceiling as the history grows.
    for key in sorted(groups):
        rows = groups[key]
        for i in range(0, len(rows), PAGE):
            yield [[key, i // PAGE], _put(db, rows[i:i + PAGE])]


def _shards(db, entries):
    """Return each child's inclusive lower bound and digest in key order."""
    parents, block = [], []
    size = 2
    for entry in entries:
        added = len(_encode(entry)) + 1
        # Two entries must always fit together so each upper level shrinks.
        _require(added <= (SHARD_BYTES - 2) // 2, "oversized directory key")
        if size + added > SHARD_BYTES:
            parents.append([block[0][0], _put(db, block)])
            block, size = [], 2
        block.append(entry)
        size += added
    if block:
        parents.append([block[0][0], _put(db, block)])
    return parents


def _publish(db, scope, rows):
    groups = defaultdict(list)
    for row in rows:
        for key in ("all", "player:" + row.left, "player:" + row.right,
                    "edition:" + row.edition, "match:" + row.mid):
            groups[key].append(row)
    # The directory covers even the absence of an entire player or edition.
    # Position and order are committed by the list of page hashes per key.
    if len(rows) > SMALL_ROWS:
        parents = _shards(db, _postings(db, groups))
        depth = 1
        while len(parents) > 1:
            parents = _shards(db, parents)
            depth += 1
        return _put(db, [TREE_FORMAT, scope, [depth, parents[0][1]]])
    directory = {
        key: [_put(db, group[i:i + PAGE]) for i in range(0, len(group), PAGE)]
        for key, group in groups.items()
    }
    return _put(db, [FORMAT, scope, directory])


def build(path: Path, views, store):
    """Build a fresh disposable file. Return pins only after a successful commit."""
    pins, slots = {}, {}
    with path.open("xb"):
        pass
    with closing(sqlite3.connect(path)) as db, db:
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 4 << 20)
        db.execute("CREATE TABLE pages(k TEXT PRIMARY KEY, body BLOB NOT NULL) WITHOUT ROWID")
        for view in views:
            scope, rows = _checked_rows(view, store, slots)
            pin = _publish(db, scope, rows)
            _require(pins.setdefault(scope, pin) == pin, "inconsistent Saved view")
    return pins


def _read(db, key):
    row = db.execute("SELECT body FROM pages WHERE k=?", (key,)).fetchone()
    _require(row and isinstance(row[0], bytes) and _hash(row[0]) == key,
             "missing or corrupt index page")
    return json.loads(row[0])


class _ShardedDirectory:
    """One query's authenticated descent. Cache only nodes visited in this call."""

    def __init__(self, db, depth, root):
        self.db, self.depth, self.root = db, depth, root
        self.nodes = {}

    def lookup(self, key, ordinal):
        target = [key, ordinal]
        digest = self.root
        for _ in range(self.depth):
            if digest not in self.nodes:
                self.nodes[digest] = _read(self.db, digest)
            node = self.nodes[digest]
            i = bisect_right(node, target, key=itemgetter(0)) - 1
            if i < 0:
                return None
            lower, digest = node[i]
        # The authenticated predecessor proves absence. A missing referenced
        # child instead raises in _read and cannot manufacture an empty result.
        return digest if lower == target else None


def _keys(directory, key, start, count):
    if isinstance(directory, dict):
        return directory.get(key, ())[start:start + count]
    result = []
    for ordinal in range(start, start + count):
        digest = directory.lookup(key, ordinal)
        if digest is None:
            break
        result.append(digest)
    return result


class Reader:
    """Open against an external pin. Supply the intended Saved scope on every read."""

    def __init__(self, path: Path, pin: str):
        self.pin = pin
        self.db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
        self.db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 4 << 20)
        self.db.execute("PRAGMA trusted_schema=OFF")
        self.db.execute("PRAGMA query_only=ON")

    def close(self):
        self.db.close()

    def _directory(self, scope, through):
        version, bound, directory = _read(self.db, self.pin)
        _require(version in (FORMAT, TREE_FORMAT) and _encode(bound) == _encode(scope),
                 "detached Saved selection")
        if through is not None:
            _require(len(through) == 3 and all(type(n) is int and n >= 0 for n in through)
                     and tuple(through[:2]) <= scope[-2:], "invalid cut")
        if version == TREE_FORMAT:
            return _ShardedDirectory(self.db, *directory)
        return directory

    def page(self, scope, *, group="all", key=None, through=None, offset=0, limit=PAGE):
        """Ordered by (season, week, slot, match ID). Cut is inclusive within a Saved view."""
        _require(type(offset) is int and offset >= 0 and type(limit) is int and 1 <= limit <= PAGE,
                 "invalid page")
        _require(group == "all" and key is None or
                 group in ("player", "edition", "match") and isinstance(key, str) and key,
                 "invalid filter")
        directory = self._directory(scope, through)
        start, skip = divmod(offset, PAGE)
        keys = _keys(directory, group if key is None else group + ":" + key, start,
                     1 if skip + limit <= PAGE else 2)
        result = []
        # An inclusive time cut always selects a prefix, so offsets stay valid.
        for digest in keys:
            for values in _read(self.db, digest)[skip:]:
                row = Row(*values)
                if through is not None and row[:3] > tuple(through):
                    return result
                result.append(row)
                if len(result) == limit:
                    return result
            skip = 0
        return result

    def details(self, scope, store, ids, *, through=None):
        # Match the native match_batch limits and authenticate the directory once per batch.
        ids = () if isinstance(ids, (str, bytes)) else tuple(islice(ids, 65))
        _require(1 <= len(ids) <= 64 and all(type(mid) is str and mid for mid in ids)
                 and len(set(ids)) == len(ids), "expected 1–64 distinct match IDs")
        directory = self._directory(scope, through)
        selected = []
        for mid in ids:
            keys = _keys(directory, "match:" + mid, 0, 1)
            _require(len(keys) == 1, "unavailable Saved match")
            values, = _read(self.db, keys[0])
            row = Row(*values)
            _require(row.mid == mid and (through is None or row[:3] <= tuple(through)),
                     "unavailable Saved match")
            selected.append(row)

        from beta_engine.domain.players.calendar_continuation_match import CalendarContinuationMatch
        result = []
        for row in selected:
            raw = store.detail(row.source, row.mid)
            match = CalendarContinuationMatch.model_validate_json(raw)
            _require(_hash(match.model_dump_json().encode()) == row.model, "detached match")
            result.append(match)
        return result


def exercise(corpus, store, directory: Path):
    """Check all postings and selected physical details against the captured native oracle."""
    path = directory / "projection.sqlite"
    pins = build(path, corpus.views, store)
    pages = details = empty = 0
    for view in corpus.views:
        scope = Scope.from_view(view)
        expected = sorted(map(Row.expected, view["matches"]))
        with closing(Reader(path, pins[scope])) as reader:
            for offset in range(0, len(expected) + PAGE, PAGE):
                actual = reader.page(scope, offset=offset)
                _require(actual == expected[offset:offset + PAGE], "incorrect history page")
                pages += 1
                empty += int(not actual)
            for player in sorted({p for r in expected for p in (r.left, r.right)} | {"absent-player"}):
                selected = [r for r in expected if player in (r.left, r.right)]
                for offset in range(0, max(1, len(selected)), PAGE):
                    actual = reader.page(scope, group="player", key=player, offset=offset)
                    _require(actual == selected[offset:offset + PAGE], "incorrect player history")
                    pages += 1
                    empty += int(not actual)
            for edition in sorted({r.edition for r in expected}):
                selected = [r for r in expected if r.edition == edition]
                for offset in range(0, len(selected), PAGE):
                    actual = reader.page(scope, group="edition", key=edition, offset=offset)
                    _require(actual == selected[offset:offset + PAGE], "incorrect edition")
                    pages += 1
            if expected:
                cut = expected[len(expected) // 2][:3]
                selected = [r for r in expected if r[:3] <= cut]
                offset = max(0, len(selected) - 3)
                _require(reader.page(scope, through=cut, offset=offset) == selected[offset:], "wrong cut")
                pages += 1
                ids = [r.mid for r in reversed(expected)]
                repeat = ids[int(_hash(_encode(scope)), 16) % len(ids)]
                batches = [ids[i:i + 64] for i in range(0, len(ids), 64)]
                for batch in (*batches, [repeat], [repeat]):
                    matches = reader.details(scope, store, batch)
                    _require([m.match_id for m in matches] == batch, "incorrect detail order")
                    details += len(batch)
    return {"scopes": len(pins), "index_bytes": path.stat().st_size,
            "pages_checked": pages, "empty_checked": empty, "details_checked": details}
