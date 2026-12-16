"""Fast controls for the links checked in the real 1,000-player Chromium run."""
from urllib.parse import urlencode

import pytest

from scripts.admin_world_country_checks import assert_country_profile_links

pytestmark = pytest.mark.pr_critical

PROFILE = "/admin/runs/run/people/"
COUNTRY = "/admin/runs/run/world/countries/POL"
CONTEXT = {"tab": "players", "q": "POL", "year": "2020", "spScope": '["run","branch","head","POL"]'}


def link(player, back):
    return PROFILE + player + "?" + urlencode({"fromCountry": back})


def check(rows, ids, *, page=1):
    return assert_country_profile_links(
        rows, ids, run_id="run", branch_id="branch", saved_head="head", country_code="POL",
        page_number=page,
    )


def test_each_player_owns_one_link_and_the_last_profile_keeps_the_exact_roster_page():
    for page in (1, 2, 23):
        params = CONTEXT if page == 1 else CONTEXT | {"spPage": str(page)}
        back = COUNTRY + "?" + urlencode(params)
        a, b = link("P-1", back), link("P-10", back)
        assert check([[a], [b]], ["P-1", "P-10"], page=page) == (b, back)
        for rows in ([[b], [a]], [[a], [a]], [[a, b], []], [[a]], [[a], [b, b]]):
            with pytest.raises(AssertionError):
                check(rows, ["P-1", "P-10"], page=page)
        with pytest.raises(AssertionError):
            check([[a], [a]], ["P-1", "P-1"], page=page)


def test_player_path_and_saved_scope_follow_browser_encoding():
    back = COUNTRY + "?" + urlencode(CONTEXT | {"spScope": '["run","branch","říjen","POL"]'})
    href = link("P-%C4%8C!%20(1)%2F2", back)
    assert assert_country_profile_links(
        [[href]], ["P-Č! (1)/2"], run_id="run", branch_id="branch", saved_head="říjen",
        country_code="POL", page_number=1,
    ) == (href, back)


def test_partial_player_matches_foreign_runs_and_missing_or_ambiguous_returns_fail():
    back = COUNTRY + "?" + urlencode(CONTEXT)
    good = link("P-1", back)
    for bad in (
        link("P-10", back), link("P-1/extra", back), PROFILE + "P-1",
        "https://foreign.invalid" + good, good.replace("/runs/run/", "/runs/other/"),
        good + "&fromCountry=", good + "&revision=old", good + "#other",
    ):
        with pytest.raises(AssertionError):
            check([[bad]], ["P-1"])


def test_return_cannot_switch_saved_source_country_filters_or_page():
    back = COUNTRY + "?" + urlencode(CONTEXT)
    for invalid in (
        back + "&spScope=", back + "&spPrepared=1", back + "&spPage=2",
        back + "&revision=old", back.replace("/POL?", "/CZE?"), "https://foreign.invalid" + back,
    ):
        with pytest.raises(AssertionError):
            check([[link("P-1", invalid)]], ["P-1"])
    for key, value in (("tab", "overview"), ("q", "CZE"), ("year", "2010")):
        invalid = COUNTRY + "?" + urlencode(CONTEXT | {key: value})
        with pytest.raises(AssertionError):
            check([[link("P-1", invalid)]], ["P-1"])
    for owner in ("run", "branch", "head", "POL"):
        invalid = COUNTRY + "?" + urlencode(CONTEXT | {"spScope": CONTEXT["spScope"].replace(owner, "other")})
        with pytest.raises(AssertionError):
            check([[link("P-1", invalid)]], ["P-1"])
    with pytest.raises(AssertionError):
        check([[link("P-1", back)]], ["P-1"], page=2)
