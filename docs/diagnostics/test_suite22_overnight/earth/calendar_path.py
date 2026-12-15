"""Reproduce the calendar path dependency with disposable, real empty-week inputs."""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

from aligned import calendar_source, environment, fresh_case, private_root

from scripts.profile_native_week_ab import digest, require, write


def reviewed_document(work):
    from test_earth_world_package_run_integration import (
        _remove_first_three_source_events,
        _server_state,
        get_season_point_awards_service,
    )

    from beta_engine.application.calendar_package_run_adapter import (
        CalendarPackageRunAdapter,
    )
    from beta_engine.domain.run_packages import canonical_hash

    server, _ = _server_state(work)
    _remove_first_three_source_events(server)
    awards = server.app.dependency_overrides[get_season_point_awards_service]()
    service = awards.calendar_service
    calendar = service.get_calendar(season="2000/2001").calendar
    document = CalendarPackageRunAdapter(service).build_document("2000/2001")
    body = document.model_dump(mode="json")
    source = body["provenance"].pop("source_calendar_fingerprint")
    require(
        source == canonical_hash(calendar.model_dump(mode="json")), "Wrong calendar"
    )
    (payload,) = body["entities"]
    path = payload["payload"]["metadata"].pop("persistence_path")
    require(path == str(service.calendar_registry_path), "Unexpected registry name")
    return {
        **calendar_source(work / "api.sqlite"),
        "canonical_source_calendar_fingerprint": source,
        "package_fingerprint": document.source_fingerprint,
        "all_other_package_fields_sha256": digest(body),
    }


def build(root):
    with fresh_case(root) as new:
        return reviewed_document(new / "fifa_earth")


def check(root, expected):
    private_root(root)
    sys.path.insert(0, str(Path.cwd() / "tests/application"))
    meta = environment(root, expected)
    with (
        tempfile.TemporaryDirectory(dir=root) as first,
        tempfile.TemporaryDirectory(dir=root) as second,
    ):
        a = build(Path(first))
        b = build(Path(second))
        retry = build(Path(first))
    require(a == retry, "Fresh run with same pathname failed to reproduce")
    for key in ("all_other_package_fields_sha256", "build_fingerprint"):
        require(a[key] == b[key], f"{key} unexpectedly changed")
    for key in ("path_sha256", "source_file_sha256", "package_fingerprint"):
        require(a[key] != b[key], f"{key} did not change")
    require(meta == environment(root, expected), "Checkout changed")
    write(
        root / "calendar-probe.json",
        {"metadata": meta, "first": a, "other_path": b, "fresh_retry": retry},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("commit")
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    check(args.directory, args.commit)
