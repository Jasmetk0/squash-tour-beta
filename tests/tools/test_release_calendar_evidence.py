"""Adversarial guards for exact execution scope and retained calendar evidence."""
from __future__ import annotations

from copy import deepcopy
import codecs
import json
import os
import shutil
import subprocess
import sys
from xml.etree import ElementTree

import pytest

from tools.release_calendar_checks import validate_junit
from tools.release_calendar_evidence import validate_component
from tools.release_calendar_plan import COMPONENTS
from tools.release_evidence import artifact
from tests.tools.calendar_evidence_fixture import (
    SHA, component_fixture, emit, mutate_browser, save_report,
)


@pytest.mark.parametrize("identity", [
    "extension-saved", "extension-final-short-original", "extension-final-short-fork",
    "extension-final-w52", "extension-final-w61", "extension-final-best-one", "w80-browser",
])
def test_valid_synthetic_contract_is_readable_without_claiming_product_execution(tmp_path, identity):
    root, _ = component_fixture(tmp_path, identity)
    report = validate_component(root / "result.json", SHA)
    assert report["status"] == "passed"
    assert report["release_approved"] is False
    observed = report["verified_observations"]
    if identity == "w80-browser":
        assert observed["browser"]["final_observed_week"] == 6
        assert observed["browser"]["does_not_prove_all_80_browser_weeks"] is True
    else:
        assert observed["junit"]["executed_nodes"] == list(COMPONENTS[identity]["selectors"])


def test_downloaded_component_can_be_revalidated_at_another_evidence_directory(tmp_path):
    root, _ = component_fixture(tmp_path)
    copied = tmp_path / "downloaded"
    shutil.copytree(root, copied)
    assert validate_component(copied / "result.json", SHA)["tested_sha"] == SHA


@pytest.mark.parametrize("identity", ["w80-worker", "extension-final-w80"])
def test_worker_and_completed_w80_extension_require_independent_process_probe(tmp_path, identity):
    root, _ = component_fixture(tmp_path, identity, allow_missing_restart=True)
    with pytest.raises(ValueError, match="evidence roles"):
        validate_component(root / "result.json", SHA)


@pytest.mark.parametrize("change", [
    lambda r: r.update(tested_sha="a" * 40),
    lambda r: r.update(status="running"),
    lambda r: r.update(release_approved=True),
    lambda r: r.update(error="production command failed"),
    lambda r: r.update(failure="incomplete"),
    lambda r: r.update(component_id="unknown"),
    lambda r: r.update(row_id="full_backend"),
    lambda r: r["source_after"].update(tracked_and_untracked_source_clean=False),
    lambda r: r["source_after"].update(tested_sha="b" * 40),
    lambda r: r["configuration"]["calendar"].update(season_count=True),
    lambda r: r["environment"].update(windows_reference_verified=True),
    lambda r: r.update(execution_root="/recorded/source/evidence"),
    lambda r: r.update(finished_at_utc="2026-12-12T09:00:00+00:00"),
    lambda r: r.update(started_at_utc="2026-12-12T10:00:00"),
    lambda r: r["commands"].clear(),
    lambda r: r["commands"][0].update(returncode=True),
    lambda r: r["commands"][0].update(timed_out=True),
    lambda r: r["commands"][0].update(status="failed"),
    lambda r: r["commands"][0].update(timeout_seconds=99999),
    lambda r: r["commands"][0].update(cwd="/unrelated/source"),
    lambda r: r["commands"][0]["argv"].extend(["-k", "nothing"]),
    lambda r: r["commands"][0]["environment_overrides"].update(GITHUB_EVENT_NAME="pull_request"),
    lambda r: r["commands"][0]["environment_overrides"].update(PYTHONOPTIMIZE="1"),
    lambda r: r["commands"][0].update(finished_at_utc="2026-12-12T11:00:00+00:00"),
    lambda r: r["commands"][0].update(elapsed_seconds=float("nan")),
])
def test_report_claim_or_command_tampering_cannot_promote_a_row(tmp_path, change):
    root, report = component_fixture(tmp_path)
    change(report)
    save_report(root, report, rehash=False)
    with pytest.raises(ValueError):
        validate_component(root / "result.json", SHA)


