from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from tests.support.fax_reference import (  # noqa: E402
    FAX_REFERENCE_V1_SOURCE_TREE_HASH,
    FaxReferenceSource,
    copy_reference_source,
    make_disposable_source,
    compute_source_tree_hash,
)


@pytest.fixture
def fax_reference_source(tmp_path: Path) -> FaxReferenceSource:
    """Read-only, isolated projection of the one canonical built-in FAX source."""
    reference = copy_reference_source(repository_root=ROOT, destination=tmp_path / "fax-reference-v1")
    assert reference.source_tree_hash == FAX_REFERENCE_V1_SOURCE_TREE_HASH
    yield reference
    assert compute_source_tree_hash(reference.root) == FAX_REFERENCE_V1_SOURCE_TREE_HASH


@pytest.fixture
def disposable_fax_source(fax_reference_source: FaxReferenceSource, tmp_path: Path) -> Path:
    """Writable temporary source derived from, never aliased to, the reference."""
    return make_disposable_source(fax_reference_source, tmp_path / "fax-editable")


def _pull_request_changed_test_paths() -> set[str] | None:
    """Return a narrow selection only for added or modified test modules."""
    if os.environ.get("GITHUB_EVENT_NAME") != "pull_request":
        return None
    event_path = os.environ.get("GITHUB_EVENT_PATH")
    if not event_path:
        return None
    try:
        event = json.loads(Path(event_path).read_text(encoding="utf-8"))
        base_sha = event["pull_request"]["base"]["sha"]
    except (OSError, KeyError, json.JSONDecodeError, TypeError):
        return None

    if not isinstance(base_sha, str) or re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", base_sha) is None:
        return None

    present = subprocess.run(
        ["git", "cat-file", "-e", f"{base_sha}^{{commit}}"],
        cwd=ROOT,
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if present.returncode != 0:
        subprocess.run(
            ["git", "fetch", "--no-tags", "--depth=1", "origin", base_sha],
            cwd=ROOT,
            check=True,
        )

    changed = subprocess.run(
        ["git", "diff", "--name-status", "--no-renames", "-z", base_sha, "HEAD", "--"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        encoding="utf-8",
        errors="surrogateescape",
    ).stdout
    return _test_only_change_paths(changed)


def _test_only_change_paths(changed: str) -> set[str] | None:
    """Any change outside a regular test module requires the normal selection."""
    records = changed.split("\0")
    if records.pop() != "" or len(records) % 2:
        return None
    paths = set()
    for status, path in zip(records[::2], records[1::2], strict=True):
        if (status not in {"A", "M"} or not path.startswith("tests/")
                or not path.endswith(".py") or not Path(path).name.startswith("test_")):
            return None
        paths.add(path)
    return paths or None

def pytest_collection_modifyitems(config, items):
    # Explicit acceptance invocations retain exactly the selection they request.
    if config.args_source == pytest.Config.ArgsSource.ARGS:
        return
    changed_tests = _pull_request_changed_test_paths()
    if changed_tests is None:
        return

    selected = []
    deselected = []
    for item in items:
        try:
            rel = item.path.resolve().relative_to(ROOT).as_posix()
        except ValueError:
            deselected.append(item)
            continue
        (selected if rel in changed_tests else deselected).append(item)

    # A source/browser-only PR (or smoke-only module) can have no changed
    # pr_critical tests. Keep the real critical baseline in that case rather
    # than turning a healthy PR into pytest's "no tests selected" exit 5.
    if (config.option.markexpr == "pr_critical"
            and not any(item.get_closest_marker("pr_critical") for item in selected)):
        return

    if deselected:
        config.hook.pytest_deselected(items=deselected)
    items[:] = selected
