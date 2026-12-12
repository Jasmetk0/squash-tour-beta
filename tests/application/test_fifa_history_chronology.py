"""FIFA Earth histories: provenance must survive a real, scoped Run import."""
from __future__ import annotations

import hashlib
import json
import re
from itertools import count
from pathlib import Path

import pytest

from beta_engine.application.earth_package_builder import load_earth_research_bundle
from beta_engine.application.run_container_creation_service import RunContainerCreationService
from beta_engine.application.run_package_service import RunPackageService
from beta_engine.application.run_working_draft_service import RunWorkingDraftService
from beta_engine.application.world_package_registry_service import WorldPackageRegistryService
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.domain.countries.rating_history import GAME_ATTRIBUTE_NAMES
from beta_engine.infrastructure.db import (
    DatabaseSettings,
    SimulationPersistenceRepository,
    create_session_factory,
    create_sqlite_engine,
)
from beta_engine.application.earth_realism_audit import audit_earth_world
from scripts.audit_fifa_history import _flat_spans, citation_timing, flat_review, jump_review
from scripts.materialize_fifa_africa_asia_surveys import (
    FOUNDING_CLAIMS,
    _check_input as check_africa_asia,
    build_histories as build_africa_asia,
    research_code,
)
from scripts.materialize_fifa_africa_endpoints import (
    CODES as AFRICA_ENDPOINTS,
    _check_input as check_african_input,
    _definition as african_definition,
    build_histories as build_african_endpoints,
)
from scripts.materialize_fifa_arg_mex_aus_nzl import (
    ASFA, GRANTS, YOUTH, build_histories as build_four,
)
from scripts.materialize_fifa_arg_mex_aus_nzl import _check_input as check_four_input
from scripts.materialize_fifa_batch3_histories import build_histories
from scripts.materialize_fifa_earth_prototype import materialise
from scripts.materialize_fifa_east_asia import (
    CODES as EAST_ASIA,
    _check_input as check_east_asia,
    _definition as east_asia_definition,
    build_histories as build_east_asia,
)
from scripts.materialize_fifa_ecuador import _check_input as check_ecuador_input
from scripts.materialize_fifa_ecuador import build_history as build_ecuador
from scripts.materialize_fifa_emirates import _check_input as check_emirates_input
from scripts.materialize_fifa_emirates import build_history as build_emirates
from scripts.materialize_fifa_endpoints import (
    CODES as ENDPOINTS,
    _check_input as check_endpoint_input,
    build_histories as build_endpoints,
)
from scripts.materialize_fifa_europe_surveys import (
    TRANSITION,
    UPL_EVENTS,
    _check_association_input as check_association,
    _inputs,
    build_histories as build_europe,
)
from scripts.materialize_fifa_jump_review import (
    CODES as REVIEWED_STEPS,
    _validate_event as validate_step,
    build_histories as build_steps,
)
from scripts.materialize_fifa_pacific_histories import _check_input, research_files
from scripts.materialize_fifa_qatar import _check_input as check_qatar_input
from scripts.materialize_fifa_qatar import build_history as build_qatar
from scripts.materialize_fifa_timor_leste import (
    ADMISSION, CONFIRMATION, DEBUT, FOUNDATION, PRIOR as TLS_PRIOR,
    _validate_event as validate_tls_event,
    build_history as build_tls,
)
from scripts.migrate_fifa_survey_dates import BIG_COUNT, PRO_REPORT, migrate_history

pytestmark = pytest.mark.pr_critical
PROTOTYPE = ("FRO", "IND", "JPN", "MAR", "SEN", "USA", "ZAF")
EUROPE = ("AUT", "BEL", "CHE", "DNK", "ITA", "NLD", "PRT", "SWE")
PACIFIC = ("ASM", "NCL", "PYF")
OCEANIA = ("COK", "FJI", "PNG", "SLB")
ISLANDS = ("TON", "VUT", "WSM")
FOUR = ("ARG", "AUS", "MEX", "NZL")
AFRICA_ASIA = ("AGO", "BGD", "CIV", "CMR", "DZA", "ETH", "IRN", "IRQ", "JOR", "LBY", "TUN")
ASSOCIATIONS = ("EST", "FIN", "HRV", "LTU", "LVA", "NOR", "POL", "ROU", "SVN", "UKR")
REPORT_COHORT = (
    "ABW", "AFG", "AIA", "ALB", "ARE", "ARM", "ATG", "AZE", "BDI", "BEN", "BFA", "BGR",
    "BHR", "BHS", "BIH", "BLR", "BLZ", "BMU", "BOL", "BRA", "BRB", "BRN", "BTN", "BWA",
    "CAN", "CHL", "CHN", "COL", "COM", "CPV", "CRI", "CUB", "CYM", "CYP", "CZE", "DEU",
    "DJI", "DMA", "DOM", "EGY", "ERI", "ESP", "FRA", "GAB", "GEO", "GHA", "GIN", "GMB",
    "GNB", "GNQ", "GRC", "GRD", "GTM", "GUY", "HND", "HTI", "HUN", "IRL", "ISL", "ISR",
    "JAM", "KAZ", "KEN", "KGZ", "KHM", "KNA", "KOR", "KWT", "LAO", "LBN", "LBR", "LCA",
    "LKA", "LSO", "LUX", "MDA", "MDG", "MDV", "MKD", "MLI", "MLT", "MMR", "MNG", "MOZ",
    "MRT", "MUS", "MWI", "MYS", "NAM", "NER", "NGA", "NIC", "NPL", "OMN", "PAN", "PER",
    "PRI", "PRY", "PSE", "QAT", "RWA", "SAU", "SLE", "SLV", "SMR", "SRB", "STP", "SUR",
    "SVK", "SWZ", "SYC", "SYR", "TCA", "TCD", "TGO", "THA", "TJK", "TKM", "TTO", "TUR",
    "TZA", "UGA", "URY", "UZB", "VCT", "VEN", "VGB", "VIR", "VNM", "YEM", "ZMB", "ZWE",
)
CODES = tuple(sorted(
    PROTOTYPE + EUROPE + PACIFIC + OCEANIA + ISLANDS + ("ECU",) + FOUR + AFRICA_ASIA + ASSOCIATIONS
    + REPORT_COHORT + ENDPOINTS + AFRICA_ENDPOINTS + EAST_ASIA + ("TLS",) + REVIEWED_STEPS
))


def _repository(url: str) -> SimulationPersistenceRepository:
    engine = create_sqlite_engine(DatabaseSettings(url=url))
    repository = SimulationPersistenceRepository(
        engine=engine, session_factory=create_session_factory(engine)
    )
    repository.bootstrap_schema()
    return repository


def test_fifa_history_selection_survives_sqlite_save_and_reopen(tmp_path):
    url = f"sqlite:///{tmp_path / 'fifa.db'}"
    repository = _repository(url)
    sequence = count(1)

    def allocate(kind: str) -> str:
        return f"fifa-{kind}-{next(sequence)}"

    created = RunContainerCreationService(repository, allocate).create_empty_run(
        display_name="FIFA Earth chronology"
    )
    target = {"run_id": created.run_id, "branch_id": created.viewer_branch_id}
    adapter = WorldPackageRunAdapter(WorldPackageRegistryService())
    document = adapter.build_document("fifa_earth")
    service = RunPackageService(repository)
    preview = service.preview(**target, document=document)
    applied = service.confirm(
        **target,
        document=document,
        command_id="apply-fifa-histories",
        selected_entities=tuple(f"fifa_earth/{code}" for code in CODES),
        expected_head_revision_id=preview.saved_head_revision_id,
        expected_draft_version=preview.draft_version,
        expected_state_fingerprint=preview.current_state_fingerprint,
        expected_preview_fingerprint=preview.preview_fingerprint,
    )
    saved = RunWorkingDraftService(repository, allocate).save(
        **target, expected_draft_version=applied.draft_version
    )
    reopened = RunPackageService(_repository(url)).get(**target)
    assert reopened is not None
    assert reopened.fingerprint == applied.state.fingerprint
    assert saved.saved_revision.payload["content"]["run_package_state"]["fingerprint"] == (
        reopened.fingerprint
    )
    projection = adapter.project_countries(reopened, package_id="fifa_earth")
    histories = {country.code: country.rating_history for country in projection.countries}
    assert sorted(histories) == list(CODES)
    fingerprint = document.source_fingerprint
    assert all(
        item.source_package_fingerprint == fingerprint
        for item in projection.provenance
    )
    assert histories["SEN"].years[1955].ratings["elite_support"].observation_ids == [
        "fifa-batch2-history-priors-v1#sen-baseline"
    ]
    assert histories["JPN"].years[1993].ratings["squash_popularity"].confidence == "low"

    usa = histories["USA"].years
    end = "fifa-structural-ussoccer-timeline-v1#usa-nasl-cessation-1985"
    assert end not in usa[1984].ratings["competition_quality"].observation_ids
    assert end in usa[1985].ratings["competition_quality"].observation_ids
    assert usa[1984].ratings["competition_quality"].anchor_years == [1984]
    assert usa[1984].ratings["competition_quality"].value == 3.4
    assert histories["FRO"].years[1985].ratings["squash_access"].confidence == "low"
    readmission = "fifa-structural-caf-south-africa-v1#zaf-readmission-1992"
    assert readmission not in histories["ZAF"].years[1991].ratings["elite_support"].observation_ids
    assert readmission in histories["ZAF"].years[1992].ratings["elite_support"].observation_ids

    # Independently regenerate all 3,024 numeric inputs from the original anchor values.
    anchors = json.loads(
        Path("config/earth_research/fifa_earth_prototype_anchors_v2.json").read_text(
            encoding="utf-8"
        )
    )
    prototype = materialise(anchors, earth_country_codes=set(anchors["countries"]))
    for code in PROTOTYPE:
        history = histories[code]
        expected = prototype["countries"][code]["years"]
        assert set(history.years) == set(expected) == set(range(1955, 2027))
        for year, entry in history.years.items():
            for name, rating in entry.ratings.items():
                reference = expected[year]["ratings"][name]
                assert rating.value == reference["value"]
                assert rating.anchor_years == reference["anchor_years"]

    _check_survey_histories(histories)
    _check_association_histories(histories)
    _check_pacific(histories)
    _check_emirates(histories["ARE"])
    _check_qatar(histories["QAT"])
    _check_oceania(histories)
    _check_islands(histories)
    _check_ecuador(histories["ECU"])
    _check_four(histories)
    _check_africa_asia(histories)
    _check_report_cohort(histories)
    _check_endpoints(histories)
    _check_african_endpoints(histories)
    _check_east_asia(histories)
    _check_tls(histories["TLS"])
    _check_reviewed_steps(histories)