def test_result_file_itself_cannot_be_a_symbolic_link(tmp_path):
    root, _ = component_fixture(tmp_path)
    real = root / "actual.json"
    (root / "result.json").rename(real)
    try:
        (root / "result.json").symlink_to(real.name)
    except OSError:
        pytest.skip("This OS does not grant symlink creation")
    with pytest.raises(ValueError, match="Symlink"):
        validate_component(root / "result.json", SHA)


@pytest.mark.parametrize("relative", ["../outside.json", "/outside.json", "C:/outside.json", "a/../input.json", "a\\input.json"])
def test_artifact_reference_cannot_escape_or_use_ambiguous_platform_paths(tmp_path, relative):
    root, report = component_fixture(tmp_path)
    report["artifacts"][0]["path"] = relative
    save_report(root, report, rehash=False)
    with pytest.raises(ValueError):
        validate_component(root / "result.json", SHA)


def test_changed_input_bytes_are_rejected_even_when_report_claims_pass(tmp_path):
    root, _ = component_fixture(tmp_path)
    with (root / "input.json").open("ab") as stream:
        stream.write(b" ")
    with pytest.raises(ValueError, match="Artifact bytes"):
        validate_component(root / "result.json", SHA)


@pytest.mark.parametrize("field", ["tested_sha", "component_id", "selectors", "configuration"])
def test_rehashed_input_cannot_change_pinned_scope(tmp_path, field):
    root, report = component_fixture(tmp_path)
    data = json.loads((root / "input.json").read_text(encoding="utf-8"))
    data[field] = "altered"
    emit(root / "input.json", data)
    save_report(root, report)
    with pytest.raises(ValueError):
        validate_component(root / "result.json", SHA)


def test_rehashed_copied_fixture_source_must_still_equal_the_tested_checkout(tmp_path):
    root, report = component_fixture(tmp_path)
    data = json.loads((root / "input.json").read_text(encoding="utf-8"))
    source = data["source_files"][0]
    copied = root / source["artifact"]["path"]
    copied.write_bytes(copied.read_bytes() + b"\n# altered after collection\n")
    source["artifact"] = artifact(root, copied)
    emit(root / "input.json", data)
    save_report(root, report)
    with pytest.raises(ValueError, match="Copied test or fixture source"):
        validate_component(root / "result.json", SHA)


def test_rehashed_source_inventory_cannot_omit_a_fixture_dependency(tmp_path):
    root, report = component_fixture(tmp_path)
    data = json.loads((root / "input.json").read_text(encoding="utf-8"))
    data["source_files"].pop()
    emit(root / "input.json", data)
    save_report(root, report)
    with pytest.raises(ValueError, match="source-copy inventory"):
        validate_component(root / "result.json", SHA)


def test_manifest_cannot_omit_a_referenced_log_or_repeat_an_artifact(tmp_path):
    root, report = component_fixture(tmp_path)
    original = deepcopy(report["artifacts"])
    report["artifacts"] = [r for r in original if r["path"] != "main.log"]
    save_report(root, report, rehash=False)
    with pytest.raises(ValueError, match="manifest"):
        validate_component(root / "result.json", SHA)
    report["artifacts"] = [*original, original[0]]
    save_report(root, report, rehash=False)
    with pytest.raises(ValueError, match="Duplicate"):
        validate_component(root / "result.json", SHA)


def test_rehashed_non_database_fixture_is_not_retained_sqlite_proof(tmp_path):
    root, report = component_fixture(tmp_path)
    (root / "pytest/case0/synthetic.sqlite").write_bytes(b"not a database")
    save_report(root, report)
    with pytest.raises(ValueError, match="not SQLite"):
        validate_component(root / "result.json", SHA)


