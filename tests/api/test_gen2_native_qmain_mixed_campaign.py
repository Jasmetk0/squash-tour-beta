"""One real W52 campaign with three mixed Qualifying cohorts and S2 expiry."""

import json

import pytest

from tests.api.test_gen2_native_qmain_cross_week import (
    CROSS_ADOPTION,
    CrossWeekCompositionCase,
)
from tests.api.test_gen2_native_qmain_mixed import _points, _round
from tests.api.test_gen2_native_qmain_season_campaign import _advance_to
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario
from tests.support.gen2_native_qmain import (
    ADOPTION,
    CompositionCase,
    complete_match_hashes,
    players_in,
    published_professionals,
    same_sporting_state,
)

CAMPAIGN_SCOPE = "native_qmain_mixed_campaign.v1"
Q_WEEKS = (4, 20, 51)
GROUPS = tuple(
    (f"synthetic-dense-a-w{week:02d}", f"synthetic-dense-b-w{week:02d}")
    for week in Q_WEEKS
)


def _create(tmp_path, *, population=32, database_name="campaign.sqlite", cli=run_cli):
    setup = NativeScenario(name="Three authored W52 overlap windows", population=population)
    geometry = {"main": 4, "qualification": 4, "qualifier_spots": 1, "main_seed_count": 1}
    entities = []
    for q_week, (ordinary, cross) in zip(Q_WEEKS, GROUPS, strict=True):
        a = CompositionCase(ordinary, **geometry).category()["entities"][0]
        b = CrossWeekCompositionCase(cross, **geometry).category()["entities"][0]
        for entity in (a, b):
            entity["scope"] = CAMPAIGN_SCOPE
            payload = entity["payload"]
            payload["announcement_week"]["week"] = q_week - 1
            payload["week"]["week"] = q_week + (entity is b)
            payload["seed"] += q_week + (entity is b)
            if entity is b:
                payload["qualification_week"]["week"] = q_week
        entities.extend((a, b))
    path, source = tmp_path / database_name, tmp_path / "source.json"
    doc = {
        "schema_version": 1, "package_type": "Category", "package_id": "generated-unique-mixed-campaign",
        "source_version": 1, "provenance": {"purpose": "Generated tests only; no historical tournament data"},
        "explicit_scope": [CAMPAIGN_SCOPE], "entities": list(reversed(entities)),
    }
    source.write_text(json.dumps(doc, sort_keys=True), encoding="utf-8")
    args = (
        "create", path, "--name", setup.name, "--world", "official_fax_world",
        "--players", setup.population, "--seed", setup.seed, "--year", setup.year,
        "--weeks", setup.width, "--offset", setup.offset, "--seasons", setup.seasons,
        "--edition-package", source,
    )
    preview = cli(*args)
    assert preview["preview_only"] and not any(tmp_path.glob(f"{database_name}*"))
    admitted = preview["edition_package"]
    assert admitted["schema_version"] == "native_qmain_mixed_campaign_source.v1"
    assert [g["review_week"]["week"] for g in admitted["groups"]] == [w - 2 for w in Q_WEEKS]
    assert [tuple(e["edition_id"] for e in g["editions"]) for g in admitted["groups"]] == list(GROUPS)
    saved = cli(*args, "--confirm", preview["preview_fingerprint"])
    assert saved == {**preview, "preview_only": False, "root": saved["root"]}
    return NativeCareer(path, saved)


def _approve(tour, q_week, pair, at_review):
    active = {p["player_id"] for p in at_review["players"] if p["age"] <= 41}
    entrants = [p for p in published_professionals(at_review) if p in active][:14]
    assert len(entrants) == 14
    fields = {pair[0]: entrants[:7], pair[1]: entrants[7:]}
    for eid, schema in zip(pair, (ADOPTION, CROSS_ADOPTION), strict=True):
        tour.step("create-edition", f"approve-{eid}", data={
            "schema_version": schema, "edition_id": eid, "player_ids": fields[eid],
        })
        tour.save()
    ready = _advance_to(tour, 0, q_week)
    public = ready["state"]["transitions"][-2]["public_event"] if len(ready["state"]["transitions"]) >= 2 else None
    if public is not None:
        assert set(pair) == set(public.get("announced_edition_ids", []))
    return fields


