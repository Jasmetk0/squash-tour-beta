"""Versioned test input for an isolated FAX 2000/01 Category registry only."""

# Test calibration v1, not a production default. Each step halves the preceding
# award (round up), starting at the loss in the first physical Main round.
# Gold's fourth Q key is required by the shared Entry gate but unreachable
# in its four sections of four. It does not create an extra round or match.
FAX_2000_QUALIFICATION_V1 = {
    "GOLD": {
        "qualification_winner": 40,
        "qualification_final": 20,
        "qualification_semifinal": 10,
        "qualification_round": 5,
    },
    "PLATINUM": {
        "qualification_winner": 70,
        "qualification_final": 35,
        "qualification_semifinal": 18,
        "qualification_round": 9,
    },
}


def configure_fax_test_points(server, tmp_path):
    """Use the ordinary Admin commands, never the application's shared registry."""
    from tests.api.test_saved_revision_history_api import _request

    registry = tmp_path / "fax-test-points-v1.json"
    assert tmp_path.is_absolute() and not registry.exists()
    server.app.state.season_category_points_registry_path = registry
    url = server.base_url + "/admin/seasons/2000/2001/category-points"
    code, response = _request("POST", url + "/initialize")
    assert code == 200 and registry.is_file(), response
    baseline = {row["category"]: row["ranking_points_table"] for row in response["categories"]}
    tables = {}
    for category, awards in FAX_2000_QUALIFICATION_V1.items():
        main = baseline[category]
        assert main["round_of_32"] == {"GOLD": 80, "PLATINUM": 140}[category]
        assert not main.keys() & awards.keys(), "Review newly authored Q values before use"
        table = {**main, **awards}
        code, updated = _request("PUT", f"{url}/{category}", {"ranking_points_table": table})
        assert code == 200 and updated["ranking_points_table"] == table, updated
        tables[category] = table
    return tables
