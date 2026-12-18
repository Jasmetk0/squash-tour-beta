"""Career bootstrap may use reviewed specs without activating stock execution."""

import subprocess
import sys


def test_native_creation_preview_does_not_load_stock_execution(tmp_path):
    script = """
import sys
from pathlib import Path

class NoStockExecution:
    def find_spec(self, name, *_):
        if (
            name.split(".")[0] == "sqlalchemy"
            or name.startswith("beta_engine.infrastructure.db")
            or name == "beta_engine.application.calendar_tour_service"
        ):
            raise AssertionError(name)

sys.meta_path.insert(0, NoStockExecution())
from beta_engine.experiment_gen2 import native_creation
from beta_engine.domain.calendar.run_calendar import RunCalendar
target = Path(sys.argv[1])
review = native_creation.create(
    target, name="Pure creation preview", clock=RunCalendar(61, 37, 2000, 2),
    generation=native_creation.RunCalendarInitialPoolPreviewRequest(
        world_package_id="official_fax_world", target_pool_size=8, seed=802,
    ),
)
assert review["preview_only"] is True
assert len(review["preview_fingerprint"]) == 64
assert not target.exists() and not list(target.parent.iterdir())
"""
    result = subprocess.run(
        [sys.executable, "-c", script, str(tmp_path / "career.sqlite")],
        check=False,
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr


def test_existing_execution_exports_keep_original_class_and_stock_base():
    from beta_engine.application.calendar_tour_service import CalendarTourService
    from beta_engine.experiment_gen2 import (
        edition_promotion,
        native_auto_entry,
        native_entry_portfolio,
        native_qmain,
    )

    for module, name in (
        (edition_promotion, "PromoteEditionDraftService"),
        (native_auto_entry, "AutoEntryService"),
        (native_entry_portfolio, "PortfolioEntryService"),
        (native_qmain, "NativeQMainService"),
    ):
        adapter = getattr(module, name)
        assert adapter is getattr(module, name)
        assert issubclass(adapter, CalendarTourService)
        assert adapter.__module__ == module.__name__
        assert adapter.__qualname__ == name
