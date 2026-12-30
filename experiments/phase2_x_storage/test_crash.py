"""Fault coverage and a negative control for the X state oracle."""
import pytest

from experiments.phase2_x_storage.crash import _control, _expect, run
from experiments.phase2_x_storage.store import Store


def test_process_death_lost_ack_and_writer_reader_overlap():
    results = run()
    common = {"begin", "before_manifest", "manifest", "before_catalog", "catalog",
              "before_commit", "commit", "ack", "reply"}
    pack = {"segment_create", "partial", "flush", "fsync", "published"}
    for mode in ("sqlite", "pack16"):
        result = results[mode]
        assert len(set(result["roots"])) == 3
        cases = result["cases"]
        killed = {c["cut"] for c in cases if c["fault"] == "kill"}
        assert killed == (common if mode == "sqlite" else common | pack)
        assert {c["fault"] for c in cases} == {"kill", "ENOSPC", "EIO"}
        assert {c["cut"] for c in cases if c["expected"] == "after"} == {"commit", "ack", "reply"}
        assert all(c["verified"] and c["retry"] == "after" for c in cases)
        assert result["concurrent"]["stale"] == "conflict"
        assert result["concurrent"]["readers"] == ["before", "after"]


def test_oracle_detects_partial_sql_publication(tmp_path):
    """A stray unreachable frame must differ from the uninterrupted control."""
    state = _control(tmp_path, 0)[-1]
    with Store(tmp_path) as store:
        store.db.execute("INSERT INTO frames VALUES (?,?)", ("bad", b"unreachable"))
        with pytest.raises(ValueError, match="inline frame set|physical SQL state"):
            _expect(store, state)
