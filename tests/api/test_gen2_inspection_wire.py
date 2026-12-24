"""Preserve the Gen II inspection wire and managed boundary in the fast path."""

from datetime import date

import pytest
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from beta_engine.api.gen2_admin import _inspection_response
from tests.support.gen2_managed import call, create, route, serve_managed


def test_json_ready_nested_dto_is_wire_identical_to_framework_encoding():
    view = {"name": "Žaneta", "players": ({"winner": True, "points": (1, 0), "count": None},), "x": 1.25}
    response = _inspection_response(view)
    expected = JSONResponse(jsonable_encoder(view))
    assert response.body == expected.body
    assert response.status_code == expected.status_code == 200
    assert dict(response.headers) == dict(expected.headers)


@pytest.mark.parametrize("view", [
    {"scheduled": date(2030, 5, 6)},
    {"nested": [{"_sa_private": "not on wire", "public": 1}]},
    {"value": "_sa_conservative_fallback"},
    {"nonfinite": float("inf")},
])
def test_non_native_or_default_private_key_filter_keeps_framework_path(view):
    assert _inspection_response(view) is view


@pytest.mark.smoke
def test_managed_json_wire_does_not_change_position_or_response_guards(tmp_path):
    with serve_managed(tmp_path / "owned") as (client, _, __):
        generated = create(client, "Wire projection Žaneta", "synthetic-w52-w4-v1", "native-wire")
        path = route(generated, "calendar-tour")
        response = call(client, "GET", path, 200)
        again = call(client, "GET", path, 200)
        assert response.text == again.text == JSONResponse(jsonable_encoder(response.json())).body.decode()
        assert len(response.json()["players"]) == 16
        assert response.headers["Content-Type"] == "application/json"
        assert response.headers["Content-Length"] == str(len(response.text.encode()))
        assert response.headers["Cache-Control"] == "no-store"
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["Content-Security-Policy"]
        assert response.headers["X-Gen2-Managed-Snapshot"] == again.headers["X-Gen2-Managed-Snapshot"]
        denied = client.request("GET", path, headers={"Origin": "http://127.0.0.1:1"})
        assert denied.status_code == 403
