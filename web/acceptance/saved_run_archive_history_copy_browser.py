"""Independent bounded Chromium gate for ordinary shared-history archive copies."""

from __future__ import annotations

import argparse
from contextlib import ExitStack, contextmanager
from functools import partial
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from types import SimpleNamespace
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from playwright.sync_api import Error as PlaywrightError, sync_playwright

from scripts.native_tour_browser_acceptance import stop_process, wait_http
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_run_archive_copy_api import _install_original
from tests.api.test_saved_revision_history_api import ApiServer
from tests.support.run_archive_standalone_history_copy import (
    create_standalone_history_sources, save_current_viewer,
)
from web.acceptance.run_archive_copy_browser import CopyBrowserContext
from web.acceptance.run_archive_standalone_history_copy_browser import (
    exercise_standalone_history_copy, report_history_phase, write_history_archives,
)
from web.acceptance.saved_branch_archive_import_browser import API_PORT, WEB_PORT

API = f"http://127.0.0.1:{API_PORT}"
WEB = f"http://127.0.0.1:{WEB_PORT}"
SERVER_SCRIPT = Path(__file__).with_name("saved_branch_archive_import_browser.py")


def _evidence_root():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    root = parser.parse_args().root.resolve()
    work = Path(__file__).resolve().parents[2] / "work"
    if root.parent != work.resolve():
        raise ValueError("Browser evidence must live in one work/<case-name> directory")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,100}", root.name):
        raise ValueError("Invalid browser evidence directory name")
    work.mkdir(exist_ok=True)
    root.mkdir(exist_ok=False)
    return root


def _create_source(root):
    path = root / "source.sqlite"
    report_history_phase("create one actual manual match and both shared-history archives")
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        source = create_standalone_history_sources(server)
        before_close = _dump(path)
    assert _dump(path) == before_close
    server.app.state.runtime.repository._engine.dispose()
    paths = {
        variant: root / ("standalone-history-" + variant + ".sqbranch")
        for variant in source["archives"]
    }
    write_history_archives(source, paths)
    for suffix in ("", "-wal", "-shm"):
        Path(str(path) + suffix).unlink(missing_ok=True)
    assert not path.exists()
    report_history_phase("source database deleted; both archive files are independent")
    return source, paths


def _start_backend(root, log):
    process = subprocess.Popen(
        [sys.executable, str(SERVER_SCRIPT), "--serve", "--root", str(root)],
        stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
    )
    try:
        wait_http(API + "/health", process)
    except Exception:
        stop_process(process)
        raise
    return process


@contextmanager
def _running_apps(root):
    with ExitStack() as cleanup:
        backend_log = cleanup.enter_context((root / "backend.log").open("w"))
        frontend_log = cleanup.enter_context((root / "frontend.log").open("w"))
        server = _start_backend(root, backend_log)
        cleanup.callback(lambda: stop_process(server))

        def restart():
            nonlocal server
            stop_process(server)
            server = _start_backend(root, backend_log)

        frontend = subprocess.Popen(
            [
                "npm", "--prefix", "web", "run", "dev", "--",
                "--host", "127.0.0.1", "--port", str(WEB_PORT), "--strictPort",
            ],
            env={**os.environ, "VITE_API_BASE_URL": API},
            stdout=frontend_log, stderr=subprocess.STDOUT, start_new_session=True,
        )
        cleanup.callback(stop_process, frontend)
        wait_http(WEB, frontend)
        yield CopyBrowserContext(
            api=API, web=WEB, root=root, target=root / "target.sqlite", restart=restart,
        )


def _local_only(external, route):
    url = urlsplit(route.request.url)
    allowed = {
        ("http", "127.0.0.1", API_PORT),
        ("http", "127.0.0.1", WEB_PORT),
    }
    if (url.scheme, url.hostname, url.port) in allowed:
        route.continue_()
        return
    external.append(route.request.url)
    route.abort()


def _deny_probe(context, external):
    url = "https://example.invalid/squash-history-copy-network-deny-probe"
    probe = context.new_page()
    try:
        try:
            probe.goto(url, wait_until="domcontentloaded", timeout=10000)
        except PlaywrightError as exc:
            assert "net::ERR_FAILED" in str(exc), str(exc)
        else:
            raise AssertionError("Network deny probe unexpectedly succeeded")
    finally:
        probe.close()
    assert external == [url], external
    external.clear()


def _exercise_browser(browser, source, paths, target):
    context = browser.new_context(viewport={"width": 1400, "height": 950})
    external = []
    errors = []
    context.route("**/*", partial(_local_only, external))
    _deny_probe(context, external)
    context.add_init_script(
        "if (!localStorage.getItem('squash-engine-language-v1')) "
        "localStorage.setItem('squash-engine-language-v1', 'en')"
    )
    page = context.new_page()
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(target.web + "/admin/archive/import")
    evidence = exercise_standalone_history_copy(page, paths, source["replay"], target)
    assert not errors, errors
    assert not external, external
    for variant, path in paths.items():
        assert path.read_bytes() == source["archives"][variant]
    return {
        **evidence, "page_errors": errors, "blocked_external_requests": external,
        "browser_external_deny_probe": True,
    }


def _run_acceptance(root):
    source, paths = _create_source(root)
    with _running_apps(root) as target:
        report_history_phase("cold-import older history, then create its genuine newer Viewer Save")
        server = SimpleNamespace(base_url=target.api)
        _install_original(server, source["archives"]["owned_viewer"])
        # The old cold-import receipt keeps its full original roster. A later
        # real Save can then be removed without deleting receipt-owned history.
        save_current_viewer(
            server, source["run_id"], source["match_branch_id"], source["empty_branch_id"],
        )
        report_history_phase("original Run advanced by Save; start actual Chromium copy review")
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                evidence = _exercise_browser(browser, source, paths, target)
            finally:
                browser.close()
        (root / "evidence.json").write_text(json.dumps(evidence, indent=2))
    report_history_phase("history-v2 acceptance complete; all processes stopped")


def _print_failure_logs(root):
    for name in ("backend.log", "frontend.log"):
        path = root / name
        if path.exists():
            print(f"--- {name}: last 80 lines ---", flush=True)
            print("\n".join(path.read_text(errors="replace").splitlines()[-80:]), flush=True)


def main():
    root = _evidence_root()
    try:
        _run_acceptance(root)
    except Exception:
        _print_failure_logs(root)
        raise


if __name__ == "__main__":
    main()
