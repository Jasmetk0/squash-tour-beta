"""Experimental, read-only paired L5 cold-open discriminator (generated SQLite only)."""

import argparse
import json
import resource
import sqlite3
import time
from contextlib import closing
from hashlib import file_digest
from pathlib import Path

from beta_engine.experiment_gen2.internal import configure_internal_runtime


def run(path, hint):
    configure_internal_runtime()
    from beta_engine.domain.tournaments.calendar_global_slots import (
        GlobalCompetitionCheckpoint,
    )
    from beta_engine.experiment_gen2.history_lookup import decode_checkpoint_event
    from beta_engine.experiment_gen2.runtime_l5 import (
        L5Runtime,
        L5Store,
        Window,
        _event_model,
    )

    if path.is_symlink() or not path.is_file() or path.with_name(path.name + "-wal").exists():
        raise ValueError("Require one closed, generated SQLite path with no WAL")
    src = path.resolve(strict=True)
    identity = src.stat()
    store = object.__new__(L5Store)
    store.path = str(src)
    store.file_identity = (identity.st_dev, identity.st_ino)
    store.db = sqlite3.connect(src.as_uri() + "?mode=ro&immutable=1", uri=True, isolation_level=None)
    from beta_engine.experiment_gen2.l5store import Counters

    store.counters, store.serial_encoding_stats = Counters(), {}
    seen = 0

    class Probe(L5Runtime):
        def _decode_cp(self, manifest, part, blobs):
            nonlocal seen
            cls = GlobalCompetitionCheckpoint
            root = self._strict(blobs[manifest["root_cp"]], cls.model_fields["competition_root"].annotation)
            events = []
            for digest in part["window"]:
                text = blobs[digest]
                obj = (decode_checkpoint_event(text, _event_model) if hint
                       else _event_model(json.loads(text)).model_validate_json(text))
                seen += 1
                self._remember(obj, digest)
                events.append(obj)
            frame = manifest["frame"]
            cp = cls.model_construct(**{k: frame[k] for k in ("schema_version", "run_id", "branch_id")},
                                     competition_root=root, events=tuple(events))
            for validator in cls.__pydantic_decorators__.model_validators.values():
                validator.func(cp)
            self._remember(root, manifest["root_cp"])
            self.windows["cp.events"] = Window(part["base"], part["closed_acc"], events, part["window"])
            return cp

    def digest():
        with src.open("rb") as stream:
            return file_digest(stream, "sha256").hexdigest()

    with closing(store):
        store.run_id, = store.db.execute("SELECT value FROM l5_meta WHERE key='run_id'").fetchone()
        store._require_format()
        [(pointer,)] = store.db.execute("SELECT branch_id FROM l5_branches").fetchall()
        before = digest()
        head = store.branch_head(store.run_id, pointer)
        header = store.read_header(store.run_id, *head)
        mark, clock = time.perf_counter(), time.process_time()
        with closing(Probe(store, store.run_id, header.get("sporting_branch_id", pointer), pointer=pointer)) as view:
            view._load_head(semantic=True, head=head)
            seconds, cpu = time.perf_counter() - mark, time.process_time() - clock
            expected = view.tour_view()
            seen_rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            exact = tuple(obj.model_dump_json() for obj in view.windows["cp.events"].objs)
            assert view.head_id == head[0] and view.head_root == head[1]
        assert digest() == before and not store.db.total_changes
    from hashlib import sha256

    return {"arm": "hint" if hint else "baseline", "wall_s": seconds, "cpu_s": cpu, "rss_kib": seen_rss,
            "sqlite_sha256": before, "saved_root": head[1], "decoded": seen,
            "view": expected, "window_models_sha256": sha256(json.dumps(exact).encode()).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--hint", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(args.database, args.hint), sort_keys=True))
