"""Cross the 16 MiB boundary with deterministic incompressible bytes only."""
from contextlib import closing
import random
import shutil
import sqlite3

import pytest

from .store import EMPTY, Store, file_hash, sha


def test_catalogue_backup_alone_loses_immutable_segments(tmp_path):
    source, target = tmp_path / "source", tmp_path / "restored"
    target.mkdir()
    rng = random.Random(2489)  # Test bytes only, no sporting meaning.
    data = [rng.randbytes(6 << 20) for _ in range(3)]
    inputs = {sha(raw): raw for raw in data}
    with Store(source, segment_mib=16) as s:
        pin = s.put("multi", EMPTY, inputs)
        assert s.verify(pin) == 3
        with closing(sqlite3.connect(target / "index.sqlite")) as db:
            s.db.backup(db)
    packs = sorted(source.glob("*.pack"))
    assert len(packs) == 2
    for part in packs:
        assert part.stat().st_size <= 16 << 20
        assert file_hash(part) == part.stem
        with Store(target) as copy:
            with pytest.raises(FileNotFoundError):
                copy.verify(pin)
        shutil.copyfile(part, target / part.name)
    with Store(target) as copy:
        assert copy.verify(pin) == len(inputs)
        assert {k: copy.get(k) for k in copy} == inputs
        assert copy.orphans() == []
