"""Report-binding contracts. Only the separate native runner test performs a real Restore."""

from copy import deepcopy
import json
import os
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from tools import bench_fax_v03_full_season as bench
from tools.rng_v3 import accept_fax, fax_reports


@pytest.mark.parametrize("profile,writer,expected", [
    (None, None, "on"), ("", None, "on"), ("off", None, "on"),
    ("fast", None, "on"), ("fast-verify", None, "verify"), ("fast-verify", "off", None),
])
def test_writer_mode_before_runtime_import(profile, writer, expected):
    env = {}
    if profile is not None:
        env["SQUASH_GEN2_PROFILE"] = profile
    if writer is not None:
        env["SQUASH_GEN2_CPP_CANONICAL"] = writer
    with patch.dict(os.environ, env, clear=True):
        bench.configure_benchmark_runtime()
        assert os.environ.get("G2_CPP_CANONICAL") == expected


def test_audit_forgets_inherited_profile_and_keeps_explicit_overrides():
    env = {"SQUASH_GEN2_PROFILE": "fast-verify", "SQUASH_GEN2_MATCH_WORKERS": "0"}
    with patch.dict(os.environ, env, clear=True):
        bench.configure_benchmark_runtime()
        assert os.environ["G2_CPP_CANONICAL"] == "verify"
        accept_fax._configure_inspection()
        assert "G2_CPP_CANONICAL" not in os.environ
        assert "SQUASH_GEN2_PROFILE" not in os.environ
        assert os.environ["SQUASH_GEN2_MATCH_WORKERS"] == "0"


def _example(rt, inspection, ordinal, head):
    ranking = inspection["closing_ranking" if ordinal == 121 else "ranking"]
    finals = deepcopy(inspection["finals"])
    recovery = fax_reports._expected_restore(rt, head, "pre", "pre-root")
    week = (1, 61) if ordinal == 121 else (2, 1)
    return dict(
        schema_version="fax_v03_full_season_benchmark.v3",
        config=dict(players=1040, seed=2030001, start_year=2030, weeks_per_season=61, offset=37,
                    native_finals=True, owned_editions=76, weekly_rng="sport-rng.v3",
                    numerics="sport-math.v3.candidate.1", open_next_season=True, target_ordinal=ordinal,
                    portfolio_fingerprint="package"),
        integrity=dict(final_week=dict(season_index=week[0], week=week[1]), final_head_id=head[0],
                       final_head_root=head[1], final_ranking_fingerprint=ranking,
                       restore_check=dict(recovery, copy_s=1, restore_s=2)),
        totals=dict(cold_reopen_s=2, audit_checkpoint_s=1),
        sporting_counts=dict(ordinary_editions_drawn=75, ordinary_editions_confirmed=75,
                             ordinary_matches_played=5000, ordinary_editions_insufficient=[],
                             finals_editions_drawn=1, finals_editions_confirmed=1, finals_matches_played=15,
                             persisted_matches_played=5015, total_matches_played=5015),
        finals=finals,
        saved_state_digest=bench.canonical_hash(dict(
            final_head_root=head[1], final_ranking_fingerprint=ranking,
            ordinary_editions_drawn=75, ordinary_editions_confirmed=75,
            persisted_matches_played=5015, finals=finals)),
    )


@pytest.fixture
def pair():
    parent = ("rev-000134", "close")
    current = ("rev-000135", "open")
    store = Mock()
    store.read_header.return_value = {"sequence": 27}
    store.get_json.return_value = dict(command=dict(action="season-transition", command_id="season-transition-o121",
                                                   expected_saved_head=parent[0]))
    rt = SimpleNamespace(run_id="r", pointer_id="b", store=store, head_id=current[0], head_root=current[1],
                         header=dict(parent_revision_id=parent[0], parent_root=parent[1], steps=["step"]),
                         ancestors=lambda: [current, parent, ("pre", "pre-root")])
    inspection = dict(scope="one-reference-season-and-rollover", week=(2, 1), portfolio_fingerprint="package",
                      closing_ranking="old", ranking="new", ordinary=(75, 75, 5000),
                      finals=dict(played_match_ids=list(range(15)), source_saved_head="pre", confirmed=True))
    return (rt, inspection, _example(rt, inspection, 121, parent),
            _example(rt, inspection, 122, current))


def test_pair_is_bound_to_both_saves(pair):
    assert fax_reports.check_reports(*pair)["closing_root"] == "close"
    rt, inspection, closing, opening = pair
    opening["integrity"]["restore_check"] = closing["integrity"]["restore_check"]
    with pytest.raises(ValueError, match="restore_check"):
        fax_reports.check_reports(rt, inspection, closing, opening)


@pytest.mark.parametrize("index,path,replacement", [
    (1, "scope", "prefix-only"),
    (2, "integrity.final_ranking_fingerprint", "new"),
    (2, "integrity.final_head_root", "open"),
    (2, "integrity.restore_check.scope", "source"),
    (2, "integrity.restore_check.target_revision_id", "other"),
    (3, "integrity.restore_check.restored_head_root", "0" * 64),
    (3, "integrity.restore_check", None),
    (3, "integrity.final_ranking_fingerprint", "old"),
    (3, "config.weekly_rng", "logical-week.v2"),
    (3, "config.owned_editions", 75),
    (3, "sporting_counts.persisted_matches_played", 5000),
    (3, "finals.played_match_ids", [1] * 15),
    (3, "finals.confirmed", 1),
    (3, "totals.audit_checkpoint_s", float("nan")),
    (3, "saved_state_digest", "unrelated"),
])
def test_pair_rejects_mixed_evidence(pair, index, path, replacement):
    row = pair[index]
    *keys, field = path.split(".")
    for key in keys:
        row = row[key]
    row[field] = replacement
    with pytest.raises(ValueError):
        fax_reports.check_reports(*pair)


def test_partial_modes_cannot_accept_a_pair(tmp_path):
    for prefix, rollover in ((True, True), (False, False)):
        with pytest.raises(ValueError, match="full rollover"):
            accept_fax.accept(tmp_path / "absent", prefix, rollover=rollover, reports=({}, {}))


def test_physical_log_scan_rejects_duplicate_wrong_owner_and_missing_rows():
    from tools.rng_v3.fax_logs import _accumulate

    result = dict(match_id="m", rally_log=dict(match_id="m", total_rallies=1, events=[{}]),
                  timeline_log=dict(match_id="m", total_timeline_events=2, rally_event_count=1, events=[{}, {}]),
                  stamina_log=dict(match_id="m", total_transitions=2, transitions=[{}, {}]))
    slot = dict(schema_version="calendar_global_slot.v3", accepted=[dict(match_id="m", result=result)])
    seen = set()
    raw = json.dumps(slot).encode()
    assert _accumulate(raw, seen) == (1, 2)
    with pytest.raises(ValueError, match="Duplicate"):
        _accumulate(raw, seen)
    for section, field, invalid in (
        ("rally_log", "events", []), ("rally_log", "match_id", "foreign"),
        ("timeline_log", "events", [{}]), ("timeline_log", "rally_event_count", 2),
        ("stamina_log", "transitions", [{}]), ("stamina_log", "total_transitions", 0),
    ):
        changed = deepcopy(slot)
        changed["accepted"][0]["result"][section][field] = invalid
        with pytest.raises(ValueError):
            _accumulate(json.dumps(changed).encode(), set())
