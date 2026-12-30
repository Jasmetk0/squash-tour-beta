"""Sparse synthetic checks at distant boundaries. No skipped week is simulated."""
import pytest

from . import cases, inputs, reference
from .ledger import Ledger
from .native import calculate


@pytest.mark.parametrize("width", (52, 61))
def test_a_hundred_season_boundaries(width):
    raw = cases._input(width, 2 * width, best=15)
    raw.update(run_calendar=inputs.RunCalendar(width, 37 if width == 61 else 1, 2000, 101))
    ledger = Ledger()
    rows = []
    for season in range(1, 101):
        t = width * season
        # The award first appears on the final week. Its predecessor reaches
        # the exclusive boundary in that same week. Expired records still bind.
        rows.append(cases._award("a", f"cup/{season}", season, t - 2, width))
        close = dict(raw, results=tuple(rows), week=inputs.date(t - 1, width))
        before = inputs.stock(**close)
        reference.compare(before, ledger(**close))
        assert before.rows[0].counted_results == (rows[-1],)
        new = cases._award("b", f"last/{season}", season, t - 1, width)
        opening = dict(close, results=(*rows, new), week=inputs.date(t, width), previous=before)
        expected = inputs.stock(**opening)
        reference.compare(expected, ledger(**opening))
        reference.compare(expected, calculate(**opening))
        assert ledger.reason == "advance"
        if season > 1:
            changed = rows[0].model_copy(update={"source_fingerprint": "corrected"})
            alternate = dict(opening, results=(changed, *rows[1:], new))
            other = inputs.stock(**alternate)
            assert other.input_fingerprint != expected.input_fingerprint and other.rows == expected.rows
            reference.compare(other, ledger(**alternate))
            reference.compare(other, calculate(**alternate))
        rows.append(new)
