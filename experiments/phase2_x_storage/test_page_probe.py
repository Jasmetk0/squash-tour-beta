"""Exercise SQLite pager metrics using only disposable generated records."""
import pytest

from .page_probe import probe
from .store import EMPTY, Store, sha


@pytest.mark.parametrize("width", (0, 1))
def test_exact_repeated_selects_on_fresh_connection(tmp_path, width):
    raw = b'{"accepted":[{"match_id":"one"},{"match_id":"two"}],"tail":1}'
    key = sha(raw)
    with Store(tmp_path, width=width) as s:
        pin = s.put("sample", EMPTY, {key: raw})
    measured = probe(tmp_path, pin, [(key, "two"), (key, "one")])
    assert measured["first"]["statements"] == measured["repeated"]["statements"] == 4
    assert measured["first"]["misses"] > 0
    assert measured["repeated"]["hits"] > 0
    assert measured["repeated"]["misses"] == 0
