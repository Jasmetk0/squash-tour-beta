from __future__ import annotations

from copy import deepcopy

import pytest

pytestmark = pytest.mark.pr_critical

from scripts.build_fifa_country_evidence_index import build_index


@pytest.fixture(scope="module")
def _index_source():
    return build_index()


@pytest.fixture
def index(_index_source):
    """Use a private copy for assertions over the same read-only evidence."""
    return deepcopy(_index_source)


def test_country_evidence_index_partitions_all_canonical_fifa_facts(index) -> None:
    assert index["observation_count"] >= 1494
    assert index["safe_country_evidence_count"] > 0
    assert index["manual_review_count"] >= 22
    assert index["unresolved_count"] == 0
    assert index["project_assumption_count"] > 0
    assert index["context_only_count"] > 0
    assert index["direct_mapped_observation_count"] >= 209
    assert index["rating_ready"] is False

    safe_ids = [
        fact["observation_id"]
        for facts in index["countries"].values()
        for fact in facts
    ]
    manual_ids = [fact["observation_id"] for fact in index["manual_review"]]
    unresolved_ids = [fact["observation_id"] for fact in index["unresolved"]]
    project_ids = [
        fact["observation_id"] for fact in index["project_assumptions"]
    ]
    context_ids = [
        fact["observation_id"] for fact in index["context_only"]
    ]

    all_ids = safe_ids + manual_ids + unresolved_ids + project_ids + context_ids
    assert len(all_ids) == index["observation_count"]
    assert len(all_ids) == len(set(all_ids))


def test_usa_evidence_combines_2006_participation_and_2023_professional_facts(index) -> None:
    usa = index["countries"]["USA"]

    numeric_usa = [
        fact
        for fact in usa
        if fact["measurement_type"] != "football_structural_event"
    ]
    structural_usa = [
        fact
        for fact in usa
        if fact["measurement_type"] == "football_structural_event"
    ]
    assert len(numeric_usa) == 8
    assert len(structural_usa) == 8
    assert {fact["observation_year"] for fact in numeric_usa} == {2006, 2023}

    by_type = {fact["measurement_type"]: fact for fact in numeric_usa}
    assert by_type["players_all_registered_and_unregistered"]["numeric_value"] == 24_472_778
    assert by_type["players_registered_or_association_reported"]["numeric_value"] == 4_186_778
    assert by_type["professional_male_players_reported"]["numeric_value"] == 2_791
    assert by_type["professional_clubs_reported"]["numeric_value"] == 101
    assert by_type["fifa_mens_year_end_world_rank"]["numeric_value"] == 12

    assert {fact["identity_status"] for fact in usa} == {"direct"}
    assert {fact["earth_country_code"] for fact in usa} == {"USA"}
    assert {
        fact["identity_method"]
        for fact in structural_usa
    } == {"explicit_reviewed_event_to_earth"}


def test_gbr_keeps_home_associations_as_components_not_synthetic_totals(index) -> None:
    gbr = index["countries"]["GBR"]

    assert len(gbr) == 26
    assert {fact["identity_status"] for fact in gbr} == {"aggregate_member"}
    assert {fact["source_entity"] for fact in gbr} == {
        "England",
        "Scotland",
        "Wales",
        "Northern Ireland",
        "ENGLAND",
        "SCOTLAND",
        "WALES",
    }

    big_count = [fact for fact in gbr if fact["observation_year"] == 2006]
    professional = [fact for fact in gbr if fact["observation_year"] == 2023]

    assert len(big_count) == 20
    assert len(professional) == 6
    assert not any(fact["source_entity"] == "NORTHERN IRELAND" for fact in professional)