@pytest.mark.parametrize("mutation", ["skip", "fail", "error", "missing", "extra", "duplicate", "wrong-name", "wrong-count", "top-failure"])
def test_rehashed_junit_requires_every_exact_node_and_zero_skips(tmp_path, mutation):
    root, report = component_fixture(tmp_path, "extension-saved")
    document = ElementTree.fromstring((root / "junit.xml").read_bytes())
    suite = document.find("testsuite")
    cases = suite.findall("testcase")
    if mutation in {"skip", "fail", "error"}:
        tag = {"skip": "skipped", "fail": "failure", "error": "error"}[mutation]
        ElementTree.SubElement(cases[0], tag)
    elif mutation == "missing":
        suite.remove(cases[0])
        suite.set("tests", str(len(cases) - 1))
    elif mutation == "extra":
        ElementTree.SubElement(suite, "testcase", classname="unrelated", name="test_other", time="0")
        suite.set("tests", str(len(cases) + 1))
    elif mutation == "duplicate":
        cases[1].set("classname", cases[0].get("classname"))
        cases[1].set("name", cases[0].get("name"))
    elif mutation == "wrong-name":
        cases[0].set("name", "test_smoke_only")
    elif mutation == "wrong-count":
        suite.set("tests", "100")
    else:
        document.set("failures", "1")
    emit(root / "junit.xml", ElementTree.tostring(document, encoding="utf-8"))
    save_report(root, report)
    with pytest.raises(ValueError):
        validate_component(root / "result.json", SHA)


def test_junit_rejects_entity_declarations_before_xml_parsing(tmp_path):
    path = tmp_path / "report.xml"
    path.write_bytes(b'<!DOCTYPE testsuite [<!ENTITY x "x">]><testsuite/>')
    with pytest.raises(ValueError, match="declarations"):
        validate_junit(path, ["tests/api/example.py::test_case"])


@pytest.mark.parametrize(("encoding", "bom"), [
    ("utf-16-le", codecs.BOM_UTF16_LE),
    ("utf-16-be", codecs.BOM_UTF16_BE),
    ("utf-32-le", codecs.BOM_UTF32_LE),
    ("utf-32-be", codecs.BOM_UTF32_BE),
])
@pytest.mark.parametrize("with_bom", [False, True])
def test_rehashed_alternate_encoding_cannot_hide_junit_declarations(
        tmp_path, encoding, bom, with_bom):
    root, report = component_fixture(tmp_path, "extension-saved")
    path = root / "junit.xml"
    body = path.read_text(encoding="utf-8").split("?>", 1)[1]
    body = body.replace("</testsuite>", "<system-out>&fixture;</system-out></testsuite>")
    label = "UTF-16" if encoding.startswith("utf-16") else "UTF-32"
    document = (
        f'<?xml version="1.0" encoding="{label}"?>\n'
        '<!DOCTYPE testsuites [<!ENTITY fixture "harmless validator fixture">]>\n'
        + body
    )
    raw = (bom if with_bom else b"") + document.encode(encoding)
    assert b"<!DOCTYPE" not in raw and b"<!ENTITY" not in raw
    path.write_bytes(raw)
    save_report(root, report)
    with pytest.raises(ValueError, match="UTF-8"):
        validate_component(root / "result.json", SHA)


