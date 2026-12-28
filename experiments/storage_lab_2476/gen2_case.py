"""Generate and inspect a disposable 40-match career. No external input paths.

Run from repository root with PYTHONPATH=src using python -m
experiments.storage_lab_2476.gen2_case. No pytest discovery or CI configuration.
"""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import zlib

from .probe import PREFIX, digest, require, split, unpack


def create_fixture(directory, *, capture=None):
    from tests.api.test_gen2_native_qmain_season_campaign import _advance_to
    from tests.support.gen2_native_qmain import PaddedPairCase

    case = PaddedPairCase("synthetic-batch-history", population=128, play_week=4)
    career = case.create(directory)
    with career.serve() as tour:
        _advance_to(tour, 0, 2)
        case.approve(tour)
        _advance_to(tour, 0, case.play_week)
        slots = case.play(tour, last_slot=2)
        first = tour.save()
    if capture is not None:
        capture(career, first, slots)
    with career.serve() as tour:
        slots.update(case.play(tour, first_slot=3))
        second = tour.save()
        if capture is not None:
            capture(career, second, slots)
        for edition in case.edition_ids:
            tour.step("confirm-result", f"confirm-{edition}", edition_id=edition)
            confirmed = tour.save()
            if capture is not None:
                capture(career, confirmed, slots)
        final = _advance_to(tour, 0, 5)
    if capture is not None:
        capture(career, final, slots)
    saved = final["saved_head_revision_id"]
    ids = [row["match_id"] for group in slots.values() for row in group]
    require(len(ids) == len(set(ids)) == 40, "expected 40 matches")
    require(career.audit()["head"] == saved, "fixture replay")
    return career, saved, ids


def freeze(career, saved, path):
    with closing(career.sqlite()) as src, closing(sqlite3.connect(path)) as dst:
        src.execute("BEGIN")
        head = src.execute(
            "SELECT head_revision_id, head_root FROM l5_branches WHERE branch_id=?",
            (career.source,),
        ).fetchone()
        require(head and head[0] == saved, "fixture head changed")
        src.backup(dst)
        dst.execute("PRAGMA journal_mode=DELETE")
    for suffix in ("-wal", "-shm", "-journal"):
        require(not Path(str(path) + suffix).exists(), "unexpected sidecar")
    return head


def collect(rt, ids):
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
    from beta_engine.experiment_gen2 import history_lookup as h, runtime_l5 as l5

    @l5._sport_scope
    def read(runtime):
        segments = {}
        for mid in ids:
            segment = h.locate(runtime, "cp.events", "match:" + mid)
            require(segment is not None, "expected closed history")
            segments.setdefault(tuple(segment["elements"]), set()).add(mid)
        found, slots = {}, {}
        for elements, wanted in segments.items():
            local = set()
            for key in elements:
                raw = runtime.store.get_utf8_bytes(key)
                with h._own_memos():
                    event = h.decode_checkpoint_event(raw, l5._event_model)
                h.owned(runtime, getattr(event, "advance", event))
                if not isinstance(event, GlobalSlot) or not event.accepted:
                    continue
                names = []
                for item in event.accepted:
                    h.owned(runtime, item)
                    mid = item.match_id
                    require(mid in wanted and mid not in found, "foreign or duplicate match")
                    require(item.result.rally_log.events and item.result.timeline_log
                            and item.result.stamina_log, "missing detail")
                    names.append(mid)
                    local.add(mid)
                    found[mid] = digest(item.model_dump_json().encode())
                require(key not in slots, "repeated event")
                slots[key] = names
            require(local == wanted, "segment membership mismatch")
        h.check_history_head(runtime)
        require(set(ids) == found.keys(), "incomplete match set")
        position = (runtime.head_id, runtime.head_root)
        batch = runtime.match_details(ids, saved_revision=position)
        for mid, item in zip(ids, batch, strict=True):
            require(mid == item.match_id and digest(item.model_dump_json().encode()) == found[mid],
                    "batch differs from full decode")
        return slots

    return read(rt)


