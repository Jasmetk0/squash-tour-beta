"""Standard Admin must not silently open the experimental FAX schema."""

import hashlib

import pytest

from beta_engine.api.gen2_admin import create_gen2_admin_app
from beta_engine.experiment_gen2.fax_neutral_setup import create_neutral_setup

pytestmark = pytest.mark.pr_critical


def test_standard_tour_admin_rejects_fax_setup_before_opening_writer(tmp_path):
    setup = tmp_path / "setup.sqlite"
    created = create_neutral_setup(setup, display_name="Reviewed test FAX")
    before = hashlib.sha256(setup.read_bytes()).hexdigest()

    with pytest.raises(ValueError, match="pinned offline FAX replay audit"):
        create_gen2_admin_app(setup, created["run_id"], created["branch_id"])

    assert hashlib.sha256(setup.read_bytes()).hexdigest() == before
    for suffix in ("-wal", "-shm", "-journal"):
        # SQLite read-only checks can create a WAL-index on some builds. The
        # primary file above must remain byte-identical in all cases.
        sidecar = setup.with_name(setup.name + suffix)
        assert not sidecar.exists() or sidecar.stat().st_size == 0 or suffix == "-shm"
