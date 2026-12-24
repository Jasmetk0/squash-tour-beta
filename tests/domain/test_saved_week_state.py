import subprocess
import sys

import pytest

from beta_engine.domain.players.saved_week_state import (
    _parse_health_json,
    _parse_lifecycle_json,
)


def test_week_state_schema_dispatch_imports_no_legacy_orm():
    code = """
import sys
import beta_engine.domain.players.saved_week_state
assert "beta_engine.infrastructure.db.models" not in sys.modules
assert "sqlalchemy" not in sys.modules
"""
    subprocess.run([sys.executable, "-c", code], check=True, timeout=30)


@pytest.mark.parametrize("parse", [_parse_health_json, _parse_lifecycle_json])
@pytest.mark.parametrize("payload", ["{", "null", '{"schema_version":"not-a-week-state.v9"}'])
def test_dispatch_does_not_accept_unknown_or_malformed_week_states(parse, payload):
    with pytest.raises(ValueError):
        parse(payload)


def test_legacy_week_state_parser_imports_resolve_to_the_shared_implementations():
    from beta_engine.infrastructure.db import (
        player_health_state,
        player_lifecycle_state,
    )

    assert player_health_state._parse_health_json is _parse_health_json
    assert player_lifecycle_state._parse_lifecycle_json is _parse_lifecycle_json
