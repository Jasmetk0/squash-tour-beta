"""Short gates for the separately launched 1,986-match campaign."""
import json

import pytest

from tests.support.ordinary_campaign_stage import advance, preflight, _campaign, _checked_index, _copy_checkpoint


@pytest.mark.pr_critical
@pytest.mark.parametrize("managed,previous,retry,error", [
    (True, True, False, "fresh campaign"),
    (True, False, True, "fresh campaign"),
    (True, True, True, "fresh campaign"),
    (False, True, True, "new segment or a Replay retry"),
])
def test_conflicting_campaign_sources_fail_before_preflight(tmp_path, monkeypatch, managed, previous, retry, error):
    from tests.support import ordinary_campaign_stage as stages

    def unexpected_campaign():
        pytest.fail("Conflicting inputs must be rejected before constructing the campaign")

    monkeypatch.setattr(stages, "_campaign", unexpected_campaign)
    dest = tmp_path / "unused"
    with pytest.raises(ValueError, match=error):
        advance(dest, tmp_path if previous else None, retry_replay=tmp_path if retry else None, managed=managed)
    assert not dest.exists()


@pytest.mark.pr_critical
def test_eight_big_fields_and_prior_season_entry_compile_together():
    counts = preflight(_campaign())["matches"]
    assert counts[:5] == [0, 0, 112, 127, 248]
    assert counts[6:] == [239, 248, 239, 168, 127]
    assert sum(counts[:5]) == 487 and sum(counts) == 1986


@pytest.mark.smoke
def test_freeze_and_reopen_exact_large_calendar_without_playing_it(tmp_path):
    target = tmp_path / "opening"
    report = advance(target)
    assert report["week"] == 2 and report["matches"] == 0
    assert not report["root_replay"]
    assert (target / "checkpoint.json").exists()
    with pytest.raises(FileExistsError):
        advance(target)


@pytest.mark.pr_critical
def test_checkpoint_rejects_duplicate_ids_and_lost_prior_season_evidence():
    plan = {"matches": [0, 0, 1, 1, 0, 1, 1, 1], "source": "synthetic"}
    row = dict(week=26, source="synthetic", matches=["one", "two"])
    assert _checked_index(row, plan) == 5
    for ids in (["one", "one", "two"], ["one", "one"], ["one", None], "ab"):
        with pytest.raises(ValueError, match="match history"):
            _checked_index(dict(row, matches=ids), plan)
    with pytest.raises(ValueError, match="prior-season"):
        _checked_index(dict(row, week=53, matches=["one", "two", "three"]), plan)


@pytest.mark.smoke
def test_short_real_resume_guards_do_not_enter_the_campaign(tmp_path):
    from beta_engine.domain.run_packages import canonical_hash
    from tests.api.test_gen2_ordinary_template_package import CLOCK, SMALL, _create, _request, _selection, _source
    from tests.support.ordinary_campaign_stage import _play_segment, _saved_root

    original = tmp_path / "short"
    original.mkdir()
    request = _request(_selection(_source(CLOCK, SMALL)))
    career = _create(original, request)
    result = _play_segment(career, request, 1, 2, career.root)
    plan = dict(source="short-source", matches=[0, 0, 1, 0, 0, 1, 1, 1])
    record = dict(week=2, source=plan["source"], matches=[], opening=career.opening,
                  head=result["saved_head_revision_id"])
    record["saved_root"] = _saved_root(career, record)

    def copy(name, data, checksum):
        dest = tmp_path / name
        dest.mkdir()
        (original / "checkpoint.json").write_text(json.dumps(dict(data, manifest_sha256=checksum)), encoding="utf-8")
        return _copy_checkpoint(original, dest, plan)

    with pytest.raises(ValueError, match="manifest changed"):
        copy("changed", dict(record, head="foreign"), canonical_hash(record))
    wrong = dict(record, saved_root="a"*64)
    with pytest.raises(ValueError, match="Saved head"):
        copy("mixed", wrong, canonical_hash(wrong))
    wrong = dict(record, week=26, matches=["false-match"])
    with pytest.raises(ValueError, match="Saved Run boundary"):
        copy("wrong-boundary", wrong, canonical_hash(wrong))
    wrong = dict(record, tour_fingerprint="e"*64)
    with pytest.raises(ValueError, match="Saved Tour"):
        copy("wrong-publication", wrong, canonical_hash(wrong))
    old = dict(record)
    del old["saved_root"]
    _, _, legacy = copy("legacy", old, None)
    assert legacy == 1
    clone, restored, index = copy("clean", record, canonical_hash(record))
    assert index == 1 and restored == record
    next_week = _play_segment(clone, request, 2, 3, record["head"])
    assert next_week["saved_head_revision_id"] != record["head"] and not next_week["matches"]
    assert _saved_root(career, record) == record["saved_root"]


