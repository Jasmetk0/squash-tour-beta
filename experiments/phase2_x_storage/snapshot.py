"""Source oracle, exact extraction and laboratory-only full rematerialisation."""
from collections import Counter, defaultdict
from contextlib import closing, contextmanager
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import zlib

from .store import check, encode, file_hash, sha


def pages(path):
    """dbstat in Python where compiled in, else the existing node:sqlite reader."""
    sql = "SELECT name,count(*),sum(pgsize),sum(payload),sum(unused) FROM dbstat GROUP BY name ORDER BY name"
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        data = {"page_size": db.execute("PRAGMA page_size").fetchone()[0],
                "page_count": db.execute("PRAGMA page_count").fetchone()[0],
                "free_pages": db.execute("PRAGMA freelist_count").fetchone()[0]}
        try:
            rows = db.execute(sql).fetchall()
            reader = "python/" + sqlite3.sqlite_version
        except sqlite3.OperationalError as exc:
            if "no such table: dbstat" not in str(exc):
                raise
            if not shutil.which("node"):
                return dict(data, dbstat="unavailable")
            script = """const {DatabaseSync} = require('node:sqlite');
              const db = new DatabaseSync(process.argv[1], {readOnly:true});
              const rows = db.prepare(process.argv[2]).all().map(row=>Object.values(row));
              db.close(); console.log(JSON.stringify(['node/'+process.versions.sqlite,rows]));"""
            reader, rows = json.loads(subprocess.check_output(
                ["node", "--no-warnings", "-e", script, str(path), sql]))
    data.update(reader=reader, dbstat={name: dict(pages=n, bytes=b, payload=p, unused=u)
                                      for name, n, b, p, u in rows})
    return data


@contextmanager
def oracle(corpus):
    from beta_engine.experiment_gen2.l5store import L5Store

    path = corpus.path
    before = file_hash(path)
    st = path.stat()
    for suffix in ("-wal", "-shm", "-journal"):
        check(not Path(str(path) + suffix).exists(), "backup must be closed")
    with closing(L5Store.inspection_reader(str(path), corpus.run, (st.st_dev, st.st_ino),
                                           immutable=True)) as source:
        source.db.execute("PRAGMA query_only=ON")
        source.authenticated_lineage(corpus.run, corpus.branch, expected_head=corpus.head)
        try:
            yield source
        finally:
            source.assert_same_file()
            check(before == file_hash(path), "mutated frozen source")


def _metadata(db):
    # A compact, body-free SQLite image retains opaque revision headers, the
    # index and all other original tables without re-encoding a single header.
    with closing(sqlite3.connect(":memory:")) as dst:
        db.backup(dst)
        dst.execute("DELETE FROM l5_blobs")
        dst.commit()
        dst.execute("VACUUM")
        check(dst.execute("SELECT COUNT(*) FROM l5_blobs").fetchone() == (0,), "body leak")
        return dst.serialize()


def _reach(source, run):
    from beta_engine.experiment_gen2.portable.blobs import BlobReferences

    counts, types, revisions = Counter(), {}, {}
    for rid, root in source.db.execute("SELECT revision_id,root FROM l5_revisions ORDER BY revision_id"):
        header = source.read_header(run, rid, root)
        refs = BlobReferences()
        refs.add_header(header)
        keys, _ = refs.walk(source)
        counts.update(keys)
        revisions[rid] = (root, len(keys))
        for kind, group in (("summary", refs.summaries), ("manifest", refs.manifests),
                            ("step", header.get("steps", []))):
            for key in group:
                types[key] = kind
    return counts, types, revisions


def extract(corpus):
    """Keep the entire small career in memory only for this reference experiment."""
    with oracle(corpus) as source:
        counts, types, revisions = _reach(source, corpus.run)
        meta = _metadata(source.db)
        blobs = {}
        sizes = defaultdict(Counter)
        codecs = Counter()
        for key, packed, magic in source.db.execute(
                "SELECT digest,length(body),substr(body,1,6) FROM l5_blobs ORDER BY digest"):
            raw = source.get_utf8_bytes(key)
            check(sha(raw) == key and key not in blobs, "unauthenticated or repeated source blob")
            blobs[key] = raw
            codecs["xz" if magic == b"\xfd7zXZ\x00" else "zlib"] += 1
            if raw.startswith(b'{"accepted":['):
                kind = "slot"
            else:
                kind = types.get(key, "element_or_other")
                if kind == "element_or_other" and raw.startswith(b"{"):
                    kind = {"g2.l5.segment.v1": "segment", "g2.l5.page.v1": "page"}.get(
                        json.loads(raw).get("kind"), kind)
            sizes[kind].update(count=1, raw=len(raw), packed=packed)
        check(counts.keys() <= blobs.keys(), "missing dependency")
        summary = {
            "blobs": len(blobs), "metadata_bytes": len(meta), "metadata_sha256": sha(meta), "revisions": revisions,
            "source_codecs": dict(codecs), "sizes": dict(sizes),
            "raw_unique": sum(map(len, blobs.values())),
            "reachable_unique": sum(len(blobs[k]) for k in counts),
            "reused_unique": sum(len(blobs[k]) for k, n in counts.items() if n > 1),
            "repeated_references_bytes": sum(len(blobs[k]) * (n - 1) for k, n in counts.items()),
            "extra_preserved": len(blobs.keys() - counts.keys()),
            "frozen_bytes": corpus.path.stat().st_size,
            "frozen_wal": 0, "frozen_shm": 0,
            "pages": pages(corpus.path),
            "corpus_sha256": sha(encode([revisions, sorted(blobs)])),
            "physical_input_sha256": sha(encode(sorted([*blobs, sha(meta)]))),
        }
        check(sha(meta) not in blobs, "metadata collision")
        blobs[sha(meta)] = meta
        return blobs, sha(meta), summary


class _AuditReader:
    def __init__(self, source, shadow):
        self.read_header = source.read_header
        self.get_utf8_bytes = shadow.get

    def get_json(self, key):
        return json.loads(self.get_utf8_bytes(key))

    def iter_utf8_bytes(self, keys):
        for key in keys:
            yield key, self.get_utf8_bytes(key)


def compare(corpus, shadow, metadata):
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint

    with oracle(corpus) as source:
        adapter = _AuditReader(source, shadow)
        keys = {k for (k,) in source.db.execute("SELECT digest FROM l5_blobs")}
        check(keys | {metadata} == set(shadow), "coverage mismatch")
        for key in keys:
            check(source.get_utf8_bytes(key) == shadow.get(key), "source bytes differ")
        rows = list(source.db.execute("SELECT revision_id,root FROM l5_revisions"))
        for rid, root in rows:
            expected = audit_checkpoint(source, corpus.run, rid, root)
            actual = audit_checkpoint(adapter, corpus.run, rid, root)
            check(actual == expected, "mismatched checkpoint")
        return len(rows)


def materialize(shadow, metadata, path):
    """Only trusted, generated laboratory metadata. No external files or SQL."""
    with path.open("xb") as f:
        f.write(shadow.get(metadata))
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        check(db.execute("SELECT count(*) FROM l5_blobs").fetchone() == (0,), "not empty")
        with db:
            db.executemany("INSERT INTO l5_blobs VALUES (?,?)",
                           ((key, zlib.compress(shadow.get(key), 6)) for key in shadow if key != metadata))
        check(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "rematerialisation failed")