class Overlay:
    """Replace only the selected event byte source for l5audit.audit_checkpoint."""

    def __init__(self, base, db, width):
        self.base, self.db, self.width = base, db, width
        self.roots = {}
        self.used = set()
        db.executescript("""
            CREATE TABLE blocks(k TEXT PRIMARY KEY, body BLOB NOT NULL);
            CREATE TABLE layouts(event TEXT PRIMARY KEY, manifest BLOB NOT NULL);
        """)

    def put(self, raw):
        key = digest(raw)
        body = zlib.compress(raw, 6)
        self.db.execute("INSERT OR IGNORE INTO blocks VALUES (?,?)", (key, body))
        ref = (key, len(raw), digest(body))
        require(self.read(ref) == raw, "content address conflict")
        return ref

    def read(self, ref):
        key, size, packed_id = ref
        row = self.db.execute("SELECT body FROM blocks WHERE k=?", (key,)).fetchone()
        require(row and digest(row[0]) == packed_id, "missing or altered block")
        return unpack(row[0], key, size)

    def add(self, event, names):
        raw = self.base.get_utf8_bytes(event)
        records, tail = split(raw)
        require([json.loads(r)["match_id"] for r in records] == names, "slot order")
        groups, index = [], {}
        for start in range(0, len(records), self.width):
            part = records[start:start + self.width]
            data = b",".join(part)
            offset = 0
            for i, record in enumerate(part, start):
                index[names[i]] = (len(groups), offset, len(record), digest(record))
                offset += len(record) + 1
            groups.append(self.put(data))
        manifest = json.dumps([event, groups, self.put(tail), index],
                              sort_keys=True, separators=(",", ":")).encode()
        self.db.execute("INSERT INTO layouts VALUES (?,?)", (event, manifest))
        self.roots[event] = digest(manifest)
        require(self.rebuild(event) == raw, "slot bytes")

    def layout(self, event):
        row = self.db.execute("SELECT manifest FROM layouts WHERE event=?", (event,)).fetchone()
        require(row and digest(row[0]) == self.roots[event], "layout mismatch")
        source, groups, tail, index = json.loads(row[0])
        require(source == event, "detached event")
        return groups, tail, index

    def detail(self, event, mid):
        groups, _, index = self.layout(event)
        block, offset, length, identity = index[mid]
        raw = self.read(groups[block])
        data = raw[offset:offset + length]
        require(len(data) == length and digest(data) == identity
                and json.loads(data)["match_id"] == mid, "detached detail")
        return len(raw)

    def rebuild(self, event):
        groups, tail, _ = self.layout(event)
        raw = PREFIX.encode() + b",".join(map(self.read, groups)) + self.read(tail)
        require(digest(raw) == event, "slot hash")
        return raw

    def get_json(self, key):
        return self.base.get_json(key)

    def get_utf8_bytes(self, key):
        if key in self.roots:
            self.used.add(key)
            return self.rebuild(key)
        return self.base.get_utf8_bytes(key)

    def iter_utf8_bytes(self, digests):
        for key in digests:
            yield key, self.get_utf8_bytes(key)

    def read_header(self, run, revision, root):
        return self.base.read_header(run, revision, root)


def variant(path, store, run, head, slots, baseline, width):
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint

    with closing(sqlite3.connect(path)) as db:
        overlay = Overlay(store, db, width)
        with db:
            for event, names in slots.items():
                overlay.add(event, names)
        details = [overlay.detail(event, mid)
                   for event, names in slots.items() for mid in names]
        require(audit_checkpoint(overlay, run, *head) == baseline, "checkpoint changed")
        require(overlay.used == slots.keys(), "not every slot reached the audit")
        size = db.execute("SELECT SUM(length(body)) FROM blocks").fetchone()[0]
        manifests = db.execute("SELECT SUM(length(manifest)) FROM layouts").fetchone()[0]
        # Corrupt only the scratch overlay. The audit must not fall back to v1.
        key = db.execute("SELECT k FROM blocks ORDER BY k LIMIT 1").fetchone()[0]
        db.execute("UPDATE blocks SET body=? WHERE k=?", (b"damaged", key))
        try:
            audit_checkpoint(overlay, run, *head)
        except ValueError as exc:
            require(str(exc) == "missing or altered block", "unexpected rejection")
        else:
            raise AssertionError("corruption accepted")
        db.rollback()
        require(audit_checkpoint(overlay, run, *head) == baseline, "rollback differs")
        return {"width": width, "blocks_packed": size, "layout_bytes": manifests,
                "scratch_db_bytes": path.stat().st_size,
                "detail_block_mean": sum(details) / len(details), "detail_block_max": max(details)}


def file_digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def run(directory):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    career, saved, ids = create_fixture(directory)
    path = directory / "frozen.sqlite"
    head = freeze(career, saved, path)
    st = path.stat()
    identity = (st.st_dev, st.st_ino)
    before = file_digest(path)
    with closing(L5Store.inspection_reader(str(path), career.run, identity, immutable=True)) as store:
        store.db.execute("PRAGMA query_only=ON")
        require(not store.db.execute("SELECT 1 FROM l5_drafts LIMIT 1").fetchone(), "unexpected draft")
        header = store.authenticated_lineage(career.run, career.source, expected_head=head)[0][2]
        owner = header.get("sporting_branch_id", career.source)
        with closing(L5Runtime.open(store, career.run, owner, pointer=career.source, recover=False)) as rt:
            require((rt.head_id, rt.head_root) == head, "read wrong revision")
            slots = collect(rt, ids)
            reference = audit_checkpoint(store, career.run, *head)
            packed = sum(store.db.execute(
                "SELECT length(body) FROM l5_blobs WHERE digest=?", (event,)
            ).fetchone()[0] for event in slots)
            widths = sorted({1, 2, 4, max(map(len, slots.values()))})
            report = [variant(directory / f"overlay-{n}.sqlite", store, career.run,
                              head, slots, reference, n) for n in widths]
            store.assert_same_file()
    require(file_digest(path) == before, "source copy changed")
    return {"matches": len(ids), "slots": len(slots), "v1_packed": packed,
            "reference_checkpoint": reference, "variants": report}


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("The engine fixture requires assertions")
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps(run(Path(work).resolve()), indent=2))