def _check_east_asia(histories):
    numeric = hashlib.sha256()
    citations = hashlib.sha256()
    only_prior = 0
    for code in EAST_ASIA:
        history = histories[code]
        for year in range(1955, 2027):
            entry = history.years[year]
            for name in GAME_ATTRIBUTE_NAMES:
                rating = entry.ratings[name]
                row = [
                    code, year, entry.historical_entity, entry.territory_mapping_note,
                    name, round(rating.value * 10), rating.anchor_years, rating.method,
                    rating.confidence, rating.calibration_model_id,
                ]
                numeric.update((json.dumps(row, separators=(",", ":")) + "\n").encode())
                refs = [code, year, name, rating.source_ids, rating.observation_ids]
                citations.update((json.dumps(refs, separators=(",", ":")) + "\n").encode())
                only_prior += rating.observation_ids[0].endswith("-early-baseline")
                assert len(rating.anchor_years) == 1 and rating.anchor_years[0] <= year
                assert rating.confidence == "low"
                assert (BIG_COUNT in rating.source_ids) == (
                    year >= 2007 and name in {"squash_popularity", "squash_access", "development_quality"}
                )
                assert (PRO_REPORT in rating.source_ids) == (
                    code == "HKG" and year >= 2024 and name in {"competition_quality", "elite_support"}
                )
                assert ("fifa-audit-afc-grassroots-2024" in rating.source_ids) == (
                    year == 2025 and name == "development_quality"
                )
        for name, result in history.resolve_effective(2027).items():
            assert result.kind == "fallback" and result.source_years == (2026,)
            assert result.value == history.years[2026].ratings[name].value
    # The first hash was taken from the unchanged parent 8c066791.
    assert numeric.hexdigest() == "c79bf1859ab3d7b789aa40356a42b41d42b77b8c05d04f5b8189f8ce138c48af"
    assert citations.hexdigest() == "547e8bc42998125af1417100089db171e9410e3bc567571db632cab046692221"
    assert only_prior == 1085


def test_east_asia_rebuild_and_publication_bounds():
    root = Path("config/earth_research")
    bundle = load_earth_research_bundle(root / "fifa_earth.json")
    rebuilt = build_east_asia(bundle)
    assert set(rebuilt) == set(EAST_ASIA)
    _check_east_asia(rebuilt)
    for code, history in rebuilt.items():
        assert history == bundle.research.countries[code]
        payload = json.dumps(history.model_dump(mode="json"), ensure_ascii=False, indent=2)
        assert (root / f"countries/fifa_earth/{code}.json").read_bytes() == (payload + "\n").encode()
        for year, entry in history.years.items():
            for rating in entry.ratings.values():
                for ref in rating.observation_ids:
                    assert citation_timing(bundle.observations[ref], year) in {"report_by_year", "project_prior"}
    rows = json.loads((root / "observations/fifa_professional_2023.json").read_text(encoding="utf-8"))
    assert {
        row["pdf_page"]: (row["association"], row["professional_players"], row["professional_clubs"])
        for row in rows["observations"] if row["pdf_page"] in {26, 28, 41}
    } == {
        26: ("CHINESE TAIPEI", None, None), 28: ("HONG KONG", 288, 11),
        41: ("MACAU", None, None),
    }
    player = bundle.observations["fifa-professional-2023-players-v2#hong-kong-p28"]
    for change in ({"source_page": 26}, {"numeric_value": None}, {"observation_year": 2024}):
        with pytest.raises(ValueError):
            check_east_asia("HKG", "elite_support", player.model_copy(update=change), {
                player.observation_id: "HKG",
            })
    registered = bundle.observations["fifa-big-count-2006-registered-v2#chinese-taipei"]
    for code, resolved in (("TWN", "CHN"), ("MAC", "MAC"), ("TWN", None)):
        with pytest.raises(ValueError):
            check_east_asia(code, "squash_access", registered, {registered.observation_id: resolved})
    for key, event, report in (
        ("fifa-macau-history-v1#mac-fifa-afc-1978", 1978, 2020),
        ("fifa-review-bounds-hkg-league-2021-v1#hkg-league", 2014, 2021),
        ("fifa-review-bounds-afc-grassroots-2024-v1#twn-youth", 2024, 2025),
    ):
        obs = bundle.observations[key]
        assert obs.observation_year == event
        assert citation_timing(obs, report - 1) == "later_report"
        assert citation_timing(obs, report) == "report_by_year"
    model = json.loads(json.dumps(bundle.calibration_models["fifa-earth-mac-reviewed-structure.v1"]))
    rule = model["annual_evidence"]["ratings"]["development_quality"]
    rule["cited_through"]["fifa-review-bounds-afc-grassroots-2024-v1#mac-youth"] = 2026
    with pytest.raises(ValueError, match="duration"):
        east_asia_definition("MAC", model, bundle.research.data_cutoff.isoformat())


def test_flat_publication_review_deduplicates_sources_and_keeps_mixed_years():
    from types import SimpleNamespace as Record

    def event(source, key):
        return Record(source_id=source, measurement_type="structural_event", observation_year=1960,
                      observation_id=key)

    obs = {"a": event("unknown", "a"), "b": event("unknown", "b"),
           "c": event("fifa-audit-hkg-reform-2011", "c")}
    years = {
        year: Record(ratings={"x": Record(
            value=4.5, observation_ids=refs, anchor_years=[2010],
        )}) for year, refs in ((2010, ["a", "b"]), (2011, ["b", "c"]))
    }
    bundle = Record(observations=obs, research=Record(countries={"HKG": Record(years=years)}))
    flag = dict(country="HKG", attribute="x", start_year=2010, end_year=2011, length=2, value=4.5)
    result = flat_review(bundle, [flag], minimum=2)
    assert result["publication_review"] == [{"country": "HKG", "source_id": "unknown", "ratings": 2}]
    assert result["ratings_with_event_but_no_report"] == result["ratings_with_report"] == 1
    assert result["ratings_with_prior_only"] == 0


def _check_reviewed_steps(histories):
    # The 8f46ece9 series with 78 medium-to-low corrections in ARE and ASM.
    # Pin all seven series and the two revised evidence lists separately.
    revised = hashlib.sha256()
    numbers = hashlib.sha256()
    citations = hashlib.sha256()
    for code in REVIEWED_STEPS + ("TLS", "ARE", "ASM"):
        for year in range(1955, 2027):
            entry = histories[code].years[year]
            for name in GAME_ATTRIBUTE_NAMES:
                r = entry.ratings[name]
                row = [
                    code, year, entry.historical_entity, name, round(r.value * 10),
                    r.anchor_years, r.method, r.confidence, r.calibration_model_id,
                ]
                numbers.update((json.dumps(row, separators=(",", ":")) + "\n").encode())
                if code in {"ARE", "ASM"}:
                    part = [code, year, name, r.confidence, r.source_ids, r.observation_ids]
                    revised.update((json.dumps(part, separators=(",", ":")) + "\n").encode())
                if code in REVIEWED_STEPS:
                    links = [code, year, name, r.source_ids, r.observation_ids]
                    citations.update((json.dumps(links, separators=(",", ":")) + "\n").encode())
    assert numbers.hexdigest() == "8648a9db0f2869e0ff1ee9148f341e455086a94d579b67ecafe00a2834f53632"
    assert revised.hexdigest() == "9c257a10ae666accbdc86ccb7438f3e387732a45fba6e72ad6b3591f77d5001e"
    assert citations.hexdigest() == "4d0c99fc40f478ba1378aaedb4a4ad6d3c64b07b53d36ed80306680e7b57ff83"


def test_flat_intervals_split_at_gaps_and_keep_all_qualifying_spans():
    from types import SimpleNamespace

    readings = {1: 2, 2: 2, 3: 1, 4: 2, 5: 2, 7: 2, 8: 2, 9: 2}
    years = {
        year: SimpleNamespace(ratings={"x": SimpleNamespace(value=value)})
        for year, value in reversed(list(readings.items()))
    }
    assert list(_flat_spans(years, "x", 2)) == [
        {"start_year": 1, "end_year": 2, "length": 2, "value": 2},
        {"start_year": 4, "end_year": 5, "length": 2, "value": 2},
        {"start_year": 7, "end_year": 9, "length": 3, "value": 2},
    ]


