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


def test_confirmed_native_creation_does_not_load_stock_execution(tmp_path):
    script = """
import sqlite3
import sys
from contextlib import closing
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
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError
target = Path(sys.argv[1])
opening = dict(
    name="Pure creation confirmation", clock=RunCalendar(61, 37, 2000, 2),
    generation=native_creation.RunCalendarInitialPoolPreviewRequest(
        world_package_id="official_fax_world", target_pool_size=8, seed=802,
    ),
)
review = native_creation.create(target, **opening)
try:
    native_creation.create(target, confirmation="a"*64, **opening)
except ValueError:
    assert not list(target.parent.iterdir())
else:
    raise AssertionError("A stale confirmation gained a genesis")
created = native_creation.create(target, confirmation=review["preview_fingerprint"], **opening)
assert created["preview_only"] is False and created["preview_fingerprint"] == review["preview_fingerprint"]

from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
owner = created["run_id"], created["branch_id"]
with closing(L5Store(target, run_id=owner[0])) as store:
    try:
        L5Runtime.inspect_staged_native_opening(store, *owner,
            expected_head=(created["revision_id"], created["root"]))
    except G2IntegrityError as exc:
        assert "read-only inspection" in str(exc)
    else:
        raise AssertionError("Staged inspection accepted a writable session")
with closing(sqlite3.connect(target.as_uri()+"?mode=ro", uri=True)) as db:
    assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    assert db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (1,)
    assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
"""
    result = subprocess.run(
        [sys.executable, "-c", script, str(tmp_path / "career.sqlite")],
        check=False,
        text=True,
        capture_output=True,
        timeout=45,
    )
    assert result.returncode == 0, result.stderr


def test_staging_publication_refuses_uncheckpointed_primary(tmp_path, monkeypatch):
    from pathlib import Path

    import pytest

    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.experiment_gen2 import native_creation
    from beta_engine.experiment_gen2.ledger import G2IntegrityError

    # In a fresh subprocess test the profile is selected before any runtime
    # import. Here we inject the sidecar only after the actual L5 writer closes.
    target = tmp_path / "career.sqlite"
    creation = dict(
        name="Staging publication guard", clock=RunCalendar(52, 1, 2000, 2),
        generation=native_creation.RunCalendarInitialPoolPreviewRequest(
            world_package_id="official_fax_world", target_pool_size=8, seed=802,
        ),
    )
    verify = native_creation._require_checkpointed_stage

    def unexpected_wal(path):
        assert isinstance(path, Path) and path.is_file()
        path.with_name("new.sqlite-wal").write_bytes(b"pending staging WAL")
        return verify(path)

    monkeypatch.setattr(native_creation, "_require_checkpointed_stage", unexpected_wal)
    preview = native_creation.create(target, **creation)
    with pytest.raises(G2IntegrityError, match="checkpointed"):
        native_creation.create(target, confirmation=preview["preview_fingerprint"], **creation)
    assert not list(tmp_path.iterdir())