def test_genuine_pytest_utf8_junit_is_accepted(tmp_path):
    case = tmp_path / "test_junit_source.py"
    case.write_text(
        'def test_pass():\n'
        '    print("běžný UTF-8 výstup")\n'
        '    assert 2 + 2 == 4\n',
        encoding="utf-8",
    )
    config = tmp_path / "pytest.ini"
    config.write_text("[pytest]\n", encoding="utf-8")
    path = tmp_path / "genuine-pytest.xml"
    environment = os.environ.copy()
    for variable in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
        environment.pop(variable, None)
    environment["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    environment["PYTHONIOENCODING"] = "utf-8"
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-c", str(config),
         "--rootdir", str(tmp_path), "--confcutdir", str(tmp_path),
         "-o", "junit_logging=all", "--junitxml", str(path), str(case)],
        cwd=tmp_path, env=environment, capture_output=True, encoding="utf-8", timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "běžný UTF-8 výstup" in path.read_text(encoding="utf-8")
    assert validate_junit(path, ["test_junit_source.py::test_pass"]) == {
        "executed_nodes": ["test_junit_source.py::test_pass"],
        "passed": 1, "failed": 0, "skipped": 0, "errors": 0,
    }


@pytest.mark.parametrize("change", [
    lambda r: r.update(players=8),
    lambda r: r.update(W=52),
    lambda r: r.update(offset=1),
    lambda r: r.update(success=False),
    lambda r: r.update(backend_pids=[1001, 1001]),
    lambda r: r.update(backend_pids=[1001]),
    lambda r: r.update(backend_pids=[True, 2002]),
    lambda r: r["operations"].pop(),
    lambda r: r["operations"][1].update(operation="Review Week Transition"),
    lambda r: r["preview_seconds"].pop(),
    lambda r: r["phase_seconds"].pop(),
    lambda r: r["phase_seconds"][0].update(manual_save_and_saved_inspection=90.01),
    lambda r: r["save_observations"].pop(),
    lambda r: r["save_observations"][1].update(saved_head=r["save_observations"][0]["saved_head"]),
    lambda r: r["save_observations"][0].update(method="assumed"),
    lambda r: r.update(last_saved_head="unrelated"),
    lambda r: r.update(last_tour_fingerprint=None),
    lambda r: r.update(ranking_rows=[]),
    lambda r: r.update(total_seconds=1081),
    lambda r: r.update(total_seconds=200),
])
def test_rehashed_browser_summary_cannot_shrink_or_fabricate_required_scope(tmp_path, change):
    root, report = component_fixture(tmp_path, "w80-browser")
    mutate_browser(root, report, change)
    with pytest.raises(ValueError):
        validate_component(root / "result.json", SHA)


def test_browser_prepared_fixture_and_unrecorded_failure_cannot_pass(tmp_path):
    root, report = component_fixture(tmp_path, "w80-browser")
    report["commands"][0]["argv"].append("--prepared")
    save_report(root, report, rehash=False)
    with pytest.raises(ValueError, match="planned command"):
        validate_component(root / "result.json", SHA)
    report["commands"][0]["argv"].pop()
    save_report(root, report)
    emit(root / "browser/failure.json", {"traceback": "late browser failure"})
    with pytest.raises(ValueError, match="failure artifact"):
        validate_component(root / "result.json", SHA)


def test_browser_progress_cannot_disagree_with_final_report_after_rehash(tmp_path):
    root, report = component_fixture(tmp_path, "w80-browser")
    progress = json.loads((root / "browser/progress.json").read_text(encoding="utf-8"))
    progress["last_saved_head"] = "other-head"
    emit(root / "browser/progress.json", progress)
    save_report(root, report)
    with pytest.raises(ValueError, match="progress and final"):
        validate_component(root / "result.json", SHA)


def test_browser_missing_chromium_or_screenshot_is_not_success(tmp_path):
    root, report = component_fixture(tmp_path, "w80-browser")
    report["commands"][0]["environment_overrides"].pop("CHROME_BIN")
    save_report(root, report, rehash=False)
    with pytest.raises(ValueError, match="browser executable"):
        validate_component(root / "result.json", SHA)
    report["commands"][0]["environment_overrides"]["CHROME_BIN"] = "/usr/bin/google-chrome"
    (root / "browser/official-week6-cs.png").unlink()
    save_report(root, report)
    with pytest.raises(ValueError, match="required artifacts"):
        validate_component(root / "result.json", SHA)