def test_jump_review_exposes_the_basis_of_all_large_changes():
    root = Path("config/earth_research")
    bundle = load_earth_research_bundle(root / "fifa_earth.json")
    histories = bundle.research.countries
    _check_reviewed_steps(histories)
    audit = audit_earth_world(world_id="fifa_earth", countries=histories)
    flat = flat_review(bundle, audit["long_flat_runs"])
    assert flat["minimum_years"] == 12
    assert flat["pair_count"] == audit["long_flat_run_count"] == 620
    intervals = flat["intervals"]
    assert flat["pairs_by_anchor_basis"] == {
        "single_anchor": 306, "equal_anchor_levels": 43, "different_anchor_levels": 271,
    }
    assert sum(flat["intervals_by_anchor_basis"].values()) == flat["interval_count"] == len(intervals)
    assert sum(flat["ratings_by_anchor_basis"].values()) == flat["ratings_in_intervals"]
    assert sum(row["length"] for row in intervals) == flat["ratings_in_intervals"]
    selected = [row for row in intervals if row["selected_by_screen"]]
    assert len({(row["country"], row["attribute"]) for row in selected}) == len(selected) == 620
    assert all(0 <= row["prior_only_years"] + row["years_with_report"] <= row["length"] for row in intervals)
    local = [row for row in intervals if row["country"] in AFRICA_ENDPOINTS]
    assert len(local) == 35 and sum(row["selected_by_screen"] for row in local) == 12
    assert sum(row["length"] for row in local) == 497
    assert max(row["length"] for row in local) == 29
    assert all(row["basis"] == "different_anchor_levels" for row in local)
    east = [row for row in intervals if row["country"] in EAST_ASIA]
    assert sum(row["length"] for row in east) == 1224
    assert sum(row["years_with_report"] for row in east) == 197
    assert sum(row["prior_only_years"] for row in east) == 1027
    assert all(not row["ratings_by_source_without_report_year"] for row in east)
    assert flat["ratings_in_intervals"] == 29104
    assert flat["ratings_with_report"] == sum(row["years_with_report"] for row in intervals)
    assert flat["ratings_with_prior_only"] == sum(row["prior_only_years"] for row in intervals)
    assert flat["ratings_with_event_but_no_report"] == sum(
        row["years_with_event_but_no_report"] for row in intervals
    )
    queue = flat["publication_review"]
    assert len(queue) == flat["country_source_pairs_without_report_year"]
    assert queue == sorted(queue, key=lambda x: (-x["ratings"], x["country"], x["source_id"]))
    assert all(item["country"] not in EAST_ASIA for item in queue)
    review = jump_review(bundle, audit["large_annual_jumps"])
    assert review["by_after_basis"] == {
        "report_bounded": 4, "prior_only": 16,
    }
    assert len(review["changes"]) == audit["large_annual_jump_count"] == 20
    assert {
        (row["country"], row["to_year"], row["attribute"])
        for row in review["changes"] if row["after_basis"] == "report_bounded" and row["new_context"]
    } == {
        ("SGP", 2000, "squash_access"), ("SGP", 2000, "development_quality"),
        ("RUS", 2022, "competition_quality"),
    }
    affected = [row for row in review["changes"] if row["country"] in {"ARE", "ASM"}]
    assert len(affected) == 7
    assert all(row["after_basis"] == "prior_only" and row["confidence"] == "low" for row in affected)

    rebuilt = build_steps(bundle)
    assert set(rebuilt) == set(REVIEWED_STEPS)
    for code, history in rebuilt.items():
        assert history == histories[code]
        payload = json.dumps(history.model_dump(mode="json"), ensure_ascii=False, indent=2)
        assert (root / f"countries/fifa_earth/{code}.json").read_bytes() == (payload + "\n").encode()
        for year, entry in history.years.items():
            for r in entry.ratings.values():
                prior, *events = [bundle.observations[ref] for ref in r.observation_ids]
                assert citation_timing(prior, year) == "project_prior"
                assert all(citation_timing(e, year) == "report_by_year" for e in events)
                assert all(e.earth_country_code == code for e in [prior, *events])

    # The 2021 Russian profile cannot supply the subsequent suspension.
    assert "fifa-russia-football-history-v1#rus-suspended-2022" not in bundle.observations
    ref = "fifa-review-uefa-rus-suspension-2022-v1#rus-suspended-2022"
    event = bundle.observations[ref]
    for changes in (
        {"source_id": "rus-kir-uefa-russia-history"}, {"earth_country_code": "AND"},
        {"observation_year": 2021}, {"numeric_value": 1.0}, {"is_direct_observation": False},
    ):
        with pytest.raises(ValueError, match="invalid event"):
            validate_step("RUS", "competition_quality", event.model_copy(update=changes), None)
    with pytest.raises(ValueError, match="invalid event"):
        validate_step("RUS", "elite_support", event, None)
    for code, dimension, suffix, start, end in (
        ("SGP", "squash_access", "sgp-centres", 2000, 2000),
        ("SGP", "development_quality", "sgp-academy", 2000, 2026),
        ("FSM", "competition_quality", "fsm-games-2003", 2003, 2003),
        ("FSM", "squash_tradition", "fsm-congress", 2006, 2026),
        ("FSM", "elite_support", "fsm-preparation", 2015, 2015),
        ("AND", "development_quality", "and-strategy-2021", 2022, 2024),
        ("RUS", "squash_tradition", "rus-directory-uefa", 2006, 2026),
    ):
        assert [
            y for y, row in sorted(histories[code].years.items())
            if any(k.endswith("#" + suffix) for k in row.ratings[dimension].observation_ids)
        ] == list(range(start, end + 1))


def _check_tls(history):
    # Pin every non-evidence field against the parent at 1a3351a3.
    digest = hashlib.sha256()
    for year in range(1955, 2027):
        entry = history.years[year]
        for name in GAME_ATTRIBUTE_NAMES:
            r = entry.ratings[name]
            row = [
                year, entry.historical_entity, entry.territory_mapping_note, name,
                round(r.value * 10), r.anchor_years, r.method, r.confidence, r.calibration_model_id,
            ]
            digest.update((json.dumps(row, separators=(",", ":")) + "\n").encode())
            expected = [TLS_PRIOR]
            if name == "squash_tradition" and year >= 2005:
                expected.append(ADMISSION)
                if year == 2026:
                    expected.extend([FOUNDATION, CONFIRMATION])
            if name == "competition_quality" and year >= 2020:
                expected.append(DEBUT)
            assert r.observation_ids == expected
    assert digest.hexdigest() == "fd2784eea28e760d0f5f8a84ca223e898cdf73ae009aa9a87ffe60abcfa142b3"


def test_timor_leste_retrospective_reports_and_contemporaneous_admission():
    path = Path("config/earth_research/fifa_earth.json")
    bundle = load_earth_research_bundle(path)
    history = build_tls(bundle)
    assert history == bundle.research.countries["TLS"]
    _check_tls(history)
    payload = json.dumps(history.model_dump(mode="json"), ensure_ascii=False, indent=2)
    assert (path.parent / "countries/fifa_earth/TLS.json").read_bytes() == (payload + "\n").encode()
    for ref, year in ((DEBUT, 2003), (FOUNDATION, 2002), (CONFIRMATION, 2005)):
        event = bundle.observations[ref]
        assert event.observation_year == year
        assert citation_timing(event, year) == "later_report"
    assert citation_timing(bundle.observations[ADMISSION], 2005) == "report_by_year"
    assert "fifa-timor-leste-history-v1#tls-international-debut-2003" not in bundle.observations
    for changes in (
        {"source_id": "tls-som-fifa-timor-leste-history"}, {"earth_country_code": "IDN"},
        {"observation_year": 2020}, {"is_direct_observation": False}, {"numeric_value": 1.0},
    ):
        with pytest.raises(ValueError, match="Invalid Timor-Leste event"):
            validate_tls_event(bundle.observations[DEBUT].model_copy(update=changes))


# All 60 original anchor values in integer tenths at ed26f3a9.
ORIGINAL_ENDPOINTS = {
    "KIR": {
        1955: (20, 18, 17, 15, 15, 19),
        2026: (42, 36, 34, 30, 31, 40),
    },
    "MNP": {
        1955: (15, 14, 13, 12, 12, 14),
        2000: (28, 25, 23, 20, 21, 26),
        2026: (45, 40, 38, 35, 36, 42),
    },
    "PRK": {
        1955: (62, 50, 51, 47, 48, 60),
        2026: (74, 63, 67, 68, 71, 72),
    },
    "TUV": {
        1955: (18, 16, 15, 13, 13, 17),
        1978: (25, 21, 20, 18, 18, 23),
        2026: (40, 35, 33, 29, 30, 38),
    },
}


# Original model values in integer tenths at 5a2ff2d0c, independent of
# the v2 definitions and the decimal materializer.
AFRICAN_ANCHORS = {
    "CAF": {
        1955: (40, 32, 31, 28, 27, 38),
        1961: (48, 38, 36, 32, 32, 45),
        1964: (52, 42, 40, 36, 36, 49),
        1965: (55, 45, 43, 39, 39, 51),
        2026: (60, 52, 50, 45, 47, 56),
    },
    "COG": {
        1955: (48, 38, 37, 34, 32, 46),
        1962: (55, 44, 42, 38, 38, 52),
        1964: (59, 48, 46, 42, 42, 56),
        1966: (62, 51, 49, 45, 45, 59),
        2026: (67, 58, 56, 51, 53, 63),
    },
    "COD": {
        1955: (60, 48, 46, 43, 41, 58),
        1964: (68, 56, 54, 50, 50, 65),
        1997: (70, 59, 57, 53, 53, 67),
        2026: (75, 65, 63, 59, 60, 71),
    },
    "SOM": {
        1955: (52, 40, 39, 36, 34, 50),
        1962: (58, 46, 44, 40, 40, 55),
        1968: (62, 50, 48, 44, 44, 58),
        2026: (65, 54, 52, 48, 49, 60),
    },
}
AFRICAN_EVIDENCE = {
    "CAF": "3a37f1302e3c2209a14966574186a8b47dd6951f40c3b2bfb4b0359665fc2e73",
    "COG": "ebfc5a022538cc97de7ca23e05e32592afbe7f1834d5c2798b2a717c8c7c6d5d",
    "COD": "ecb8112d27284067251f9aa976641fce6d279d3a85ea3ee07664e8032845bac0",
    "SOM": "67410618afd49d61faac1a676e24860c4434fb1b10918936282be2a0f506cace",
}