@pytest.mark.smoke
def test_interrupted_final_replay_rechecks_a_copy_without_replaying_the_segment(tmp_path, monkeypatch):
    from subprocess import TimeoutExpired
    from beta_engine.domain.run_packages import canonical_hash
    from tests.api.test_gen2_ordinary_template_package import CLOCK, SMALL, _create, _request, _selection, _source
    from tests.support import ordinary_campaign_stage as stages

    # Shorten only the fixture. The simulation, backup, HTTP cold checks and retry audit stay real.
    request = _request(_selection(_source(CLOCK, SMALL)))
    monkeypatch.setattr(stages, "STOPS", (1, 2, 3))
    monkeypatch.setattr(stages, "_campaign", lambda: request)
    monkeypatch.setattr(stages, "preflight", lambda req: dict(source="small", matches=[0, 0]))
    monkeypatch.setattr(stages, "_create", lambda dest, req, *, players: _create(dest, req))
    first = tmp_path / "first"
    opening = advance(first)
    assert opening["week"] == 2 and not opening["root_replay"]
    previous_manifest = (first / "checkpoint.json").read_bytes()
    source = tmp_path / "interrupted"

    def interrupt(*args, **kwargs):
        raise TimeoutExpired("audit", 3600)

    with monkeypatch.context() as fault:
        fault.setattr(stages, "_replay_from_root", interrupt)
        with pytest.raises(TimeoutExpired):
            advance(source, previous=first)
    ready = source / "replay-ready.json"
    original = ready.read_bytes()
    record = json.loads(original)
    assert record["root_replay"] is False and record["week"] == 3
    assert record["head"] != opening["head"]
    assert record["saved_root"] != json.loads(previous_manifest)["saved_root"]
    assert (first / "checkpoint.json").read_bytes() == previous_manifest
    assert not (source / "checkpoint.json").exists()
    monkeypatch.setattr(stages, "_play_segment", lambda *args: pytest.fail("Retry replayed the segment"))
    with pytest.raises(ValueError, match="private checkpoint"):
        advance(tmp_path / "as-segment", previous=source)
    with pytest.raises(ValueError, match="either"):
        advance(tmp_path / "ambiguous", previous=source, retry_replay=source)
    altered = dict(record, tour_fingerprint="e"*64)
    ready.write_text(json.dumps(altered), encoding="utf-8")
    with pytest.raises(ValueError, match="manifest changed"):
        advance(tmp_path / "changed", retry_replay=source)
    del altered["manifest_sha256"]
    altered["manifest_sha256"] = canonical_hash(altered)
    ready.write_text(json.dumps(altered), encoding="utf-8")
    with pytest.raises(ValueError, match="Saved Tour"):
        advance(tmp_path / "wrong-tour", retry_replay=source)
    assert not (tmp_path / "wrong-tour" / "checkpoint.json").exists()
    ready.write_bytes(original)
    target = tmp_path / "retried"
    report = advance(target, retry_replay=source)
    assert report["root_replay"] and report["head"] == record["head"]
    assert 0 < report["replay_seconds"] <= report["seconds"]
    completed = json.loads((target / "checkpoint.json").read_text(encoding="utf-8"))
    assert completed["root_replay"] and completed["saved_root"] == record["saved_root"]
    assert ready.read_bytes() == original and not (source / "checkpoint.json").exists()


@pytest.mark.smoke
def test_eight_big_fields_stop_at_first_cold_draw_before_any_match(tmp_path):
    opening = tmp_path / "opening"
    draw = tmp_path / "draw"
    advance(opening)
    unchanged = (opening / "checkpoint.json").read_bytes()
    result = advance(draw, previous=opening)
    assert result["week"] == 9 and result["matches"] == 0 and not result["root_replay"]
    assert (opening / "checkpoint.json").read_bytes() == unchanged
    record = json.loads((draw / "checkpoint.json").read_text(encoding="utf-8"))
    plan = preflight(_campaign())
    assert record["first_draw"]["edition"] == plan["first"]
    assert len(record["first_draw"]["draw_input"]) == 64
    clone = tmp_path / "resume"
    clone.mkdir()
    _, copied, index = _copy_checkpoint(draw, clone, plan)
    assert copied["first_draw"] == record["first_draw"] and plan["matches"][index] == 112
    print(f"W52 S1W9 saved and reopened players=592 drawn=240 Q=128 Main=128 matches=0 "
          f"bytes={result['database_bytes']} seconds={result['seconds']:.3f}")


@pytest.mark.smoke
def test_managed_checkpoint_keeps_the_original_admin_career_at_birth(tmp_path):
    from tests.support.gen2_managed import call, route, serve_managed

    target = tmp_path / "initial"
    with pytest.raises(ValueError, match="fresh campaign"):
        advance(target, previous=target, managed=True)
    assert not target.exists()
    result = advance(target, managed=True)
    record = json.loads((target / "checkpoint.json").read_text(encoding="utf-8"))
    opening = record["opening"]
    assert result["week"] == 2 and result["matches"] == 0
    assert result["head"] != opening["revision_id"]
    with serve_managed(target / "managed") as (client, _, __):
        run, = call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]
        original = call(client, "GET", route(run, "calendar-tour"), 200).json()
        assert run["profile_id"] == opening["profile_id"] == "synthetic-w52-atp-two-seasons-v1"
        assert original["saved_head_revision_id"] == opening["revision_id"]


@pytest.mark.pr_critical
@pytest.mark.parametrize("status", [200, 409])
def test_large_cold_view_scopes_the_longer_read_to_one_get(monkeypatch, status):
    from types import SimpleNamespace
    from tests.api import test_saved_revision_history_api
    from tests.api.test_gen2_ordinary_template_large_campaign import _cold_campaign_view

    calls = []
    response = {"saved": True}

    def request(method, url, *, timeout):
        calls.append((method, url, timeout))
        return status, response

    monkeypatch.setattr(test_saved_revision_history_api, "_request", request)
    tour = SimpleNamespace(url="http://127.0.0.1/calendar-tour")
    if status == 200:
        assert _cold_campaign_view(tour) is response
    else:
        with pytest.raises(AssertionError):
            _cold_campaign_view(tour)
    assert calls == [("GET", tour.url, 600)]
