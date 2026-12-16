"""Focused HTTP boundary regression, with physical-chain calls stubbed.

The real generated sporting history/browser path is a separate smoke gate.
"""
from contextlib import contextmanager
import json
import threading
import time
from urllib import error, request

import pytest
import uvicorn

from beta_engine.api import gen2_native_fork_admin as api
from tests.api.test_saved_revision_history_api import _free_port

pytestmark = pytest.mark.pr_critical


def _send(base, path, *, method="GET", headers=None, body=None):
    req = request.Request(base + path, method=method, headers=headers or {}, data=body)
    try:
        with request.urlopen(req, timeout=10) as res:
            return res.status, res.read(), res.headers
    except error.HTTPError as exc:
        with exc:
            return exc.code, exc.read(), exc.headers


@contextmanager
def _server(app, port):
    worker = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=worker.run, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    try:
        until = time.monotonic() + 10
        while time.monotonic() < until:
            try:
                _send(base, "/health")
                break
            except OSError:
                time.sleep(0.05)
        else:
            raise RuntimeError("Boundary test failed to start")
        yield base
    finally:
        worker.should_exit = True
        thread.join(timeout=10)


def test_native_fork_web_shell_does_not_grant_api_authority(tmp_path, monkeypatch):
    db = tmp_path / "disposable.sqlite"
    db.touch()
    index, assets = tmp_path / "index.html", tmp_path / "assets"
    assets.mkdir()
    index.write_text("<html>empty trusted shell</html>", encoding="utf-8")
    (assets / "app-123.js").write_text("export {};", encoding="utf-8")
    monkeypatch.setattr(api, "_native_web_build", lambda: (index, assets))
    current = {"saved_head": "head", "saved_root": "1" * 64, "draft_link": "0" * 64,
               "draft_version": 2, "saved": True, "checkpoint_fingerprint": "2" * 64,
               "tour_fingerprint": "3" * 64}
    monkeypatch.setattr(api, "inspect_native_chain", lambda *a, **k: current)
    view = {"run_id": "run", "branch_id": "branch", "saved_head_revision_id": "head", "draft_version": 2, "saved": True,
            "checkpoint_fingerprint": "2" * 64, "tour_fingerprint": "3" * 64}
    reads = []
    def project(*a, **k):
        reads.append(k)
        assert k["projection"] == "inspection"
        return dict(view)
    monkeypatch.setattr(api, "read_native_chain_projection", project)
    capability = "a" * 64
    auth = {"Authorization": "Bearer " + capability}
    page = "/internal-gen2/native-fork?run=run&branch=branch"
    root = "/admin/runs/run/branches/branch/calendar-tour/native-fork"
    def app(port, web):
        return api.create_native_fork_admin_app(db, run_id="run", branch_id="branch", expected_head="head",
            expected_content_hash="b" * 64, expected_root="c" * 64, expected_current_head="head",
            expected_current_root=current["saved_root"], expected_tail=current["draft_link"],
            port=port, capability=capability, web=web)

    port = _free_port()
    with _server(app(port, False), port) as base:
        assert _send(base, page)[0] == 401
        assert _send(base, page, headers=auth)[0] == 404
        assert _send(base, "/assets/app-123.js")[0] == 401
    port = _free_port()
    with _server(app(port, True), port) as base:
        code, content, headers = _send(base, page)
        assert code == 200 and content == index.read_bytes()
        assert capability.encode() not in content
        assert headers["Cache-Control"] == "no-store"
        assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
        assert _send(base, page, method="HEAD")[0] == 200
        assert _send(base, "/assets/app-123.js")[0] == 200
        assert _send(base, page + "&branch=branch")[0] == 404
        assert _send(base, page.replace("branch=branch", "branch=other"))[0] == 404
        assert _send(base, page, headers={"Origin": "https://foreign.example"})[0] == 403
        assert _send(base, "/assets/app-123.js", headers={"Sec-Fetch-Site": "cross-site"})[0] == 403
        assert _send(base, page, headers={"Host": "foreign.example"})[0] == 403
        assert _send(base, page, method="POST", body=b"{}")[0] == 401
        assert _send(base, root + "/browser-inspection")[0] == 401
        assert _send(base, root + "/browser-inspection", headers={"Authorization": "Bearer " + "f" * 64})[0] == 401
        assert _send(base, root + "/browser-inspection", headers={**auth, "Origin": "https://foreign.example"})[0] == 403
        assert not reads
        code, content, _ = _send(base, root + "/browser-inspection", headers=auth)
        assert code == 200
        observed = json.loads(content)
        assert observed["schema_version"] == "gen2_native_fork_browser_inspection.v1"
        assert observed["inspection"] == view and observed["saved_root"] == current["saved_root"]
        assert observed["run_id"] == "run" and observed["branch_id"] == "branch"
        assert len(reads) == 1
        assert reads[0]["expected_tail"] == current["draft_link"]
        # The authenticated aggregate must not bind an unrelated inspection to
        # the snapshot that will later authorize a Preview.
        view["draft_version"] = 3
        assert _send(base, root + "/browser-inspection", headers=auth)[0] == 409
        assert _send(base, root + "/preview", method="POST", body=b"{}", headers={"Content-Type": "application/json"})[0] == 401
