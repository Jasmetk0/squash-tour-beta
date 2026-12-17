"""Opt-in development RNG with real signed automatic Entry and no field selection."""

import pytest

from beta_engine.domain.players.calendar_sporting_week import DEVELOPMENT_RNG_V2
from tests.api.test_gen2_native_auto_entry import EDITION, auto, create_auto
from tests.api.test_gen2_semantic_rng import _serve
from tests.support.gen2_native_qmain import players_in
from tests.support.gen2_reviewed_campaign import advance_to
from tools.gen2_controlled_bench.paired_semantic_rng import (
    ObservedTour,
    digest,
    sqlite_digest,
    week_sample,
    without,
)
from tools.gen2_controlled_bench.paired_semantic_saved_results import values

# These values identify authenticated evidence objects and refer to their
# enclosing slot. Keep sport-affecting priority, policy and the fingerprints
# of the full underlying AI choices/perceptions, including non-applicants.
_VALIDATION_LINKS = ("validation_id", "application_id", "source_slot_fingerprint", "provenance")
_SLOT_LINKS = ("source_active_players_fingerprint", "validation_context_fingerprint")


def entry_projection(entry):
    slot = entry["resolution"]["slot"]
    decisions = slot["decisions"]
    rows = entry["resolution"]["validations"]
    assert entry["application_count"] == len(rows) == len(decisions)
    assert rows and entry["considered_count"] >= len(rows)
    assert all(r["outcome"] == "valid" for r in rows)
    # This still checks the exact recorded self-perception and decision hash
    # for every choice, not only the participants accepted into the draw.
    assert slot["source_entry_batch_fingerprint"] == entry["decisions_fingerprint"]
    return {
        "entry": without(entry, ("ranking", "resolution")),
        "slot": without(slot, _SLOT_LINKS),
        "validations": sorted((without(r, _VALIDATION_LINKS) for r in rows), key=lambda r: r["player_id"]),
    }


def run_auto(career, monkeypatch, band, main_entrants, *, reverse=False):
    with _serve(career, monkeypatch, band) as (tour, runtime):
        assert runtime.state.policies[0].development.policy_id == DEVELOPMENT_RNG_V2
        observer = ObservedTour(tour, runtime)
        observer.record(tour.view())

        def stage(week, name):
            advance_to(observer, 0, week)
            result = tour.execute(auto(tour, name))
            observer.save()
            return result

        stage(1, "announce")
        public = advance_to(observer, 0, 2)
        assert public["state"]["transitions"][-1]["public_event"]["announced_edition_ids"] == [EDITION]
        main = stage(4, "main")["entry"]
        qualification = stage(5, "qualification")["entry"]
        assert main["ranking"] == qualification["ranking"]
        draw = stage(6, "draw")
        assert draw["entry"]["ranking"] == main["ranking"]
        assert draw["entry"]["outcome"] == "drawn"
        field = draw["approved_field"]
        all_candidates = {
            v["player_id"] for e in (main, qualification) for v in e["resolution"]["validations"]
        }
        assert set(field["direct_main_player_ids"] + field["qualification_player_ids"]) <= all_candidates
        advance_to(observer, 0, 7)
        q_final_slot = 2 if main_entrants == 4 else 1
        full_matches, anchors, split_slots = {}, {}, 0
        for slot in range(1, 5):
            if slot == q_final_slot + 1:
                main_open = players_in(tour.view()["next_slot"]["matches"])
            visible = [m["match_id"] for m in tour.view()["next_slot"]["matches"]]
            if reverse and len(visible) > 1:
                split_slots += 1
                ids = []
                for number, match_id in enumerate(reversed(visible), 1):
                    played = tour.step(
                        "next-match", f"rng-auto-play-{slot}-{number}", data={"match_id": match_id},
                    )
                    assert played["match_ids"] == [match_id]
                    ids.extend(played["match_ids"])
                assert ids == visible[::-1]
            else:
                ids = tour.step("next-slot", f"rng-auto-play-{slot}")["match_ids"]
                assert ids == visible
            needed = set(ids)
            for event in reversed(runtime.cp.events):
                for record in getattr(event, "accepted", ()):
                    if record.match_id in needed:
                        full_matches[record.match_id] = values(record)
                        anchors[record.match_id] = record.log_anchor_hash
                        needed.remove(record.match_id)
                if not needed:
                    break
            assert not needed
            if slot == q_final_slot:
                qualifiers = {full_matches[mid]["winner"] for mid in ids}
            observer.save()
        assert len(qualifiers) == (1 if main_entrants == 4 else 2)
        assert set(field["direct_main_player_ids"]) | qualifiers == main_open
        observer.step("confirm-result", "rng-confirm-auto", edition_id=EDITION)
        observer.save()
        published = advance_to(observer, 0, 8)
        row = published["edition_evidence"][EDITION]
        assert len(row["matches"]) == len(full_matches) == (6 if main_entrants == 4 else 9)
        assert all(m["rally_count"] > 0 for m in row["matches"])
        awardees = [
            p["player_id"] for p in published["state"]["rankings"][-1]["rows"]
            if any(r["edition_id"] == EDITION for r in p["counted_results"])
        ]
        assert len(awardees) == len(row["results"]) == (7 if main_entrants == 4 else 10)
        saved = week_sample(runtime, published)
        # Compare actual sporting inputs, score and every rally, plus the
        # cross-checked season/ranking projection with provenance omitted.
        sport = {
            "main": entry_projection(main),
            "qualification": entry_projection(qualification),
            "field": field,
            "qualifiers": sorted(qualifiers),
            "matches": full_matches,
            "weeks": [without(w, ("saved_revision", "checkpoint", "rank_source")) for w in observer.weeks.values()],
        }

    with _serve(career, monkeypatch, band + 100) as (tour, runtime):
        assert week_sample(runtime, tour.view()) == saved
    physical = sqlite_digest(career.database)
    audit = career.audit()
    assert audit["head"] == saved["saved_revision"]
    assert sqlite_digest(career.database) == physical
    return sport, saved, main["ranking"], anchors, audit, physical, split_slots