def _play(tour, q_week, pair, fields):
    ordinary, cross = pair
    ids = {eid: [] for eid in pair}
    q_final = {}
    main_players = {}
    for week, rounds in (
        (q_week, [{ordinary: 2, cross: 2}, {ordinary: 1, cross: 1}, {ordinary: 2}, {ordinary: 1}]),
        (q_week + 1, [{cross: 2}, {cross: 1}]),
    ):
        for index, counts in enumerate(rounds, 1):
            rows, expected = _round(tour, week=week, number=index, counts=counts, individually=False)
            assert expected
            for eid in counts:
                selected = [r for r in rows if r["edition_id"] == eid]
                ids[eid].extend(r["match_id"] for r in selected)
                if (week, index) == (q_week, 2):
                    q_final[eid] = selected[0]["match_id"]
                if (week, index) == ((q_week, 3) if eid == ordinary else (q_week + 1, 1)):
                    main_players[eid] = players_in(selected)
        completed = tour.save()
        eid = ordinary if week == q_week else cross
        assert set(fields[eid]) >= main_players[eid]
        records = {r["match_id"]: r for r in completed["edition_evidence"][eid]["matches"]}
        assert set(records) == set(ids[eid]) and len(records) == 6
        assert all(r["rally_count"] for r in records.values())
        assert records[q_final[eid]]["winner_player_id"] in main_players[eid]
        tour.step("confirm-result", f"confirm-{eid}", edition_id=eid)
        confirmed = tour.save()
        assert eid not in {source for _, source in _points(confirmed)}
        if week == q_week:
            opened = _advance_to(tour, 0, q_week + 1)
            assert ordinary in {source for _, source in _points(opened)}
            assert cross not in {source for _, source in _points(opened)}
            assert opened["edition_evidence"][ordinary] == completed["edition_evidence"][ordinary]
    return ids


@pytest.mark.smoke
def test_three_mixed_pairs_cross_w52_and_expire_only_the_dated_early_awards(tmp_path):
    career = _create(tmp_path)
    match_ids = []
    with career.serve() as tour:
        field_by_edition = {}
        for q_week, pair in zip(Q_WEEKS, GROUPS, strict=True):
            fields = _approve(tour, q_week, pair, _advance_to(tour, 0, q_week - 2))
            field_by_edition.update(fields)
            ids = _play(tour, q_week, pair, fields)
            match_ids.extend(mid for edition in pair for mid in ids[edition])
        # The third cross-week Main terminates at W52; its points must
        # first appear in the actual S2 W1 Season Transition.
        start_s2 = _advance_to(tour, 1, 1)
        cutoff = _points(start_s2)
        assert start_s2["saved_completed_seasons"] == [0]
        assert set(cutoff) == {(pid, eid) for eid, field in field_by_edition.items() for pid in field}
        terminal = [r for (_, eid), r in cutoff.items() if eid == GROUPS[-1][1]]
        assert len(terminal) == 7
        assert {(r["completed_week"]["season_index"], r["completed_week"]["week"]) for r in terminal} == {(0, 52)}
        assert {(r["first_publication_week"]["season_index"], r["first_publication_week"]["week"])
                for r in terminal} == {(1, 1)}
        assert all(r["validity_weeks"] == 52 for r in terminal)
    with career.serve() as tour:
        cold = tour.view()
        assert cold["saved_head_revision_id"] == start_s2["saved_head_revision_id"]
        same_sporting_state(cold, start_s2)
        at_w5 = _advance_to(tour, 1, 5)
        assert set(_points(at_w5)) == {key for key in cutoff if key[1] != GROUPS[0][0]}
        expired = _advance_to(tour, 1, 6)
        assert set(_points(expired)) == {key for key in cutoff if key[1] not in GROUPS[0]}
        assert expired["edition_evidence"] == start_s2["edition_evidence"]
        assert {k: len(v["matches"]) for k, v in expired["edition_evidence"].items()} == {
            eid: 6 for pair in GROUPS for eid in pair
        }
        assert tour.lineage()["native_root_revision_id"] == career.root

    audit = career.audit()
    assert audit["anchor"] == "not-used" and audit["steps"] == 87
    assert audit["head"] == expired["saved_head_revision_id"]
    assert len(match_ids) == 36 and len(complete_match_hashes(career, audit["head"], match_ids)) == 36

    child = "generated-mixed-campaign-recover-s2"
    career.fork(branch=child, revision="mixed-campaign-recovery-fork")
    with career.serve(branch=child) as tour:
        restored = tour.restore(start_s2["saved_head_revision_id"])["saved_revision"]["revision_id"]
        reopened = tour.view()
        same_sporting_state(reopened, start_s2)
        assert reopened["saved_completed_seasons"] == [0]
    with career.serve() as tour:
        same_sporting_state(tour.view(), expired)
        assert tour.view()["saved_head_revision_id"] == audit["head"]
        tour.revision(restored, expected=409)
    child_audit = career.audit(branch=child)
    assert child_audit["head"] == restored and child_audit["anchor"] == "not-used"
    assert child_audit["steps"] == 87
