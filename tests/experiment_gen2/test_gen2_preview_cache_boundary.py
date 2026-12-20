"""Preview reuse boundaries. Real SQLite invalidation, isolated planner seam."""

from contextlib import closing, nullcontext
import sqlite3
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2.runtime_l2 import L2Runtime

pytestmark = pytest.mark.pr_critical


class Probe(L2Runtime):
    def __init__(self, db):
        self.store = SimpleNamespace(db=db)
        self.pointer_id = "pointer"
        self.head_id = "head"
        self.head_root = "root"
        self.draft_link = "draft"
        self.draft_version = 0
        self.tour_fingerprint = "tour"
        self.cp_fp = "checkpoint"
        self._replay = False
        self._finals_execution = None
        self.fail = False

    def _step_scope(self):
        return nullcontext()

    def _preview_slot(self, command):
        if self.fail:
            raise ValueError("invalid review")
        return {"impact": {"selected_match_ids": ["one", "two"]}}, object()

    def _preview_general(self, command):
        return self._preview_slot(command)


def command(action="next-match"):
    return SimpleNamespace(action=action, model_dump_json=lambda: action)


@pytest.mark.parametrize("action", ["next-match", "transition"])
def test_public_payload_does_not_alias_cached_nested_data(tmp_path, action):
    with closing(sqlite3.connect(tmp_path / "source.db")) as db:
        rt = Probe(db)
        cmd = command(action)
        payload = rt.preview_payload(cmd)
        key, prepared = rt._preview_cache
        assert key == rt._preview_cache_key(cmd)
        payload["impact"]["selected_match_ids"][0] = "foreign"
        assert prepared[0]["impact"]["selected_match_ids"] == ["one", "two"]
        exposed = rt.preview(cmd)
        assert rt._preview_cache is None
        assert exposed[0]["impact"]["selected_match_ids"] == ["one", "two"]


def test_rejected_new_review_erases_previous_preparation(tmp_path):
    with closing(sqlite3.connect(tmp_path / "source.db")) as db:
        rt = Probe(db)
        cmd = command()
        rt.preview_payload(cmd)
        rt.fail = True
        with pytest.raises(ValueError, match="invalid review"):
            rt.preview_payload(cmd)
        assert rt._preview_cache is None


@pytest.mark.parametrize("attribute", ["pointer_id", "head_root", "draft_link", "draft_version",
                                      "cp_fp", "tour_fingerprint"])
def test_source_change_invalidates_review_key(tmp_path, attribute):
    with closing(sqlite3.connect(tmp_path / "source.db")) as db:
        rt = Probe(db)
        cmd = command()
        rt.preview_payload(cmd)
        key, _ = rt._preview_cache
        setattr(rt, attribute, "changed")
        assert rt._preview_cache_key(cmd) != key


def test_local_and_external_commits_at_same_head_invalidate_review(tmp_path):
    path = tmp_path / "source.db"
    with closing(sqlite3.connect(path)) as db, closing(sqlite3.connect(path)) as external:
        db.execute("CREATE TABLE history (value TEXT)")
        db.commit()
        rt = Probe(db)
        cmd = command()
        rt.preview_payload(cmd)
        key, _ = rt._preview_cache
        db.execute("INSERT INTO history VALUES ('local')")
        db.commit()
        assert key != rt._preview_cache_key(cmd)

        rt.preview_payload(cmd)
        key, _ = rt._preview_cache
        external.execute("INSERT INTO history VALUES ('external')")
        external.commit()
        assert key != rt._preview_cache_key(cmd)
        assert rt.head_id == "head"


@pytest.mark.parametrize("attribute", ["_replay", "_finals_execution"])
def test_replay_and_special_finals_confirmation_never_retain_public_preparation(tmp_path, attribute):
    with closing(sqlite3.connect(tmp_path / "source.db")) as db:
        rt = Probe(db)
        setattr(rt, attribute, True)
        assert rt.preview_payload(command())["impact"]["selected_match_ids"] == ["one", "two"]
        assert rt._preview_cache is None