def test_kuwait_page_37_is_safe_but_page_38_stays_manual(index) -> None:
    kuwait = index["countries"]["KWT"]
    safe_page_37 = [
        fact
        for fact in kuwait
        if fact["source_id"] == "fifa-professional-2023"
        and fact["source_page"] == 37
    ]
    assert len(safe_page_37) == 2
    assert {fact["identity_status"] for fact in safe_page_37} == {"direct"}

    manual_page_38 = [
        fact
        for fact in index["manual_review"]
        if fact["source_id"] == "fifa-professional-2023"
        and fact["source_page"] == 38
    ]
    assert len(manual_page_38) == 2
    assert {fact["source_entity"] for fact in manual_page_38} == {"KUWAIT"}
    assert {tuple(fact["candidate_earth_codes"]) for fact in manual_page_38} == {("KGZ",)}

    kgz_professional = [
        fact
        for fact in index["countries"]["KGZ"]
        if fact["source_id"] == "fifa-professional-2023"
    ]
    assert all(fact["source_page"] != 38 for fact in kgz_professional)


def test_manual_big_count_historical_geographies_never_enter_safe_country_index(index) -> None:
    expected_manual_entities = {
        "Netherlands Antilles",
        "Curacao",
        "Serbia",
        "Sudan",
    }
    big_count_manual = [
        fact
        for fact in index["manual_review"]
        if fact["source_id"] == "fifa-big-count-2006"
    ]

    assert len(big_count_manual) == 20
    assert {fact["source_entity"] for fact in big_count_manual} == expected_manual_entities
    assert all(fact["earth_country_code"] is None for fact in big_count_manual)



def test_structural_events_enter_safe_country_evidence_without_fake_numeric_values(index) -> None:
    japan = [
        fact
        for fact in index["countries"]["JPN"]
        if fact["measurement_type"] == "football_structural_event"
    ]
    assert len(japan) == 6
    assert {fact["observation_year"] for fact in japan} == {
        1921,
        1965,
        1977,
        1986,
        1991,
        1993,
    }
    assert all(fact["numeric_value"] is None for fact in japan)
    assert all(fact["text_value"] for fact in japan)
    assert all(fact["identity_status"] == "direct" for fact in japan)


def test_morocco_source_timing_conflict_is_preserved_as_two_safe_facts(index) -> None:
    events = [
        fact
        for fact in index["countries"]["MAR"]
        if fact["measurement_type"] == "football_structural_event"
        and any(
            flag == "conflict_group:mar-mohammed-vi-academy-timing"
            for flag in fact["quality_flags"]
        )
    ]
    assert len(events) == 2
    assert {fact["observation_year"] for fact in events} == {2009, 2019}
    assert all("source_timing_conflict" in fact["quality_flags"] for fact in events)



def test_heldout_structural_facts_are_safe_but_explicitly_labelled(index) -> None:
    heldout_codes = {"DEU", "BRA", "ISL", "SMR"}
    heldout = [
        fact
        for code in heldout_codes
        for fact in index["countries"][code]
        if fact["measurement_type"] == "football_structural_event"
    ]

    assert len(heldout) == 14
    assert all(
        "held_out_validation_country" in fact["quality_flags"]
        for fact in heldout
    )
    assert all(fact["identity_status"] == "direct" for fact in heldout)


def test_explicit_reviewed_country_fact_is_admitted_without_global_identity_resolution(index) -> None:
    nzl_ids = {item["observation_id"] for item in index["countries"]["NZL"]}

    assert (
        "fifa-structural-ofc-new-zealand-grassroots-2011-v1#nzl-u19-organised-players-2011"
        in nzl_ids
    )


def test_pacific_association_identities_resolve_to_earth_territories_without_sovereign_collapse(index) -> None:
    expected = {
        "ASM": "fifa-big-count-2006-all-players-v2#american-samoa",
        "PYF": "fifa-big-count-2006-all-players-v2#tahiti",
        "NCL": "fifa-big-count-2006-all-players-v2#new-caledonia",
    }
    for earth_code, observation_id in expected.items():
        facts = {
            fact["observation_id"]: fact
            for fact in index["countries"][earth_code]
        }
        assert observation_id in facts
        assert facts[observation_id]["earth_country_code"] == earth_code

    pyf_ids = {
        fact["observation_id"]
        for fact in index["countries"]["PYF"]
    }
    ncl_ids = {
        fact["observation_id"]
        for fact in index["countries"]["NCL"]
    }
    assert "fifa-structural-ofc-tahiti-profile-v1#pyf-ftf-foundation-1989" in pyf_ids
    assert "fifa-structural-ofc-new-caledonia-profile-v1#ncl-fcf-foundation-1928" in ncl_ids
    assert not any("france" in observation_id.lower() for observation_id in pyf_ids | ncl_ids)


