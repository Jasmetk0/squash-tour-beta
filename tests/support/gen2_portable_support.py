"""Shared helpers for Gen II portable archive backend & HTTP acceptance tests."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import subprocess
import sys
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any

from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.experiment_gen2 import managed_profiles as profiles
from beta_engine.experiment_gen2.managed_registry import (
    ManagedIdentity,
    ManagedRegistry,
)


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def backup_sqlite(src: Path, dst: Path) -> Path:
    with closing(sqlite3.connect(src.as_uri() + "?mode=ro", uri=True)) as src_c, closing(
        sqlite3.connect(dst)
    ) as dst_c:
        src_c.backup(dst_c)
    return dst


def make_managed_registry(root: Path) -> ManagedRegistry:
    from beta_engine.experiment_gen2.portable.runtime_env import (
        configured_l5_verification_env,
    )

    def initialize(path: Path, name: str, key: str | None) -> ManagedIdentity:
        with configured_l5_verification_env():
            saved = profiles.opening(
                path, name, key, confirmation=profiles.opening(path, name, key)["preview_fingerprint"]
            )
        return ManagedIdentity(saved["run_id"], saved["branch_id"], saved["preview_fingerprint"])

    return ManagedRegistry(root, initialize=initialize, inspect=profiles.inspect_identity)


def run_archive_cli(*args: str | Path) -> dict[str, Any]:
    proc = subprocess.run(
        [sys.executable, "-m", "beta_engine.experiment_gen2.internal", *[str(a) for a in args]],
        check=True,
        capture_output=True,
        text=True,
        timeout=180,
    )
    return json.loads(proc.stdout)


def ranked_cup_package(
    calendar_meta: dict[str, Any],
    *,
    edition_id: str = "portable-cup",
    size: int = 8,
    name: str = "Portable Cup",
) -> CanonicalPackageDocument:
    points = (
        {"champion": 100, "finalist": 60, "semifinal": 30, "quarterfinal": 15}
        if size == 8
        else {"champion": 100, "finalist": 60, "semifinal": 30}
    )
    return CanonicalPackageDocument.model_validate(
        {
            "package_type": "Category",
            "package_id": f"{edition_id}-profile",
            "source_version": 1,
            "provenance": {"description": "Synthetic portable archive cup"},
            "explicit_scope": ["native_tour_edition"],
            "entities": [
                {
                    "source_entity_id": edition_id,
                    "entity_kind": "calendar_tournament_edition.v2",
                    "entity_schema_version": 2,
                    "scope": "native_tour_edition",
                    "payload": {
                        "schema_version": "calendar_tournament_edition.v2",
                        "simulation_seed": 891,
                        "edition_id": edition_id,
                        "name": name,
                        "week": {"calendar": calendar_meta, "season_index": 0, "week": 3},
                        "announcement_week": {"calendar": calendar_meta, "season_index": 0, "week": 2},
                        "start_slot": 1,
                        "main_entrant_count": size,
                        "ranked": True,
                        "validity_weeks": calendar_meta["weeks_per_year"],
                        "point_table": points,
                    },
                }
            ],
        }
    )


def managed_http_headers(origin: str, *, json_body: bool = True, content_type: str | None = None) -> dict[str, str]:
    headers = {"Origin": origin, "Sec-Fetch-Site": "same-origin", "X-Squash-Gen2-Intent": "managed-v1"}
    if content_type is not None:
        headers["Content-Type"] = content_type
    elif json_body:
        headers["Content-Type"] = "application/json"
    return headers


def upload_archive_http(
    client,
    path: str,
    raw: bytes,
    expected_status: int | None = 200,
    *,
    query: dict[str, object] | None = None,
) -> tuple[int, dict[str, Any]]:
    from urllib.error import HTTPError
    from urllib.parse import urlencode
    from urllib.request import Request

    from beta_engine.experiment_gen2.portable import ARCHIVE_MEDIA_TYPE

    qs = ("?" + urlencode({k: v for k, v in (query or {}).items() if v is not None})) if query else ""
    headers = {
        "Origin": str(client.base_url).rstrip("/"),
        "X-Squash-Gen2-Intent": "managed-v1",
        "Content-Type": ARCHIVE_MEDIA_TYPE,
        "Accept": "application/json",
    }
    req = Request(client.base_url + path + qs, method="POST", headers=headers, data=raw)
    try:
        with client.opener.open(req, timeout=120) as resp:
            status, body = resp.status, resp.read().decode("utf-8")
    except HTTPError as exc:
        with exc:
            status, body = exc.code, exc.read().decode("utf-8")
    if expected_status is not None:
        assert status == expected_status, (path, status, body[:900])
    return status, json.loads(body)


def download_url_http(client, path: str, *, method: str = "GET", payload: dict[str, object] | None = None) -> bytes:
    from urllib.request import Request

    from beta_engine.experiment_gen2.portable import ARCHIVE_MEDIA_TYPE

    headers = {
        "Origin": str(client.base_url).rstrip("/"),
        "X-Squash-Gen2-Intent": "managed-v1",
    }
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")
    req = Request(client.base_url + path, method=method, headers=headers, data=data)
    with client.opener.open(req, timeout=120) as resp:
        assert resp.status == 200
        assert resp.headers["Content-Type"] == ARCHIVE_MEDIA_TYPE
        return resp.read()


def step_and_save_http(
    client,
    branch_url: str,
    action: str,
    name: str,
    *,
    edition_id: str | None = None,
    seed: int = 231,
) -> dict[str, Any]:
    from tests.support.gen2_managed import call

    inspected = call(client, "GET", branch_url, 200)
    snap = inspected.headers["X-Gen2-Managed-Snapshot"]
    view = inspected.json()
    cmd = {
        "action": action,
        "command_id": name,
        "edition_id": edition_id,
        "expected_saved_head": view["saved_head_revision_id"],
        "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
        "expected_tour_fingerprint": view["tour_fingerprint"],
        "seed": seed,
        "operator_label": "Admin",
        "audit_reason": "Portable archive HTTP test step",
        "data": {},
    }
    preview = call(client, "POST", branch_url + "/preview", 200, data=cmd, snapshot=snap)
    call(
        client,
        "POST",
        branch_url + "/execute",
        201,
        data={
            "command": cmd,
            "expected_preview_fingerprint": preview.json()["preview_fingerprint"],
            "explicit_confirmation": True,
        },
        snapshot=preview.headers["X-Gen2-Managed-Snapshot"],
    )
    after_exec = call(client, "GET", branch_url, 200)
    v = after_exec.json()
    return call(
        client,
        "POST",
        branch_url + "/save",
        201,
        data={
            "expected_draft_version": v["draft_version"],
            "expected_calendar_tour_fingerprint": v["tour_fingerprint"],
        },
        snapshot=after_exec.headers["X-Gen2-Managed-Snapshot"],
    ).json()


def managed_fork_http(
    client,
    branch_url: str,
    *,
    command_id: str,
    display_name: str,
    target_rev: str,
) -> dict[str, Any]:
    from tests.support.gen2_managed import call

    inspected = call(client, "GET", branch_url, 200)
    fork_cmd = {"command_id": command_id, "display_name": display_name, "target_revision_id": target_rev}
    prev = call(
        client,
        "POST",
        branch_url + "/fork/preview",
        200,
        data=fork_cmd,
        snapshot=inspected.headers["X-Gen2-Managed-Snapshot"],
    )
    return call(
        client,
        "POST",
        branch_url + "/fork/execute",
        201,
        data={
            "command": fork_cmd,
            "expected_preview_fingerprint": prev.json()["preview_fingerprint"],
            "explicit_confirmation": True,
        },
        snapshot=prev.headers["X-Gen2-Managed-Snapshot"],
    ).json()


def cold_reopen_inspect_and_continue(
    db_path: Path,
    sporting_run_id: str,
    branch_id: str,
    *,
    continue_rev_id: str,
    expect_compact: bool = False,
) -> dict[str, Any]:
    """Run cold reopen, anchor-free replay_audit, continuation + Save in a fresh OS subprocess."""
    script = (
        "import json\n"
        "from contextlib import closing\n"
        "from pathlib import Path\n"
        "from beta_engine.application.calendar_tour_service import CalendarTourCommand\n"
        "from beta_engine.experiment_gen2.internal import configure_internal_runtime\n"
        "configure_internal_runtime()\n"
        "from beta_engine.experiment_gen2.l5store import L5Store\n"
        "from beta_engine.experiment_gen2.runtime_l5 import L5Runtime\n"
        "from beta_engine.experiment_gen2.l5audit import audit_checkpoint, replay_audit\n"
        f"db = Path({str(db_path)!r})\n"
        f"run_id, branch_id = {sporting_run_id!r}, {branch_id!r}\n"
        "with closing(L5Store(db, run_id=run_id)) as store:\n"
        "    head = store.branch_head(run_id, branch_id)\n"
        "    hdr = store.read_header(run_id, *head)\n"
        "    sporting = hdr.get('sporting_branch_id', hdr['branch_id'])\n"
        "    pre_audit = replay_audit(store, run_id, branch_id, from_anchor=False)\n"
        "    cp_audit = audit_checkpoint(store, run_id, *head)\n"
        "    with closing(L5Runtime.open(store, run_id, sporting, pointer=branch_id, semantic=True)) as rt:\n"
        "        before_week = rt.state.week.model_dump(mode='json')\n"
        "        before_season_index = rt.state.week.season_index\n"
        "        before_sealed_transitions = rt.windows['tour.transitions'].base\n"
        "        before_sealed_rankings = rt.windows['tour.rankings'].base\n"
        "        before_hot_rollovers = sorted({t.completed_week.season_index for t in rt.state.transitions if t.target_week.season_index > t.completed_week.season_index})\n"
        "        before_tour_fp = rt.tour_fingerprint\n"
        "        before_cp_fp = rt.cp_fp\n"
        "        before_ranking_rows = [r.model_dump(mode='json') for r in rt.state.rankings[-1].rows]\n"
        "        cmd = CalendarTourCommand(\n"
        "            action='transition', command_id='e2e-cont-next-week', edition_id=None,\n"
        "            expected_saved_head=rt.head_id, expected_checkpoint_fingerprint=rt.cp_fp,\n"
        "            expected_tour_fingerprint=rt.tour_fingerprint, seed=777,\n"
        "            operator_label='E2E', audit_reason='Post-import E2E continuation', data={},\n"
        "        )\n"
        "        prev = rt.preview_payload(cmd)\n"
        "        rt.execute({'command': cmd.model_dump(mode='json'), 'expected_preview_fingerprint': prev['preview_fingerprint'], 'explicit_confirmation': True})\n"
        f"        saved = rt.save({continue_rev_id!r})\n"
        "        after_week = rt.state.week.model_dump(mode='json')\n"
        "        after_tour_fp = rt.tour_fingerprint\n"
        "        after_cp_fp = rt.cp_fp\n"
        "        after_ranking_rows = [r.model_dump(mode='json') for r in rt.state.rankings[-1].rows]\n"
        "        latest_life = rt.lifecycle[max(rt.lifecycle)]\n"
        "        after_players = [p.model_dump(mode='json') for p in latest_life.players]\n"
        "    post_audit = replay_audit(store, run_id, branch_id, from_anchor=False)\n"
        "print(json.dumps({\n"
        "    'root_kind': hdr['kind'],\n"
        "    'pre_audit': pre_audit,\n"
        "    'cp_audit_events': cp_audit['events'],\n"
        "    'before_week': before_week,\n"
        "    'before_season_index': before_season_index,\n"
        "    'before_sealed_transitions': before_sealed_transitions,\n"
        "    'before_sealed_rankings': before_sealed_rankings,\n"
        "    'before_hot_rollovers': before_hot_rollovers,\n"
        "    'before_tour_fp': before_tour_fp,\n"
        "    'before_cp_fp': before_cp_fp,\n"
        "    'before_ranking_rows': before_ranking_rows,\n"
        "    'saved_head': saved['revision_id'],\n"
        "    'saved_root': saved['root'],\n"
        "    'after_week': after_week,\n"
        "    'after_tour_fp': after_tour_fp,\n"
        "    'after_cp_fp': after_cp_fp,\n"
        "    'after_ranking_rows': after_ranking_rows,\n"
        "    'after_players': after_players,\n"
        "    'post_audit': post_audit,\n"
        "}))\n"
    )
    proc = subprocess.run([sys.executable, "-c", script], check=False, capture_output=True, text=True, timeout=180)
    if proc.returncode != 0:
        raise AssertionError(
            f"Cold reopen subprocess failed ({proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    data = json.loads(proc.stdout.strip())
    if expect_compact:
        from beta_engine.experiment_gen2.l5store import COMPACT_SNAPSHOT_BASE

        assert data["root_kind"] == COMPACT_SNAPSHOT_BASE
    assert data["pre_audit"]["anchor"] == "not-used"
    assert data["post_audit"]["anchor"] == "not-used"
    assert data["post_audit"]["head"] == continue_rev_id
    return data


def run_replay_audit(store: Any, run_id: str, branch_id: str, *, from_anchor: bool = False) -> dict[str, Any]:
    """Run anchor-free L5 replay_audit inside the verified L5 env regardless of pytest shard order."""
    from beta_engine.experiment_gen2.l5audit import replay_audit
    from beta_engine.experiment_gen2.portable.runtime_env import (
        configured_l5_verification_env,
    )

    with configured_l5_verification_env():
        return replay_audit(store, run_id, branch_id, from_anchor=from_anchor)


@contextmanager
def serve_app_inprocess(root: Path):
    """Serve a Managed Admin FastAPI app in-process on loopback without requiring httpx/TestClient."""
    import socket
    import threading
    import time
    from urllib.error import URLError

    import uvicorn

    from beta_engine.api.gen2_managed_admin import create_managed_admin_app
    from beta_engine.experiment_gen2.portable.runtime_env import (
        configured_l5_verification_env,
    )
    from tests.support.gen2_managed import LoopbackClient

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]

    with configured_l5_verification_env():
        app = create_managed_admin_app(root, port=port)
        config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
        server = uvicorn.Server(config)
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{port}"
        client = LoopbackClient(base)
        hdrs = {
            "Origin": base,
            "X-Squash-Gen2-Intent": "managed-v1",
            "Accept": "application/json",
        }
        try:
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline and thread.is_alive():
                try:
                    if client.get("/health").status_code == 200:
                        break
                except URLError:
                    time.sleep(0.05)
            else:
                raise RuntimeError("In-process managed uvicorn server failed to start")
            yield app, client, hdrs
        finally:
            server.should_exit = True
            thread.join(timeout=10)


