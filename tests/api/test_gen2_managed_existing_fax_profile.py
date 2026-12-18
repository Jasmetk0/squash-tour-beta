"""Non-creatable presentation scopes for already authenticated local FAX."""

import socket
import time
from contextlib import contextmanager
from threading import Thread
from types import SimpleNamespace
from urllib.error import URLError

import pytest
import uvicorn

from beta_engine.api.gen2_managed_admin import create_managed_admin_app
from beta_engine.experiment_gen2.fax_admin_review import FaxW3AdminReview
from beta_engine.experiment_gen2.managed_registry import (
    ManagedNotFoundError,
    ManagedRegistry,
    ManagedRun,
    ManagedStorageError,
)
from beta_engine.experiment_gen2.reviewed_fax_managed import PROFILE, ManagedReviewedFax
from tests.support.gen2_managed import LoopbackClient, call


@contextmanager
def _serve(root, reviewed_fax):
    # In-process loopback server keeps the purpose-built registry double active
    # without bringing in a different test-client dependency or bypassing HTTP.
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        app = create_managed_admin_app(root, port=port, reviewed_fax=reviewed_fax)
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, access_log=False))
        worker = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        worker.start()
        try:
            client = LoopbackClient(f"http://127.0.0.1:{port}")
            until = time.monotonic() + 10
            while time.monotonic() < until and worker.is_alive():
                try:
                    health = client.get("/health")
                except URLError:
                    time.sleep(0.05)
                    continue
                assert health.status_code == 200 and health.json()["engine"] == "gen2-managed"
                break
            else:
                raise RuntimeError("Managed test app did not start")
            yield client
        finally:
            server.should_exit = True
            worker.join(timeout=10)
            assert not worker.is_alive()


def _reviewed():
    return ManagedReviewedFax(
        FaxW3AdminReview(
            run_id="reviewed-run", branch_id="reviewed-branch",
            publication_revision="publication", publication_root="a" * 64,
            world_document="b" * 64, calendar_document="c" * 64,
        ),
        "Generated W3 career",
    )


def test_registered_existing_shape_is_not_creatable(tmp_path, monkeypatch):
    cfg = _reviewed()
    calls = []

    def catalogue_open(self, run_id, branch_id, *, exposed):
        selected = ManagedRun(run_id, branch_id, cfg.display_name, PROFILE)
        assert exposed(selected) and not exposed(
            ManagedRun("foreign", branch_id, cfg.display_name, PROFILE),
        )
        calls.append((run_id, branch_id))
        return SimpleNamespace(run=selected)

    monkeypatch.setattr(ManagedRegistry, "open", catalogue_open)
    with _serve(tmp_path / "home", cfg) as client:
        for wrong in ("foreign", "reviewed-branch"):
            assert client.get(f"/admin/gen2/runs/{wrong}/existing-profile").status_code == 404
        assert client.get(f"/admin/gen2/profiles/{PROFILE}").status_code == 404
        assert PROFILE not in [p["id"] for p in client.get("/admin/gen2/capabilities").json()["profiles"]]
        call(client, "POST", "/admin/gen2/runs/preview", 422,
             data={"display_name": cfg.display_name, "profile_id": PROFILE})
        url = "/admin/gen2/runs/reviewed-run/existing-profile"
        assert client.get(url + "?path=local").status_code == 422
        result = client.get(url)
        assert result.status_code == 200 and result.headers["cache-control"] == "no-store"
        assert result.json() == {
            "schema_version": "gen2_managed_existing_tour_profile.v1",
            "run_id": "reviewed-run", "primary_branch_id": "reviewed-branch",
            "profile": {"id": PROFILE, "kind": "tour", "label": "Reviewed FAX W3"},
            "creation_enabled": False,
            "controls": {
                "tour": ["preview", "execute", "save"],
                "position_projection": "reviewed-controls",
                "sporting_actions": ["next-slot", "confirm-result"],
                "edition_id": "FAX-ACCEPT-WT-004",
                "restore": "reviewed-w3-publication",
                "fork": False, "viewer": False, "calendar_authoring": False,
            },
        }
    assert calls == [("reviewed-run", "reviewed-branch")]


@pytest.mark.parametrize("configured", [False, True])
def test_unregistered_or_unconfigured_is_not_exposed(tmp_path, configured):
    cfg = _reviewed() if configured else None
    with _serve(tmp_path / "home", cfg) as client:
        assert client.get("/admin/gen2/runs/reviewed-run/existing-profile").status_code == 404


@pytest.mark.parametrize(("exc", "status"), [(ManagedNotFoundError, 404), (ManagedStorageError, 409)])
def test_wrong_or_invalid_registered_storage_fails_closed(tmp_path, monkeypatch, exc, status):
    def failed(*args, **kwargs):
        raise exc("private internals")

    monkeypatch.setattr(ManagedRegistry, "open", failed)
    with _serve(tmp_path / "home", _reviewed()) as client:
        response = client.get("/admin/gen2/runs/reviewed-run/existing-profile")
        assert response.status_code == status and "private internals" not in response.text
