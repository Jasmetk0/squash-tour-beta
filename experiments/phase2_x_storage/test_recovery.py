"""Adversarial regressions from independent review of fd676bf37."""
import json

import pytest

from .store import EMPTY, Store, encode, receipt, sha


@pytest.mark.parametrize("segment", [0, 16])
def test_corrupt_old_data_cannot_be_extended(tmp_path, segment):
    with Store(tmp_path, segment_mib=segment) as s:
        before = s.put("A", EMPTY, {sha(b"a"): b"a"})
        if segment:
            next(tmp_path.glob("*.pack")).unlink()
        else:
            s.db.execute("UPDATE frames SET body=zeroblob(length(body))")
        with pytest.raises((ValueError, FileNotFoundError)):
            s.put("B", before, {sha(b"b"): b"b"})
        assert s.head() == before


@pytest.mark.parametrize("segment", [0, 16])
def test_untrusted_replay_cannot_append_foreign_data(tmp_path, segment):
    data = {sha(b"a"): b"a"}
    with Store(tmp_path, segment_mib=segment) as s:
        before = s.put("A", EMPTY, data)
        s.put("B", before, {sha(b"b"): b"b"})
        first, second = s.db.execute("SELECT request,delta FROM commits ORDER BY seq")
        delta = encode(json.loads(first[1]) + json.loads(second[1]))
        fake = receipt("A", EMPTY, first[0], delta)
        s.db.execute("DELETE FROM commits WHERE cmd='B'")
        s.db.execute("UPDATE commits SET root=?,delta=?", (fake, delta))
    with Store(tmp_path, segment_mib=segment) as s:
        with pytest.raises(ValueError, match="retry request"):
            s.put("A", EMPTY, data)
        with pytest.raises(ValueError):
            s.verify(before)
        assert not s.pins
