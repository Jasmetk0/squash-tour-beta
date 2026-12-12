"""Exercise the diagnostic combination without writing any standings or authority into the Run."""

import pytest
import json


def _url(url, head, week):
    return url.removesuffix("/calendar-tour") + f"/finals-race/0/fax-standings?expected_revision_id={head}&week={week}"


@pytest.mark.parametrize("best_n", [15, 12])
def test_native_root(tmp_path, best_n):
    from tests.api.test_fax_native_opening import _tour, _save, _http, _digest, _restart
    from tests.api.test_fax_opening_competition import _prepared_pair

    with _prepared_pair(tmp_path, best_n=best_n) as (server, scope, history, health, stage, tables, source):
        url = _tour(server, scope)
        previous = health["saved_revision_id"]
        staged = stage("native", previous)
        before = _digest(tmp_path)
        _http(_url(url, previous, 1), expected=409)
        assert before == _digest(tmp_path)
        head = _save(url, staged)
    with _restart(tmp_path) as server:
        url = _tour(server, scope)
        view = _http(url)
        assert view["saved"] and view["saved_head_revision_id"] == head
        before = _digest(tmp_path)
        stored = view["state"]["opening_finals_race"]
        assert stored["best_n"] == 15
        one = _http(_url(url, head, 1), expected=200 if best_n == 15 else 409)
        if best_n == 15:
            assert one["saved_revision_id"] == head and one["eligible_result_count"] == 0
            assert one["best_n"] == 15 and len(one["rows"]) == len(stored["rows"]) > 0
            assert "tie_break_token" not in json.dumps(one)
            assert all(r["race_points"] == 0 and not r["counted_results"] for r in one["rows"])
            assert "future" in str(_http(_url(url, head, 2), expected=409))
            print("SAVED_W1_RACE", len(one["rows"]), "Best N", one["best_n"], "empty", flush=True)
        else:
            assert "reviewed Best N" in str(one), one
            print("SAVED_W1_BEST_N_MISMATCH", best_n, stored["best_n"], one, flush=True)
        assert before == _digest(tmp_path)
