"""Explicit joint-stack probes, run alone with pytest after composing the candidates.

Needs #2472 and #2465. The archived W52 test also requires #2458 plus #2467.
No fallback, implicit migration or fixture rewrite when a prerequisite is absent.
"""

from contextlib import closing
from hashlib import sha256
import os
import sqlite3
from unittest.mock import patch

import pytest


@pytest.fixture(scope="module", autouse=True)
def _isolated_profile():
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    with patch.dict(os.environ):
        configure_internal_runtime()
        yield


def _heads(path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert not db.execute("SELECT 1 FROM l5_drafts LIMIT 1").fetchone()
        return {branch: [rid, root] for branch, rid, root in db.execute(
            "SELECT branch_id, head_revision_id, head_root FROM l5_branches"
        )}


def _transfer(source, run, branches):
    from beta_engine.experiment_gen2.portable_archive import (
        export_full_archive, import_standalone_archive, preview_full_export,
    )

    archive = source.parent / "full.sqg2"
    target = source.parent / "new-install" / "imported.sqlite"
    original = sha256(source.read_bytes()).digest()
    heads = _heads(source)
    assert set(heads) == set(branches)
    preview = preview_full_export(source)
    assert preview["expected_branch_heads"] == heads
    digest = preview["archive_digest"]
    receipt, raw = export_full_archive(source, archive, expected_branch_heads=heads,
                                       expected_archive_digest=digest)
    assert raw is None and receipt == preview
    assert sha256(archive.read_bytes()).hexdigest() == digest
    restored = import_standalone_archive(archive, target, expected_archive_digest=digest)
    assert restored["run_id"] == restored["sporting_run_id"] == run
    assert restored["viewer_branch_id"] == preview["viewer_branch_id"]
    assert set(restored["restored_branch_ids"]) == set(branches)
    assert _heads(target) == heads == _heads(source)
    assert sha256(source.read_bytes()).digest() == original
    return target


@pytest.mark.parametrize("mode", ["checkpoint.v1", "logical-week.v2"])
def test_historical_fork_transfer_before_continuation(tmp_path, mode):
    from tests.experiment_gen2.test_gen2_legacy_saved_rng import _compare, _fixture, _run

    expected, raw = _fixture(mode)
    path = tmp_path / "historical.sqlite"
    with path.open("xb") as db:
        db.write(raw)
    run, source = expected["owner"]["run"], expected["owner"]["source"]
    initial = _run("source", path, mode, run, source)
    _compare(expected["draw"], initial, mode + ".draw")
    target = _transfer(path, run, (source, "cup-child"))
    before = _heads(path)
    restored = _run("child", target, mode, run, source)
    _compare(initial["sport"], restored, mode + ".restored")
    final = _run("verify", target, mode, run, source)
    _compare(expected["source"], final[source], mode + ".source")
    _compare(expected["restored_child"], final["cup-child"], mode + ".child")
    assert _heads(path) == before


@pytest.mark.parametrize("width", (52, 61))
def test_v3_cohort_fork_transfer_before_continuation(tmp_path, width):
    from tests.experiment_gen2.test_gen2_legacy_saved_rng import _compare
    from tests.experiment_gen2.test_gen2_sport_rng_v3 import CHILD, _phase
    from tests.support.gen2_legacy_rng import audit

    path = tmp_path / "cohort.sqlite"
    owners = _phase(path, "create", "source", (str(width), "1"))
    run, source, _ = owners
    main = _phase(path, "play", "source", owners)
    fork = _phase(path, "play", "fork", owners)
    _compare(main["sport"], fork["sport"], "fork")
    target = _transfer(path, run, (source, CHILD))
    before = _heads(path)
    assert before[CHILD][0] == "child-restore"
    parent = audit(target, run, source, 10)
    assert parent["revisions"][parent["audit"]["head"]]["root"] == main["root"]
    reference = _phase(path, "resume", "fork", owners)
    actual = _phase(target, "resume", "fork", owners)
    _compare(reference, actual, "imported")
    _compare(main["sport"], actual["sport"], "restored")
    assert main["root"] == actual["parent"]
    assert _heads(target) == _heads(path)
    assert _heads(target)[source] == before[source]


def test_w52_v3_archived_main_transfer(tmp_path):
    from beta_engine.experiment_gen2 import native_creation
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
    from tests.api.test_gen2_ordinary_template_carry import (
        CLOCK, _group, _item, _request, compile_native_template_package,
    )
    from tests.api.test_gen2_ordinary_template_prior_publication import _generation
    from tests.support.gen2_legacy_rng import audit

    path = tmp_path / "atp.sqlite"
    request = _request(_item(_group(-2), _group(-1, 2)))
    options = dict(name="Synthetic archived Main", clock=CLOCK, generation=_generation(96),
                   weekly_rng="sport-rng.v3", edition_package=compile_native_template_package(request))
    preview = native_creation.create(path, **options)
    created = native_creation.create(path, confirmation=preview["preview_fingerprint"], **options)
    assert created["archived_main_fingerprint"] == preview["archived_main_fingerprint"]
    run, source = created["run_id"], created["branch_id"]
    target = _transfer(path, run, (source,))
    with closing(L5Store(target, run_id=run)) as store, closing(L5Runtime.open(store, run, source)) as rt:
        assert rt.clock == CLOCK and rt.world.weekly_rng == "sport-rng.v3"
        assert rt.lifecycle[0].sport_rng.seed == 802
        facts = rt.summary["facts"]["native_creation"]
        assert facts["archived_main_fingerprint"] == created["archived_main_fingerprint"]
    audit(target, run, source, 0)
