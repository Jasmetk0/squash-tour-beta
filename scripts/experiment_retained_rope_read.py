"""DO NOT MERGE: real retained SQLite, isolated Saved v2 storage measurement.

Not a native Tour HTTP benchmark. Does not grant sporting or row-content proofs.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import sqlite3
import time


def file_sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def load_store(path):
    spec = importlib.util.spec_from_file_location('experiment_store', path)
    store = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(store)
    return store


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('fixture', type=Path)
    p.add_argument('manifest', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--store', type=Path, default=Path(__file__).resolve().parents[1] / 'src/beta_engine/infrastructure/db/saved_v2_store.py')
    a = p.parse_args()
    path = a.fixture.resolve(strict=True)
    metadata = next(json.loads(line) for line in a.manifest.read_text().splitlines() if json.loads(line)['database'] == path.name)
    if metadata['sha256'] != file_sha(path) or metadata['size_bytes'] != path.stat().st_size:
        raise ValueError('fixture manifest mismatch')
    if any(Path(str(path)+suffix).exists() for suffix in ('-wal','-shm','-journal')):
        raise ValueError('fixture is not a standalone backup')
    st = load_store(a.store)
    with sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1', uri=True) as db:
        db.execute('BEGIN')
        run, branch, head = db.execute('SELECT run_id,branch_id,saved_head_revision_id FROM run_branches').fetchone()
        assert head == metadata['saved_head_revision_id']
        assert db.execute('SELECT storage_format FROM run_saved_storage_formats WHERE run_id=?',(run,)).fetchone() == (st.FORMAT,)
        rows = {r[0]:r[1:] for r in db.execute('SELECT revision_id,parent_revision_id,sequence,branch_id,payload_json FROM branch_saved_revisions WHERE run_id=?',(run,))}
        lineage, seen = [], set()
        while head is not None:
            if head in seen:
                raise ValueError('cycle')
            seen.add(head)
            parent, sequence, owner, envelope = rows[head]
            if owner != branch:
                raise ValueError('not the supported single-branch fixture')
            root, chars = st.parse_envelope(envelope, run_id=run)
            lineage.append((head, sequence, root, chars))
            head = parent
        lineage.reverse()
        assert [x[1] for x in lineage] == list(range(1, len(lineage)+1))
        assert len(lineage) == len(rows) == metadata['saved_revision_count']
        cache = st.SnapshotCache(0)
        verified = st._RunView(cache, run)
        source = st.connection_fetch(db)
        passes = []
        for phase in ('first','same_snapshot_repeat'):
            counts = dict(calls=0,nodes=0,chars=0)
            def fetch(run_id, digests):
                found = source(run_id,digests)
                counts['calls'] += 1
                counts['nodes'] += len(found)
                counts['chars'] += sum(map(len,found.values()))
                return found
            start, cpu = time.perf_counter(), time.process_time()
            materialize_s = hash_s = 0.0
            digests = []
            for revision, _, root, chars in lineage:
                t = time.perf_counter()
                text = st.materialize(fetch,run_id=run,root=root,expected_chars=chars,verified=verified)
                materialize_s += time.perf_counter()-t
                t = time.perf_counter()
                digests.append([revision,st.sha256_hex(text)])
                hash_s += time.perf_counter()-t
                del text
            row = dict(phase=phase,wall_s=time.perf_counter()-start,cpu_s=time.process_time()-cpu,
                       materialize_s=materialize_s,logical_hash_s=hash_s,fetch=counts,
                       charged_cache=cache.node_chars,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                       digest_list_sha256=hashlib.sha256(json.dumps(digests,separators=(',',':')).encode()).hexdigest())
            passes.append(row)
            print(json.dumps(row),flush=True)
        assert passes[0]['digest_list_sha256']==passes[1]['digest_list_sha256']
        assert cache.node_chars <= st.SNAPSHOT_NODE_CHARS
    assert file_sha(path)==metadata['sha256']
    result = dict(fixture=metadata,store_sha256=file_sha(a.store),logical_chars=sum(x[3] for x in lineage),
                  passes=passes,source_unchanged=True)
    a.output.write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    main()