def _check_african_endpoints(histories):
    total_changes = later_endpoints = survey_ratings = prior_only = 0
    for code, anchors in AFRICAN_ANCHORS.items():
        history = histories[code]
        digest = hashlib.sha256()
        for year in range(1955, 2027):
            entry = history.years[year]
            left = max(y for y in anchors if y <= year)
            right = min(y for y in anchors if y >= year)
            for i, name in enumerate(GAME_ATTRIBUTE_NAMES):
                r = entry.ratings[name]
                assert r.calibration_model_id == f"fifa-earth-{code.lower()}-reviewed-structure.v2"
                assert r.method == "derived_estimate" and r.confidence == "low"
                assert r.anchor_years == ([year] if left == right else [left, right])
                expected = anchors[left][i]
                if left != right:
                    span = right - left
                    delta = (anchors[right][i] - expected) * (year - left)
                    expected += (2 * delta + span) // (2 * span)
                    later_endpoints += 1
                assert r.value == expected / 10
                assert 0 <= expected - anchors[left][i] <= 8
                total_changes += expected != anchors[left][i]
                row = [code, year, entry.historical_entity, name, r.source_ids, r.observation_ids]
                digest.update((json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n").encode())
                big = i < 3 and year >= 2007
                professional = code == "COD" and i in {3, 4} and year >= 2024
                assert (BIG_COUNT in r.source_ids) == big
                assert (PRO_REPORT in r.source_ids) == professional
                survey_ratings += big or professional
                prior_only += len(r.observation_ids) == 1 and r.observation_ids[0].endswith("-early-baseline")
        assert digest.hexdigest() == AFRICAN_EVIDENCE[code]
        for name, result in history.resolve_effective(2027).items():
            assert result.kind == "fallback" and result.source_years == (2026,)
            assert result.value == history.years[2026].ratings[name].value
    assert (total_changes, later_endpoints, survey_ratings, prior_only) == (1467, 1620, 246, 1449)
    assert histories["CAF"].resolve_effective(2000)["elite_support"].value == 4.4
    assert histories["CAF"].years[1976].historical_entity == "Central African Empire"
    assert histories["CAF"].years[1979].historical_entity == "Central African Republic"
    assert histories["COG"].years[1971].historical_entity == "People's Republic of the Congo"
    assert histories["COD"].years[1971].historical_entity == "Zaire"
    assert "Trust Territory" in histories["SOM"].years[1959].historical_entity


def test_african_endpoints_rebuild_and_reject_cross_association_evidence():
    root = Path("config/earth_research")
    bundle = load_earth_research_bundle(root / "fifa_earth.json")
    rebuilt = build_african_endpoints(bundle)
    assert set(rebuilt) == set(AFRICAN_ANCHORS)
    _check_african_endpoints(rebuilt)
    for code, history in rebuilt.items():
        assert history == bundle.research.countries[code]
        payload = json.dumps(history.model_dump(mode="json"), ensure_ascii=False, indent=2)
        assert (root / f"countries/fifa_earth/{code}.json").read_bytes() == (payload + "\n").encode()
        for year, entry in history.years.items():
            for rating in entry.ratings.values():
                for ref in rating.observation_ids:
                    obs = bundle.observations[ref]
                    assert citation_timing(obs, year) in {"report_by_year", "project_prior"}
                    assert obs.earth_country_code in (None, code)

    # Counts missing from the source remain absent, including the other Congo.
    rows = json.loads((root / "observations/fifa_professional_2023.json").read_text(encoding="utf-8"))
    assert {
        row["pdf_page"]: (row["association"], row["professional_players"], row["professional_clubs"])
        for row in rows["observations"] if row["pdf_page"] in {78, 81, 82, 114}
    } == {
        78: ("CENTRAL AFRICAN REPUBLIC", None, None), 81: ("CONGO", None, None),
        82: ("CONGO DR", 800, 5), 114: ("SOMALIA", None, None),
    }
    player = bundle.observations["fifa-professional-2023-players-v2#congo-dr-p82"]
    for change in ({"source_page": 81}, {"numeric_value": None}, {"observation_year": 2024}):
        with pytest.raises(ValueError, match="invalid survey"):
            check_african_input("COD", "elite_support", player.model_copy(update=change), {
                player.observation_id: "COD",
            })
    registered = bundle.observations["fifa-big-count-2006-registered-v2#congo"]
    for code, resolved in (("COG", "COD"), ("COD", "COD")):
        with pytest.raises(ValueError, match="invalid survey"):
            check_african_input(code, "squash_access", registered, {registered.observation_id: resolved})

    banadir = bundle.observations["fifa-review-bounds-som-banadir-2017-v1#som-banadir"]
    assert citation_timing(banadir, 2009) == "later_report"
    assert citation_timing(banadir, 2017) == "report_by_year"
    with pytest.raises(ValueError, match="invalid structural context"):
        check_african_input("SOM", "squash_popularity", banadir, {})
    model = json.loads(json.dumps(bundle.calibration_models["fifa-earth-som-reviewed-structure.v2"]))
    model["annual_evidence"]["ratings"]["squash_access"]["cited_through"][banadir.observation_id] = 2018
    with pytest.raises(ValueError, match="unexpected context"):
        african_definition("SOM", model, bundle.research.data_cutoff.isoformat())


def _check_endpoints(histories):
    changed = 0
    contextual = 0
    for code, anchors in ORIGINAL_ENDPOINTS.items():
        years = histories[code].years
        assert set(years) == set(range(1955, 2027))
        for year in range(1955, 2027):
            left = max(y for y in anchors if y <= year)
            right = min(y for y in anchors if y >= year)
            for i, name in enumerate(GAME_ATTRIBUTE_NAMES):
                r = years[year].ratings[name]
                assert r.calibration_model_id == f"fifa-earth-{code.lower()}-reviewed-structure.v2"
                assert r.confidence == "low" and r.method == "derived_estimate"
                assert r.anchor_years == ([year] if left == right else [left, right])
                expected = anchors[left][i]
                if left != right:
                    # Independent integer calculation, including ties at half a tenth.
                    span = right - left
                    delta = (anchors[right][i] - expected) * (year - left)
                    expected += (2 * delta + span) // (2 * span)
                assert r.value == expected / 10
                changed += expected != anchors[left][i]
                if year > 1955:
                    assert abs(expected - round(years[year - 1].ratings[name].value * 10)) <= 1
                ids = [ref.split("#")[1] for ref in r.observation_ids]
                assert ids
                contextual += not ids[0].endswith("baseline")
                if name in ("squash_popularity", "elite_support"):
                    assert len(ids) == 1 and ids[0].endswith("baseline")
                if code == "TUV" and name == "squash_tradition":
                    assert ("tuv-claim-2006" in ids) == ("tuv-claim-2007" in ids) == (year >= 2009)
                    assert ("tuv-status" in ids) == (year >= 2007)
                if code == "TUV" and name == "squash_access":
                    assert ("tuv-flood" in ids) == (year == 2024)
                if code == "KIR" and name == "development_quality":
                    assert ("kir-clinic" in ids) == (year == 2010)
                    assert ("kir-online" in ids) == (year == 2020)
                if code == "MNP":
                    assert ("mnp-associate" in ids) == (year >= 2021 and name == "squash_tradition")
                    assert ("mnp-first-pitch" in ids) == (year >= 2022 and name == "squash_access")
                if code == "PRK":
                    assert ("prk-founded-1945" in ids) == (year >= 2020 and name == "squash_tradition")
                    assert ("prk-school" in ids) == (year >= 2019 and name == "development_quality")
    assert (changed, contextual) == (1622, 60)
    prk = histories["PRK"]
    assert prk.resolve_effective(2025)["elite_support"].value == 7.1
    for code in ORIGINAL_ENDPOINTS:
        history = histories[code]
        for name, result in history.resolve_effective(2027).items():
            assert result.kind == "fallback" and result.source_years == (2026,)
            assert result.value == history.years[2026].ratings[name].value


def test_endpoint_reconstruction_and_structural_context():
    root = Path("config/earth_research")
    bundle = load_earth_research_bundle(root / "fifa_earth.json")
    rebuilt = build_endpoints(bundle)
    assert set(rebuilt) == set(ORIGINAL_ENDPOINTS)
    _check_endpoints(rebuilt)
    for code, history in rebuilt.items():
        assert history == bundle.research.countries[code]
        payload = json.dumps(history.model_dump(mode="json"), ensure_ascii=False, indent=2)
        assert (root / f"countries/fifa_earth/{code}.json").read_bytes() == (payload + "\n").encode()
        for year, entry in history.years.items():
            for rating in entry.ratings.values():
                for ref in rating.observation_ids:
                    obs = bundle.observations[ref]
                    assert obs.earth_country_code == code
                    assert citation_timing(obs, year) in {"project_prior", "report_by_year"}

    claim = bundle.observations["fifa-endpoints-ofc-tuv-agreement-2009-v1#tuv-claim-2007"]
    assert citation_timing(claim, 2007) == "later_report"
    assert citation_timing(claim, 2009) == "report_by_year"
    for change in (
        {"source_id": "ofc-tuv-congress-2006"}, {"observation_year": 2006},
        {"earth_country_code": "KIR"}, {"numeric_value": 1.0}, {"is_direct_observation": False},
    ):
        with pytest.raises(ValueError, match="invalid structural context"):
            check_endpoint_input("TUV", "squash_tradition", claim.model_copy(update=change), {})
    with pytest.raises(ValueError, match="invalid structural context"):
        check_endpoint_input("TUV", "elite_support", claim, {})


def _check_four(histories):
    # Pin every number, endpoint and retained citation in its original order at 44d9c468.
    digest = hashlib.sha256()
    prior = "fifa-australia-history-prior-v1#aus-backcast"
    for code in FOUR:
        years = histories[code].years
        assert set(years) == set(range(1955, 2027))
        for year, entry in sorted(years.items()):
            assert len(entry.ratings) == 6
            for name, rating in sorted(entry.ratings.items()):
                ids = rating.observation_ids
                assert rating.method == "derived_estimate" and ids
                assert all(int(y) <= year for y in re.findall(r"\b(?:19|20)\d{2}\b", rating.rationale))
                predecessor = code == "AUS" and 1956 <= year and (
                    (name == "squash_tradition" and year <= 1960)
                    or (name == "elite_support" and year <= 1959)
                )
                assert (ASFA in ids) == predecessor
                if prior in ids:
                    assert code == "AUS" and year < 1961 and ids == [prior]
                    assert rating.confidence == "low"
                retained = [key for key in ids if key not in {prior, ASFA}]
                row = [code, year, name, round(rating.value * 10), rating.anchor_years, retained]
                digest.update((json.dumps(row, separators=(",", ":")) + "\n").encode())
                if name in {"squash_popularity", "squash_access"}:
                    assert ("fifa-big-count-2006" in rating.source_ids) == (year >= 2007)
                if name in {"development_quality", "competition_quality", "elite_support"}:
                    assert ("fifa-professional-2023" in rating.source_ids) == (year >= 2024)
    assert digest.hexdigest() == "f1a1284744d242156345c85e7ae275c059a1532aa5e933e76775fee7ed173b44"
    aus = histories["AUS"].years
    assert aus[1955].ratings["squash_tradition"].observation_ids == [prior]
    assert aus[1956].ratings["squash_tradition"].observation_ids == [ASFA]
    for year, event in (
        (1960, "aus-fifa-suspension-disband-1960"),
        (1961, "aus-asf-formation-1961"),
        (1963, "aus-fifa-readmission-1963"),
        (1966, "aus-ofc-founding-1966"),
        (2004, "aus-nsl-end-2004"),
        (2005, "aus-a-league-launch-2005"),
        (2006, "aus-afc-move-2006"),
        (2020, "aus-league-unbundling-2020"),
    ):
        key = "fifa-structural-football-australia-history-v1#" + event
        assert all(key not in rating.observation_ids for rating in aus[year - 1].ratings.values())
        assert any(key in rating.observation_ids for rating in aus[year].ratings.values())
    nzl = histories["NZL"].years
    ofc = "fifa-structural-ofc-new-zealand-history-v1#nzl-ofc-founding-1966"
    for name in ("competition_quality", "squash_tradition"):
        assert ofc not in nzl[1965].ratings[name].observation_ids
        assert ofc in nzl[1966].ratings[name].observation_ids
    for name, key in (("squash_access", YOUTH), ("development_quality", GRANTS)):
        assert key not in nzl[2010].ratings[name].observation_ids
        assert key in nzl[2011].ratings[name].observation_ids


def _check_ecuador(history):
    # Independent of the model's schedule. Pin the pre-change values and endpoints at 3edcae7c.
    digest = hashlib.sha256()
    assert set(history.years) == set(range(1955, 2027))
    prior_only = 0
    for year, entry in sorted(history.years.items()):
        for name, rating in sorted(entry.ratings.items()):
            row = ["ECU", year, name, round(rating.value * 10), rating.anchor_years]
            digest.update((json.dumps(row, separators=(",", ":")) + "\n").encode())
            assert rating.method == "derived_estimate"
            expected = []
            if year >= 2022:
                expected.append("fef-ecuador-statutes-2022")
            if year >= 2007 and name in {"squash_popularity", "squash_access", "development_quality"}:
                expected.append("fifa-big-count-2006")
            if year >= 2024 and name in {"competition_quality", "elite_support"}:
                expected.append("fifa-professional-2023")
            if expected:
                assert rating.source_ids == expected
            else:
                prior_only += 1
                assert rating.source_ids == ["fifa-ecuador-history-prior"]
                assert rating.observation_ids == ["fifa-ecuador-history-prior-v1#ecu-backcast"]
                assert rating.confidence == "low"
    assert prior_only == 357
    assert digest.hexdigest() == "4d1d7ae8b2d6d43f3cbf084f7efa782d05d86fa0e22c14fc964946f28365a5b2"
    assert history.years[1967].ratings["squash_tradition"].anchor_years == [1967]
    assert history.years[1967].ratings["squash_tradition"].value == 7.6
    for year in (2022, 2023):
        assert history.years[year].ratings["competition_quality"].confidence == "low"
    assert history.years[2024].ratings["competition_quality"].confidence == "medium"


def _check_qatar(history):
    # Independent parent pin at 7fe74f5c, excluding changing confidence and evidence.
    digest = hashlib.sha256()
    for year in range(1955, 2027):
        entry = history.years[year]
        for name in GAME_ATTRIBUTE_NAMES:
            rating = entry.ratings[name]
            row = [
                "QAT", year, entry.historical_entity, name, round(rating.value * 10),
                rating.anchor_years, rating.method, rating.calibration_model_id,
            ]
            digest.update((json.dumps(row, separators=(",", ":")) + "\n").encode())
            assert not {"qfa-history", "qfa-strategy-2024"}.intersection(rating.source_ids)
            tradition = name == "squash_tradition"
            professional = name in {"competition_quality", "elite_support"}
            first = 2019 if tradition else 2024 if professional else 2007
            medium = year >= first and not tradition
            assert rating.confidence == ("medium" if medium else "low")
            if year < first:
                assert rating.observation_ids == ["fifa-review-bounds-qat-baseline-v1#qat-baseline"]
            elif tradition:
                expected = ["qat-provisional", "qat-full", "qat-fifa-list"]
                if year >= 2021:
                    expected.append("qat-founded")
                assert [key.split("#")[1] for key in rating.observation_ids] == expected
            else:
                sources = [PRO_REPORT if professional else BIG_COUNT]
                if year == 2024 and name in {"competition_quality", "elite_support", "development_quality"}:
                    sources.append("fifa-audit-qat-development-2024")
                assert rating.source_ids == sources
    assert digest.hexdigest() == "ec6140fe68953e8bdb63b37faead30f667e150c1c2053bf82f6cdbf7c8da80bb"


def test_qatar_report_bounds_institutional_scope_and_single_season_context():
    root = Path("config/earth_research")
    bundle = load_earth_research_bundle(root / "fifa_earth.json")
    history = build_qatar(bundle)
    assert history == bundle.research.countries["QAT"]
    _check_qatar(history)
    payload = json.dumps(history.model_dump(mode="json"), ensure_ascii=False, indent=2)
    assert (root / "countries/fifa_earth/QAT.json").read_bytes() == (payload + "\n").encode()
    for year, entry in history.years.items():
        for rating in entry.ratings.values():
            for key in rating.observation_ids:
                obs = bundle.observations[key]
                assert obs.earth_country_code in (None, "QAT")
                assert citation_timing(obs, year) in {"report_by_year", "project_prior"}
    provisional = bundle.observations["fifa-review-bounds-qat-rolim-2019-v1#qat-provisional"]
    full = bundle.observations["fifa-review-bounds-qat-rolim-2019-v1#qat-full"]
    assert (provisional.observation_year, full.observation_year) == (1970, 1972)
    for obs in (provisional, full):
        assert citation_timing(obs, 2018) == "later_report"
        with pytest.raises(ValueError, match="invalid Qatar context"):
            check_qatar_input("QAT", "competition_quality", obs, {})
    with pytest.raises(ValueError, match="invalid Qatar context"):
        check_qatar_input("QAT", "squash_tradition", full.model_copy(
            update={"observation_year": 1963}
        ), {})
    calendar = bundle.observations["fifa-review-bounds-qat-development-2024-v1#qat-calendar"]
    with pytest.raises(ValueError, match="invalid Qatar context"):
        check_qatar_input("QAT", "squash_access", calendar, {})


def _check_emirates(history):
    for year, entry in history.years.items():
        for name, rating in entry.ratings.items():
            tradition = name == "squash_tradition"
            professional = name in {"competition_quality", "elite_support"}
            first = 1974 if tradition else 2024 if professional else 2007
            medium = year >= first and not tradition
            assert rating.confidence == ("medium" if medium else "low")
            assert "uaefa-history" not in rating.source_ids
            if year < first:
                assert rating.observation_ids == ["fifa-review-bounds-are-baseline-v1#are-baseline"]
            elif not tradition:
                assert rating.source_ids == [PRO_REPORT if professional else BIG_COUNT]
            else:
                expected = ["are-ratification"]
                if year >= 2018:
                    expected.append("are-registration")
                if year >= 2019:
                    expected.append("are-fifa-list")
                if year >= 2020:
                    expected.extend(["are-first-term", "are-wam-membership"])
                if year >= 2025:
                    expected.extend([
                        "are-founded-1971", "are-founded-1972", "are-membership-claim",
                        "are-regional-claim",
                    ])
                assert [key.split("#")[1] for key in rating.observation_ids] == expected


def test_emirates_and_american_samoa_use_dated_reports_or_local_priors():
    root = Path("config/earth_research")
    bundle = load_earth_research_bundle(root / "fifa_earth.json")
    history = build_emirates(bundle)
    assert history == bundle.research.countries["ARE"]
    _check_emirates(history)
    payload = json.dumps(history.model_dump(mode="json"), ensure_ascii=False, indent=2)
    assert (root / "countries/fifa_earth/ARE.json").read_bytes() == (payload + "\n").encode()
    for code in ("ARE", "ASM"):
        for year, entry in bundle.research.countries[code].years.items():
            for name, rating in entry.ratings.items():
                assert "ofc-american-samoa-profile" not in rating.source_ids
                for ref in rating.observation_ids:
                    obs = bundle.observations[ref]
                    assert obs.earth_country_code in (None, code)
                    assert citation_timing(obs, year) in {"report_by_year", "project_prior"}
                    if obs.source_id.startswith("fifa-audit-") and obs.observation_year is not None:
                        assert name == "squash_tradition"

    ratification = bundle.observations["fifa-review-bounds-conmebol-congress-1974-v1#are-ratification"]
    with pytest.raises(ValueError, match="invalid governance event"):
        check_emirates_input("ARE", "squash_tradition", ratification.model_copy(
            update={"observation_year": 1972}
        ), {})
    with pytest.raises(ValueError, match="invalid survey"):
        check_emirates_input("ARE", "competition_quality", ratification, {})
    with pytest.raises(ValueError, match="invalid local context"):
        _check_input("ASM", "squash_tradition", ratification, {})


def _check_pacific(histories):
    # Original annual numbers and anchor endpoints at 46190cd8, in
    # ascending code, year and attribute order. No dependency on generation.
    digest = hashlib.sha256()
    for code in PACIFIC:
        for year, entry in sorted(histories[code].years.items()):
            for name, rating in sorted(entry.ratings.items()):
                row = [code, year, name, round(rating.value * 10), rating.anchor_years]
                digest.update((json.dumps(row, separators=(",", ":")) + "\n").encode())
                assert "fifa-professional-2023" not in rating.source_ids
                has_survey = year >= 2007 and name in {"squash_access", "squash_popularity"}
                assert ("fifa-big-count-2006" in rating.source_ids) == has_survey
                if code == "ASM" and year < 2005:
                    assert rating.confidence == "low"
                    assert rating.observation_ids == ["fifa-pacific-priors-v1#asm-backcast"]
                if code == "PYF" and year < 1989:
                    assert "ofc-tahiti-profile" not in rating.source_ids
                if year < 2026:
                    assert "fifa-tahiti-development-2026" not in rating.source_ids
                if year < 2007:
                    assert "ofc-american-samoa-normalisation-2007" not in rating.source_ids
    assert digest.hexdigest() == "1f2fcbdbe870f03dfec5b9ded5ee8efa99b76d81dc7cf2eb418194fa2ebda673"

    asm = histories["ASM"].years
    pyf = histories["PYF"].years
    ncl = histories["NCL"].years
    for series, name, first, key in (
        (asm, "squash_tradition", 2019, "asm-fifa-list"),
        (asm, "squash_tradition", 2021, "asm-founded-1984"),
        (asm, "elite_support", 2005, "asm-committee-active-2005"),
        (asm, "squash_access", 2009, "asm-pago-damage-2009"),
        (asm, "squash_access", 2010, "asm-pago-works-2010"),
        (asm, "competition_quality", 2011, "asm-pago-league-return-2011"),
        (pyf, "squash_tradition", 1970, "pyf-league-1969"),
        (pyf, "development_quality", 1971, "pyf-fff-affiliation-1971"),
        (pyf, "squash_tradition", 1989, "pyf-ftf-foundation-1989"),
        (pyf, "squash_tradition", 1990, "pyf-fifa-ofc-affiliation-1990"),
        (pyf, "development_quality", 2023, "pyf-artificial-pitch-2023"),
        (pyf, "development_quality", 2025, "pyf-talent-academy-2025"),
        (ncl, "elite_support", 2023, "ncl-headquarters-2023"),
        (ncl, "elite_support", 2026, "ncl-forward-support-2026"),
    ):
        for year, entry in series.items():
            ids = entry.ratings[name].observation_ids
            assert any(item.endswith("#" + key) for item in ids) == (year >= first)
    assert "fifa-pacific-ftf-history-v1#pyf-organisation-1932" in (
        pyf[1955].ratings["squash_tradition"].observation_ids
    )
    assert asm[2009].ratings["squash_access"].confidence == "low"
    assert ncl[2006].ratings["squash_popularity"].confidence == "low"
    assert ncl[2007].ratings["squash_popularity"].confidence == "medium"


def _check_oceania(histories):
    # Independent numeric and interpolation pin from e348c028, before this batch.
    digest = hashlib.sha256()
    for code in OCEANIA:
        years = histories[code].years
        assert set(years) == set(range(1955, 2027))
        for year, entry in sorted(years.items()):
            for name, rating in sorted(entry.ratings.items()):
                row = [code, year, name, round(rating.value * 10), rating.anchor_years]
                digest.update((json.dumps(row, separators=(",", ":")) + "\n").encode())
                assert rating.method == "derived_estimate"
                missing_before = {"COK": 1991, "PNG": 1962, "SLB": 1956}.get(code, 1955)
                if year < missing_before:
                    assert rating.confidence == "low"
                    assert rating.observation_ids == [f"fifa-pacific-priors-v1#{code.lower()}-backcast"]
                sources = rating.source_ids
                survey = name in {"squash_popularity", "squash_access"} and year >= 2007
                pro = code == "FJI" and year >= 2024 and name in {
                    "development_quality", "competition_quality", "elite_support",
                }
                assert ("fifa-big-count-2006" in sources) == survey
                assert ("fifa-professional-2023" in sources) == pro
                if code == "FJI":
                    assert ("ofc-fiji-referees-history" in sources) == (year >= 2014)
                if code == "SLB":
                    assert ("ofc-honiara-history" in sources) == (year >= 2013)
                if code in {"COK", "SLB"}:
                    assert ("fifa-pacific-fifa-balance" in sources) == (
                        year >= 2021 and name == "squash_tradition"
                    )
                    assert rating.confidence == "low"
    assert digest.hexdigest() == "cc21cd391a7832e1b9d4d8cc0a123fe522d92365e2e93da885198c40955c57bd"

    for code, first, left, right in (
        ("COK", 1991, "cok-cifa-foundation-1971", "cok-cifa-claim-1991"),
        ("SLB", 1979, "slb-siff-foundation-1978", "slb-siff-claim-1979"),
        ("SLB", 1989, "slb-fifa-membership-1988", "slb-affiliation-claim-1989"),
    ):
        for year, entry in histories[code].years.items():
            for name, rating in entry.ratings.items():
                keys = {item.split("#")[1] for item in rating.observation_ids}
                assert (left in keys) == (right in keys)
                if name == "squash_tradition":
                    assert (left in keys) == (year >= first)
                if year < first:
                    assert left not in keys

    for code, name, first, key in (
        ("COK", "competition_quality", 1992, "cok-competition-1992"),
        ("COK", "squash_access", 2003, "cok-pukapuka-2003"),
        ("COK", "development_quality", 2004, "cok-pitches-2004"),
        ("FJI", "squash_tradition", 1963, "fji-fifa-affiliation-1963"),
        ("FJI", "squash_tradition", 1966, "fji-regional-1966"),
        ("PNG", "squash_tradition", 1963, "png-fifa-affiliation-1963"),
        ("PNG", "competition_quality", 2006, "png-league-2006"),
        ("SLB", "squash_tradition", 1956, "slb-local-hfa-1956"),
        ("SLB", "elite_support", 1999, "slb-office-1999"),
        ("SLB", "competition_quality", 2001, "slb-lawson-tama-2001"),
    ):
        for year, entry in histories[code].years.items():
            ids = entry.ratings[name].observation_ids
            assert any(item.endswith("#" + key) for item in ids) == (year >= first)


def _check_islands(histories):
    # Independent pre-change values and dimension-specific knots from d4b75ca3.
    digest = hashlib.sha256()
    for code in ISLANDS:
        years = histories[code].years
        assert set(years) == set(range(1955, 2027))
        for year, entry in sorted(years.items()):
            if code == "WSM":
                assert ("Western Samoa" in entry.historical_entity) == (year < 1997)
            if code == "VUT":
                assert ("New Hebrides" in entry.historical_entity) == (year < 1980)
            for name, rating in sorted(entry.ratings.items()):
                row = [code, year, name, round(rating.value * 10), rating.anchor_years]
                digest.update((json.dumps(row, separators=(",", ":")) + "\n").encode())
                assert rating.method == "derived_estimate"
                if year < {"WSM": 1968, "TON": 1965, "VUT": 1955}[code]:
                    assert rating.confidence == "low"
                    assert rating.observation_ids == [f"fifa-pacific-priors-v1#{code.lower()}-backcast"]
                assert "fifa-professional-2023" not in rating.source_ids
                survey = [k for k in rating.observation_ids if k.startswith("fifa-big-count-2006-")]
                use_survey = year >= 2007 and name in {"squash_popularity", "squash_access"}
                assert len(survey) == (3 if use_survey else 0)
                keys = {item.split("#")[1] for item in rating.observation_ids}
                assert "vut-u19-world-cup-qualification-2016" not in keys
                if code == "TON":
                    capacity = name in {"development_quality", "elite_support"}
                    assert ("ton-five-goal-projects-2002-2015" in keys) == (capacity and year >= 2015)
                    assert ("ton-facilities-active-2020" in keys) == (
                        year == 2026 and (capacity or name == "squash_access")
                    )
                if code == "VUT":
                    assert ("vut-u20-qualification-2016" in keys) == (
                        year >= 2016 and name in {"development_quality", "elite_support"}
                    )
    assert digest.hexdigest() == "2ec2d356dba8f20f9bb54924d96dfdf65511dfc17070396859365939b478bb4c"
    assert histories["VUT"].years[1989].ratings["elite_support"].value == 5.1
    assert histories["WSM"].years[2001].ratings["squash_popularity"].value == 5.9

    for code, name, first, key in (
        ("WSM", "development_quality", 2005, "wsm-academy-2005"),
        ("WSM", "competition_quality", 2008, "wsm-suspension-2008"),
        ("WSM", "competition_quality", 2009, "wsm-reinstatement-2008"),
        ("WSM", "competition_quality", 2009, "wsm-local-return-2009"),
        ("WSM", "squash_tradition", 2011, "wsm-congress-2011"),
        ("TON", "squash_access", 2004, "ton-atele-notice-2004"),
        ("TON", "development_quality", 2009, "ton-just-play-2009"),
        ("TON", "squash_access", 2018, "ton-gita-2018"),
        ("VUT", "development_quality", 2005, "vut-premises-2005"),
        ("VUT", "development_quality", 2008, "vut-academy-pilot-start-2008"),
        ("VUT", "development_quality", 2009, "vut-residential-2009"),
        ("VUT", "elite_support", 2022, "vut-contract-2022"),
        ("VUT", "competition_quality", 2024, "vut-hosting-2024"),
    ):
        for year, entry in histories[code].years.items():
            ids = entry.ratings[name].observation_ids
            assert any(item.endswith("#" + key) for item in ids) == (year >= first)


def _check_survey_histories(histories):
    # Pre-change 945b1ae5. Hash year, attribute, value in tenths, both endpoints
    # and every original survey ID eligible at the two documented report dates.
    baseline = hashlib.sha256()
    for code in EUROPE:
        history = histories[code]
        assert set(history.years) == set(range(1955, 2027))
        for year, entry in sorted(history.years.items()):
            for name, rating in sorted(entry.ratings.items()):
                assert rating.method == "derived_estimate"
                pro = name in {"development_quality", "competition_quality", "elite_support"}
                if year < 2007:
                    assert rating.confidence == "low"
                    assert rating.source_ids == ["fifa-europe-survey-priors"]
                    assert rating.observation_ids == [
                        f"fifa-europe-survey-priors-v1#{code.lower()}-backcast"
                    ]
                    assert "2006" in rating.rationale
                    survey_ids = []
                else:
                    sources = ["fifa-big-count-2006"]
                    if year >= 2024 and pro:
                        sources.append("fifa-professional-2023")
                    assert rating.source_ids == sources
                    if name in {"competition_quality", "elite_support"}:
                        assert rating.confidence == ("low" if year < 2024 else "medium")
                    survey_ids = rating.observation_ids
                row = [code, year, name, round(rating.value * 10), rating.anchor_years, survey_ids]
                baseline.update((json.dumps(row, separators=(",", ":")) + "\n").encode())
    assert baseline.hexdigest() == "0318b5622d5df122f14a8e06abf64db684b683ae2ee7b0ca7b8450bbcb3347a5"


def test_fifa_batch3_histories_are_reproducible_from_reviewed_inputs():
    root = Path("config/earth_research")
    bundle = load_earth_research_bundle(root / "fifa_earth.json")
    rebuilt = build_histories(bundle)
    assert set(rebuilt) == {"USA", "FRO", "ZAF"}
    for code, history in rebuilt.items():
        assert history == bundle.research.countries[code]
        expected = json.dumps(history.model_dump(mode="json"), indent=2) + "\n"
        assert (root / f"countries/fifa_earth/{code}.json").read_bytes() == expected.encode()


def test_survey_histories_rebuild_without_reading_values_from_output():
    root = Path("config/earth_research")
    bundle = load_earth_research_bundle(root / "fifa_earth.json")
    histories = build_europe(bundle)
    assert sorted(histories) == sorted(EUROPE + ASSOCIATIONS)
    _check_survey_histories(histories)
    _check_association_histories(histories)
    for code in ASSOCIATIONS:
        for year, entry in histories[code].years.items():
            for rating in entry.ratings.values():
                records = [bundle.observations[key] for key in rating.observation_ids]
                assert rating.source_ids == list(dict.fromkeys(o.source_id for o in records))
                assert all(
                    citation_timing(o, year) in {"dated_context", "report_by_year", "project_prior"}
                    for o in records
                )
    for code, history in histories.items():
        expected = json.dumps(history.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n"
        assert (root / f"countries/fifa_earth/{code}.json").read_bytes() == expected.encode()

    # Equal survey year and metric do not permit transferring another association's count.
    model = bundle.calibration_models["fifa-earth-country-history-ita-nld-bel-prt.v1"]
    specs = model["survey_inputs"]
    direct = {
        spec[key]: code
        for code, spec in specs.items()
        for key in ("all_players", "registered", "clubs", "pro_players", "pro_clubs")
    }
    swapped = {**specs["ITA"], "clubs": specs["BEL"]["clubs"]}
    with pytest.raises(ValueError, match="ITA: invalid survey input for clubs"):
        _inputs("ITA", swapped, bundle.observations, direct)
    wrong_metric = {**specs["ITA"], "clubs": specs["ITA"]["registered"]}
    with pytest.raises(ValueError, match="ITA: invalid survey input for clubs"):
        _inputs("ITA", wrong_metric, bundle.observations, direct)


def test_pacific_rebuild_and_publication_boundaries():
    root = Path("config/earth_research")
    bundle = load_earth_research_bundle(root / "fifa_earth.json")
    files = dict(research_files(bundle))
    assert len(files) == 27 * 3 + 10
    for relative, item in files.items():
        expected = json.dumps(item.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n"
        assert (root / relative).read_bytes() == expected.encode(), relative
    _check_pacific({code: files[f"countries/fifa_earth/{code}.json"] for code in PACIFIC})
    _check_oceania({code: files[f"countries/fifa_earth/{code}.json"] for code in OCEANIA})
    _check_islands({code: files[f"countries/fifa_earth/{code}.json"] for code in ISLANDS})

    lift = bundle.observations["fifa-pacific-cas-wsm-2009-v1#wsm-reinstatement-2008"]
    assert lift.observation_year == 2008
    assert citation_timing(lift, 2008) == "later_report"
    assert citation_timing(lift, 2009) == "report_by_year"
    total = bundle.observations["fifa-structural-ofc-tonga-profile-v1#ton-five-goal-projects-2002-2015"]
    assert citation_timing(total, 2014) == "later_observation"
    assert citation_timing(total, 2015) == "dated_context"
    with pytest.raises(ValueError, match="invalid project period"):
        _check_input("TON", "elite_support", total.model_copy(update={"period_end_year": 2014}), {})
    with pytest.raises(ValueError, match="invalid project period"):
        _check_input("TON", "squash_popularity", total, {})
    stadium = bundle.observations["fifa-structural-vanuatu-forward-2023-v1#vut-freshwater-stadium-2023"]
    with pytest.raises(ValueError, match="invalid stadium investment"):
        _check_input("VUT", "elite_support", stadium.model_copy(update={"unit": "projects"}), {})

    league = bundle.observations["fifa-pacific-ftf-history-v1#pyf-league-1969"]
    assert league.observation_year == 1969
    assert citation_timing(league, 1968) == "later_observation"
    assert citation_timing(league, 1969) == "later_report"
    assert citation_timing(league, 1970) == "report_by_year"
    with pytest.raises(ValueError, match="invalid local context"):
        _check_input("NCL", "squash_tradition", league, {})
    key = "fifa-big-count-2006-all-players-v2#tahiti"
    survey = bundle.observations[key]
    with pytest.raises(ValueError, match="invalid survey identity"):
        _check_input("PYF", "squash_popularity", survey, {key: "FRA"})
    with pytest.raises(ValueError, match="invalid survey identity"):
        _check_input("PYF", "elite_support", survey, {key: "PYF"})

    key = "fifa-professional-2023-players-v2#fiji-p189"
    professional = bundle.observations[key]
    with pytest.raises(ValueError, match="invalid survey identity"):
        _check_input("COK", "elite_support", professional, {key: "FJI"})
    with pytest.raises(ValueError, match="invalid survey identity"):
        _check_input("FJI", "squash_access", professional, {key: "FJI"})


def test_oceania_professional_counts_keep_published_page_missingness():
    source = Path("config/earth_research/observations/fifa_professional_2023.json")
    rows = json.loads(source.read_text(encoding="utf-8"))["observations"]
    expected = {
        188: ("COOK ISLANDS", None, None),
        189: ("FIJI", 307, 10),
        192: ("PAPUA NEW GUINEA", None, None),
        193: ("SAMOA", None, None),
        194: ("SOLOMON ISLANDS", None, None),
        196: ("TONGA", None, None),
        197: ("VANUATU", None, None),
    }
    assert {
        row["pdf_page"]: (row["association"], row["professional_players"], row["professional_clubs"])
        for row in rows if row["pdf_page"] in expected
    } == expected


def test_ecuador_rebuild_distinguishes_event_and_report_years():
    root = Path("config/earth_research")
    bundle = load_earth_research_bundle(root / "fifa_earth.json")
    history = build_ecuador(bundle)
    expected = json.dumps(history.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n"
    assert (root / "countries/fifa_earth/ECU.json").read_bytes() == expected.encode()
    _check_ecuador(history)
    for entry_year, entry in history.years.items():
        for rating in entry.ratings.values():
            assert all(
                citation_timing(bundle.observations[key], entry_year) in {"report_by_year", "project_prior"}
                for key in rating.observation_ids
            )
    board = bundle.observations["fifa-structural-ecuador-history-v1#ecu-football-association-board-1967"]
    assert citation_timing(board, 1966) == "later_observation"
    for year in (1967, 2021):
        assert citation_timing(board, year) == "later_report"
    assert citation_timing(board, 2022) == "report_by_year"
    with pytest.raises(ValueError, match="invalid governance event"):
        check_ecuador_input("ECU", "squash_tradition", board.model_copy(update={"observation_year": 1925}), {})
    key = "fifa-professional-2023-clubs-v2#ecuador-p176"
    clubs = bundle.observations[key]
    with pytest.raises(ValueError, match="invalid survey"):
        check_ecuador_input("ECU", "competition_quality", clubs, {key: "COL"})
    with pytest.raises(ValueError, match="invalid survey"):
        check_ecuador_input("ECU", "squash_access", clubs, {key: "ECU"})


def test_four_association_rebuild_preserves_anchors_and_gates_sources():
    root = Path("config/earth_research")
    bundle = load_earth_research_bundle(root / "fifa_earth.json")
    histories = build_four(bundle)
    assert set(histories) == set(FOUR)
    _check_four(histories)
    for code, history in histories.items():
        expected = json.dumps(history.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n"
        assert (root / f"countries/fifa_earth/{code}.json").read_bytes() == expected.encode()
        for year, entry in history.years.items():
            for rating in entry.ratings.values():
                records = [bundle.observations[key] for key in rating.observation_ids]
                assert rating.source_ids == list(dict.fromkeys(o.source_id for o in records))
                assert all(
                    citation_timing(o, year) in {"dated_context", "report_by_year", "project_prior"}
                    for o in records
                )
    youth = bundle.observations[YOUTH]
    assert citation_timing(youth, 2011) == "report_by_year"
    with pytest.raises(ValueError, match="youth scope"):
        check_four_input("NZL", "squash_access", youth.model_copy(update={"age_scope": None}), {})
    with pytest.raises(ValueError, match="ASFA context"):
        check_four_input("AUS", "squash_popularity", bundle.observations[ASFA], {})
    key = "fifa-professional-2023-players-v2#australia-p19"
    players = bundle.observations[key]
    with pytest.raises(ValueError, match="invalid survey"):
        check_four_input("AUS", "elite_support", players, {key: "NZL"})
    with pytest.raises(ValueError, match="invalid survey"):
        check_four_input("AUS", "elite_support", players.model_copy(update={"source_page": 191}), {key: "AUS"})


def _check_africa_asia(histories):
    digest = hashlib.sha256()
    for code in sorted(AFRICA_ASIA):
        years = histories[code].years
        assert set(years) == set(range(1955, 2027))
        for year in range(1955, 2027):
            ratings = years[year].ratings
            assert set(ratings) == set(GAME_ATTRIBUTE_NAMES)
            for name in GAME_ATTRIBUTE_NAMES:
                rating = ratings[name]
                row = [code, year, name, round(rating.value * 10), rating.anchor_years]
                digest.update((json.dumps(row, separators=(",", ":")) + "\n").encode())
                assert rating.method == "derived_estimate"
                ids = rating.observation_ids
                survey = [k for k in ids if k.startswith("fifa-big-count-2006-")]
                professional = [k for k in ids if k.startswith("fifa-professional-2023-")]
                expected = []
                if year >= 2007:
                    if name == "squash_popularity":
                        expected = ["all-players"]
                    elif name in {"squash_access", "development_quality"}:
                        expected = ["registered", "clubs"]
                assert [k.split("2006-")[1].split("-v2#")[0] for k in survey] == expected
                measures = []
                if year >= 2024 and name in {"competition_quality", "elite_support"} and code != "LBY":
                    measures = ["clubs"]
                    if code not in {"CIV", "IRQ", "JOR", "TUN"}:
                        measures.insert(0, "players")
                assert [k.split("2023-")[1].split("-v2#")[0] for k in professional] == measures
                if not (survey or professional) or (name == "elite_support" and len(measures) == 1):
                    assert rating.confidence == "low"
                if code == "IRN":
                    assert set(ids).intersection(FOUNDING_CLAIMS) == (
                        set(FOUNDING_CLAIMS) if year >= 2021 else set()
                    )
                    assert ("Neither is preferred" in rating.rationale) == (year >= 2021)
                if code in {"IRQ", "JOR"}:
                    assert any("-founded-" in key for key in ids) == (year >= 2021)
                if code == "BGD":
                    assert ("fifa-bangladesh-member-context-2026" in rating.source_ids) == (year == 2026)
    # c80b8cfd. Covers all 4,752 pre-change values and interpolation endpoints.
    assert digest.hexdigest() == "7afb73a438f60cd0ad51d5d8c1efe9eef339b067936bee1849cc1885ae21de85"
    dza = histories["DZA"].years
    assert dza[1961].ratings["squash_tradition"].observation_ids == [
        "fifa-africa-asia-survey-priors-v1#dza-backcast"
    ]
    assert dza[1962].ratings["squash_tradition"].observation_ids == [
        "fifa-structural-algeria-history-v1#dza-created-1962"
    ]
    assert dza[2023].ratings["competition_quality"].confidence == "low"
    assert dza[2024].ratings["competition_quality"].confidence == "medium"


def test_africa_asia_rebuild_and_evidence_boundaries():
    root = Path("config/earth_research")
    bundle = load_earth_research_bundle(root / "fifa_earth.json")
    histories = build_africa_asia(bundle)
    assert set(histories) == set(AFRICA_ASIA)
    _check_africa_asia(histories)
    assert research_code("AGO") == "ANG"
    assert not (root / "countries/fifa_earth/AGO.json").exists()
    for code, history in histories.items():
        expected = json.dumps(history.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n"
        path = root / f"countries/fifa_earth/{research_code(code)}.json"
        assert path.read_bytes() == expected.encode()
        for year, entry in history.years.items():
            for rating in entry.ratings.values():
                records = [bundle.observations[key] for key in rating.observation_ids]
                assert rating.source_ids == list(dict.fromkeys(o.source_id for o in records))
                for obs in records:
                    timing = citation_timing(obs, year)
                    assert timing in {"dated_context", "report_by_year", "project_prior"}
                    if timing == "project_prior":
                        assert len(records) == 1 and obs.earth_country_code == code
                        assert obs.numeric_value is None and not obs.is_direct_observation
    for key in (*FOUNDING_CLAIMS, "fifa-structural-iraq-history-v1#irq-founded-1948",
                "fifa-structural-jordan-history-v1#jor-founded-1949"):
        assert citation_timing(bundle.observations[key], 2020) == "later_report"
        assert citation_timing(bundle.observations[key], 2021) == "report_by_year"
    key = "fifa-professional-2023-clubs-v2#algeria-p70"
    clubs = bundle.observations[key]
    with pytest.raises(ValueError, match="invalid survey"):
        check_africa_asia("DZA", "competition_quality", clubs, {key: "AGO"})
    with pytest.raises(ValueError, match="invalid survey"):
        check_africa_asia("DZA", "squash_tradition", clubs, {key: "DZA"})
    for update in ({"source_page": 71}, {"numeric_value": None}):
        with pytest.raises(ValueError, match="invalid survey"):
            check_africa_asia("DZA", "elite_support", clubs.model_copy(update=update), {key: "DZA"})


def _check_association_histories(histories):
    # 7e3dd375. Include every original ID still eligible after the two report
    # gates and limiting the Ukraine transition context to 1991.
    digest = hashlib.sha256()
    prior = "fifa-ukraine-history-prior-v1#ukr-backcast"
    boundaries = {
        "EST": (1991, "Estonia"), "LVA": (1991, "Latvia"), "LTU": (1990, "Lithuania"),
        "UKR": (1991, "Ukraine"), "HRV": (1991, "Croatia"), "SVN": (1991, "Slovenia"),
    }
    for code in ASSOCIATIONS:
        years = histories[code].years
        assert set(years) == set(range(1955, 2027))
        if code in boundaries:
            first, entity = boundaries[code]
            predecessor = "Yugoslavia" if code in {"HRV", "SVN"} else "Soviet Union"
            assert predecessor in years[first - 1].historical_entity
            assert years[first].historical_entity == entity
        for year in range(1955, 2027):
            ratings = years[year].ratings
            assert set(ratings) == set(GAME_ATTRIBUTE_NAMES)
            for name in GAME_ATTRIBUTE_NAMES:
                rating = ratings[name]
                assert rating.method == "derived_estimate"
                ids = rating.observation_ids
                assert ("fifa-big-count-2006" in rating.source_ids) == (year >= 2007)
                professional = name in {"development_quality", "competition_quality", "elite_support"}
                assert ("fifa-professional-2023" in rating.source_ids) == (professional and year >= 2024)
                low = (
                    year < 2007 or (year < 2024 and name in {"competition_quality", "elite_support"})
                    or (code == "UKR" and name == "squash_access")
                )
                assert rating.confidence == ("low" if low else "medium")
                assert (TRANSITION in ids) == (code == "UKR" and year == 1991)
                if code == "UKR" and year < 1991:
                    assert ids == [prior]
                else:
                    assert prior not in ids
                calendar = code == "UKR" and year == 2022 and name == "competition_quality"
                assert set(ids).intersection(UPL_EVENTS) == (set(UPL_EVENTS) if calendar else set())
                original = [key for key in ids if key != prior and key not in UPL_EVENTS]
                row = [code, year, name, round(rating.value * 10), rating.anchor_years, original]
                digest.update((json.dumps(row, separators=(",", ":")) + "\n").encode())
    assert digest.hexdigest() == "a1f96bd4f68630ff5193c71c3dc5eced9202698483104be353d3ed92f5b1a638"


def test_association_chronology_rejects_misdated_or_misattributed_context():
    bundle = load_earth_research_bundle(Path("config/earth_research/fifa_earth.json"))
    before = bundle.observations[TRANSITION]
    assert before.observation_year == 1991
    with pytest.raises(ValueError, match="Ukrainian chronology"):
        check_association("UKR", "squash_tradition", before.model_copy(update={"observation_year": 1955}), {})
    for key in UPL_EVENTS:
        event = bundle.observations[key]
        assert citation_timing(event, 2021) == "later_observation"
        assert citation_timing(event, 2022) == "report_by_year"
        with pytest.raises(ValueError, match="Ukrainian chronology"):
            check_association("UKR", "elite_support", event, {})
    key = "fifa-professional-2023-players-v2#estonia-p218"
    players = bundle.observations[key]
    with pytest.raises(ValueError, match="invalid survey"):
        check_association("EST", "competition_quality", players, {key: "LVA"})
    with pytest.raises(ValueError, match="invalid survey"):
        check_association("EST", "squash_tradition", players, {key: "EST"})
    for update in ({"source_page": 232}, {"numeric_value": None}):
        with pytest.raises(ValueError, match="invalid survey"):
            check_association("EST", "competition_quality", players.model_copy(update=update), {key: "EST"})


def _check_report_cohort(histories):
    # Independent d5388bc6 pin after excluding only the unreleased reports.
    # Include the four Czech and Slovak fallbacks from the 2005 records.
    combined = hashlib.sha256()
    for code in REPORT_COHORT:
        country = hashlib.sha256()
        years = histories[code].years
        for year in range(1955, 2027):
            entry = years[year]
            for name in GAME_ATTRIBUTE_NAMES:
                rating = entry.ratings[name]
                row = [
                    code, year, entry.historical_entity, name, round(rating.value * 10),
                    rating.anchor_years, rating.method, rating.calibration_model_id,
                    rating.confidence, rating.source_ids, rating.observation_ids,
                ]
                country.update((json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n").encode())
        digest = country.hexdigest()
        if code == "ARE":
            # Retain the independent aggregate over the 130 unchanged series
            # and the original leaves for ARE and QAT. Check both new pins.
            assert digest == "a5c3450246141ff187ba180e0c167dc2805335bbdfd3d38282860a469ebaac62"
            digest = "4008ae53b95e103cc5fff0568b61c668392c9485f1d29502af8b070f200cab34"
        elif code == "QAT":
            assert digest == "d84e48a855e9bea1718c95b58e8bd36ab77c5960c6553985d3a098f6169b3a86"
            digest = "748ef83a74434a0e43b933ea18458b3a91193ee9a82adfe68b1ce76a75ea51f3"
        combined.update(digest.encode())
    assert combined.hexdigest() == "e43eb3408c2649c2b8950c434b29ffcf514570c7fcb802509fb7764ca5192d59"


def test_survey_boundaries_preserve_the_fields_of_each_association():
    bundle = load_earth_research_bundle(Path("config/earth_research/fifa_earth.json"))
    histories = bundle.research.countries
    _check_report_cohort(histories)
    links = {BIG_COUNT: 0, PRO_REPORT: 0}
    ratings = {BIG_COUNT: 0, PRO_REPORT: 0}
    distinct = {BIG_COUNT: set(), PRO_REPORT: set()}
    for code in REPORT_COHORT:
        history = histories[code]
        # Independently restore the withheld fields from the first report year.
        # This leaves other events in the survey year untouched.
        raw = history.model_dump(mode="json")
        for source, year in ((BIG_COUNT, 2006), (PRO_REPORT, 2023)):
            for name, rating in history.years[year + 1].ratings.items():
                fields = [
                    key for key in rating.observation_ids if bundle.observations[key].source_id == source
                ]
                if not fields:
                    continue
                model = bundle.calibration_models[rating.calibration_model_id]
                assert model["annual_report_years"][source] == year + 1
                distinct[source].update(fields)
                ratings[source] += 1
                earlier = raw["years"][str(year)]["ratings"][name]
                assert earlier["confidence"] == "low"
                assert source not in earlier["source_ids"]
                assert not set(fields).intersection(earlier["observation_ids"])
                if code in {"CZE", "SVK"}:
                    assert earlier["observation_ids"] == history.years[2005].ratings[name].observation_ids
                    earlier["source_ids"] = []
                    earlier["observation_ids"] = []
                earlier["source_ids"].append(source)
                earlier["observation_ids"].extend(fields)
                earlier.update(confidence="medium", rationale="survey year")
        for source, count in migrate_history(code, raw).items():
            links[source] += count
        assert raw == history.model_dump(mode="json"), code
        assert migrate_history(code, raw) == {}
    assert links == {BIG_COUNT: 737, PRO_REPORT: 310}
    assert ratings == {BIG_COUNT: 660, PRO_REPORT: 187}
    assert {s: len(ids) for s, ids in distinct.items()} == {BIG_COUNT: 214, PRO_REPORT: 114}


def test_migration_rejects_missing_context_and_survey_field_drift():
    from scripts.migrate_fifa_survey_dates import _withhold

    key = "fifa-big-count-2006-all-players-v2#aruba"
    raw = {"observation_ids": [key], "source_ids": [BIG_COUNT]}
    with pytest.raises(ValueError, match="missing reviewed fallback"):
        _withhold("ABW", "squash_access", raw, BIG_COUNT, raw.copy())
    with pytest.raises(ValueError, match="differ across report boundary"):
        _withhold("CZE", "squash_access", raw, BIG_COUNT, {"observation_ids": []})