@pytest.mark.smoke
@pytest.mark.parametrize("main_entrants", (4, 8))
def test_parallel_save_identity_does_not_change_automatic_entry(tmp_path, monkeypatch, main_entrants):
    careers = []
    for arm in ("a", "b"):
        home = tmp_path / arm
        home.mkdir()
        careers.append(create_auto(home, main_entrants=main_entrants, development_rng=True))
    assert careers[0].opening == careers[1].opening
    a, b = [run_auto(c, monkeypatch, i, main_entrants)
            for c, i in zip(careers, (1000, 2000), strict=True)]
    for group in a[0]:
        assert a[0][group] == b[0][group], group
    assert a[1]["saved_revision"] != b[1]["saved_revision"]
    assert a[1]["checkpoint"] != b[1]["checkpoint"]
    assert a[1]["rank_source"] != b[1]["rank_source"]
    assert set(a[3]) == set(b[3])
    assert all(a[3][mid] != b[3][mid] for mid in a[3])
    assert a[4]["revisions"] == b[4]["revisions"]
    assert a[4]["steps"] == b[4]["steps"]
    assert a[5] != b[5]
    print(
        f"Main={main_entrants} matches={len(a[0]['matches'])} "
        f"rallies={sum(m['rallies'] for m in a[0]['matches'].values())} "
        f"Main/Qualification applications={a[0]['main']['entry']['application_count']}/"
        f"{a[0]['qualification']['entry']['application_count']} "
        f"Main-close ranking provenance differs={a[2] != b[2]} "
        f"sport_sha256={digest(a[0])} exact audits={a[4]},{b[4]}"
    )

    if main_entrants == 8:
        home = tmp_path / "reverse"
        home.mkdir()
        reversed_career = create_auto(home, main_entrants=main_entrants, development_rng=True)
        assert reversed_career.opening == careers[0].opening
        c = run_auto(reversed_career, monkeypatch, 3000, main_entrants, reverse=True)
        for group in a[0]:
            assert a[0][group] == c[0][group], group
        assert c[6] > 0 and c[4]["steps"] > a[4]["steps"]
        assert c[4]["revisions"] == a[4]["revisions"]
        assert c[1]["saved_revision"] not in (a[1]["saved_revision"], b[1]["saved_revision"])
        assert c[5] not in (a[5], b[5])
        print(f"Main=8 reverse single-match commands in {c[6]} slots; exact audit={c[4]}")
