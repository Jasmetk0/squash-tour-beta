"""Saved FAX first-entry parsing is independent of the legacy stores."""

import hashlib
import subprocess
import sys

import pytest

from beta_engine.domain.players.saved_player_tour_entry_triggers import (
    PLAYER_TOUR_ENTRY_COMPONENT_KEY,
    load_saved_tour_entry_triggers,
)
from beta_engine.domain.tournaments.saved_definitive_wild_card_assignments import (
    DEFINITIVE_WILD_CARD_ASSIGNMENT_COMPONENT_KEY,
    load_saved_definitive_wild_card_assignments,
)


@pytest.mark.parametrize(
    ("key", "rows", "reader"),
    (
        (PLAYER_TOUR_ENTRY_COMPONENT_KEY, "triggers", load_saved_tour_entry_triggers),
        (
            DEFINITIVE_WILD_CARD_ASSIGNMENT_COMPONENT_KEY,
            "assignments",
            load_saved_definitive_wild_card_assignments,
        ),
    ),
)
def test_pure_saved_reader_preserves_absence_empty_and_hash(key, rows, reader):
    scope = {"run_id": "run", "branch_id": "branch"}
    assert reader({"content": {}}, **scope) is None
    component = {rows: [], "fingerprint": hashlib.sha256(b"[]").hexdigest()}
    payload = {"content": {key: component}}
    assert reader(payload, **scope) == ()
    payload["content"][key]["fingerprint"] = "0" * 64
    with pytest.raises(ValueError, match="fingerprint mismatch"):
        reader(payload, **scope)


def test_saved_fax_entry_evidence_import_does_not_load_sqlalchemy():
    subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; import beta_engine.application.saved_fax_entry_evidence; "
            "assert 'sqlalchemy' not in sys.modules",
        ],
        check=True,
        timeout=15,
    )