def test_project_assumptions_are_partitioned_out_of_empirical_country_evidence(index) -> None:
    project_ids = {
        fact["observation_id"] for fact in index["project_assumptions"]
    }
    assert "fifa-ala-ata-project-assumptions-v1#ala-baseline" in project_ids

    safe_ids = {
        fact["observation_id"]
        for facts in index["countries"].values()
        for fact in facts
    }
    assert "fifa-ala-ata-project-assumptions-v1#ala-baseline" not in safe_ids
    pacific = {
        "fifa-pacific-priors-v1#asm-backcast",
        "fifa-pacific-priors-v1#pyf-backcast",
        "fifa-pacific-priors-v1#cok-backcast",
        "fifa-pacific-priors-v1#png-backcast",
        "fifa-pacific-priors-v1#slb-backcast",
        "fifa-pacific-priors-v1#wsm-backcast",
        "fifa-pacific-priors-v1#ton-backcast",
    }
    assert pacific <= project_ids
    assert pacific.isdisjoint(safe_ids)
    ecu_prior = "fifa-ecuador-history-prior-v1#ecu-backcast"
    assert ecu_prior in project_ids
    assert ecu_prior not in safe_ids
    aus_prior = "fifa-australia-history-prior-v1#aus-backcast"
    assert aus_prior in project_ids
    assert aus_prior not in safe_ids
    survey_priors = {
        f"fifa-africa-asia-survey-priors-v1#{code}-backcast"
        for code in ("ago", "bgd", "civ", "cmr", "dza", "irn", "irq", "jor", "lby", "tun")
    }
    survey_priors.add("fifa-ukraine-history-prior-v1#ukr-backcast")
    assert survey_priors <= project_ids
    assert survey_priors.isdisjoint(safe_ids)


def test_territorial_context_is_partitioned_out_of_empirical_country_evidence(index) -> None:
    context_ids = {
        fact["observation_id"] for fact in index["context_only"]
    }
    safe_ids = {
        fact["observation_id"]
        for facts in index["countries"].values()
        for fact in facts
    }
    expected = {
        "fifa-atf-bvt-territory-context-2026-v1#atf-no-permanent-population-2026",
        "fifa-bes-sxm-status-2010-v1#bes-public-bodies-2010",
        "fifa-bes-sxm-status-2010-v1#sxm-country-2010",
        "fifa-caf-profile-v1#caf-caf-1965",
        "fifa-pacific-ftf-history-v1#pyf-league-1969",
        "fifa-pacific-ofc-asm-2009-v1#asm-pago-damage-2009",
        "fifa-pacific-fifa-ncl-2023-v1#ncl-headquarters-2023",
        "fifa-pacific-cifa-history-v1#cok-cifa-claim-1991",
        "fifa-pacific-siff-history-v1#slb-affiliation-claim-1989",
        "fifa-pacific-ofc-png-2006-v1#png-league-2006",
        "fifa-pacific-ofc-history-v1#fji-regional-1966",
        "fifa-pacific-fifa-balance-v1#slb-fifa-claim-1978",
        "fifa-pacific-cas-wsm-2009-v1#wsm-reinstatement-2008",
        "fifa-pacific-ofc-ton-2018-v1#ton-gita-2018",
        "fifa-pacific-ofc-vut-2016-v1#vut-u20-qualification-2016",
        "fifa-australia-asfa-1956-v1#aus-asfa-1956",
    }
    expected.update({
        "fifa-structural-uefa-ukraine-profile-v1#ukr-soviet-governance-pre1991",
        "fifa-uaf-upl-end-2022-v1#ukr-upl-end-2022",
        "fifa-uaf-upl-restart-2022-v1#ukr-upl-restart-2022",
        "fifa-iran-founding-context-v1#irn-founded-1920",
        "fifa-iran-history-v1#irn-federation-1946",
    })
    assert expected <= context_ids
    assert expected.isdisjoint(safe_ids)
