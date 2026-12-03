"""Historical prefix digests must stay byte-identical across every prefix."""
import pytest

from beta_engine.domain.players.native_week_prefix_hashes import native_week_prefix_hashes
from beta_engine.domain.run_packages import canonical_hash


@pytest.mark.parametrize("n", [0, 1, 2, 4, 12, 31])
def test_every_prefix_matches_historical_hash(n):
    body = {"source_checkpoint": {"text": "kořen 🎾", "values": [None, False, -0.0, 42]},
            "schema_version": "calendar_sporting_checkpoint.v11",
            "run_id": 'r"č', "branch_id": "b",
            "native_weeks": [{"z": i, "a": ["ě", {"q": i*i}]} for i in range(n)]}
    expected = [canonical_hash({**body, "native_weeks": body["native_weeks"][:i+1]})
                for i in range(n)]
    assert list(native_week_prefix_hashes(body)) == expected
    assert list(native_week_prefix_hashes(dict(reversed(tuple(body.items()))))) == expected


def test_native_fixture_uses_identical_historical_prefixes():
    from tests.domain.test_calendar_native_sporting_checkpoint import prepared
    state, _ = prepared()
    body = state.model_dump(mode="json")
    assert list(native_week_prefix_hashes(body))[-1] == state.fingerprint
