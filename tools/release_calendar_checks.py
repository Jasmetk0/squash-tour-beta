"""Strict readers for calendar acceptance output; fixtures never certify a release."""
from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
from datetime import datetime
import json
import math
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import shutil
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from tools.release_evidence import artifact, json_digest

HASH = re.compile(r"[0-9a-f]{64}\Z")
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
SQLITE_SIGNATURE = b"SQLite format 3\x00"
BRACKET_OPERATIONS = (
    "Review applications", "Review approval", "Review draw",
    "Review Next Slot", "Review Next Slot", "Review Next Slot", "Review results",
)
BROWSER_OPERATIONS = (
    "Review Tour initialization", "Review new Edition", "Review new Edition",
    "Review Week Transition", "Review Week Transition",
    *BRACKET_OPERATIONS, "Review Week Transition",
    *BRACKET_OPERATIONS, "Review Week Transition",
)


def require(condition: object, reason: str) -> None:
    if not condition:
        raise ValueError(reason)


def mapping(value: object, reason: str) -> dict:
    require(type(value) is dict, reason)
    return value


def sequence(value: object, reason: str) -> list:
    require(type(value) is list, reason)
    return value


def nonempty(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def check_fields(report: dict, expected: dict) -> None:
    for key, value in expected.items():
        require(key in report and json_digest(report[key]) == json_digest(value),
                "Evidence observation differs: " + key)


def seconds(value: object, reason: str) -> float:
    require(type(value) in (int, float) and math.isfinite(value) and value >= 0, reason)
    return float(value)


def timestamp(value: object) -> datetime:
    require(isinstance(value, str), "Missing execution timestamp")
    parsed = datetime.fromisoformat(value)
    require(parsed.tzinfo is not None, "Execution timestamp lacks timezone")
    return parsed


def relative_path(value: object) -> str:
    require(nonempty(value), "Missing artifact path")
    path = PurePosixPath(value)
    require(not path.is_absolute() and not PureWindowsPath(value).is_absolute()
            and not PureWindowsPath(value).drive and "\\" not in value,
            "Artifact path must be portable and relative")
    require(path.as_posix() == value and ".." not in path.parts
            and value != ".", "Artifact path is not canonical")
    return value


def checked_artifact(root: Path, value: object) -> dict:
    reference = mapping(value, "Malformed artifact reference")
    path = relative_path(reference.get("path"))
    require(type(reference.get("bytes")) is int and reference["bytes"] >= 0,
            "Artifact size is not an integer")
    observed = artifact(root, Path(path))
    require(observed == reference, "Artifact bytes, length or reference fields changed")
    return observed


def read_json(root: Path, reference: object) -> object:
    checked = checked_artifact(root, reference)
    return json.loads((root / checked["path"]).read_text(encoding="utf-8"))


@contextmanager
def sqlite_evidence_copy(root: Path, database: dict, manifest: dict):
    """Keep retained SQLite and optional WAL/SHM bytes sealed across repeated reads."""
    main = checked_artifact(root, database)
    require(manifest.get(main["path"]) == main, "SQLite database is absent from manifest")
    references = [main]
    for suffix in ("-wal", "-shm"):
        name = main["path"] + suffix
        if name in manifest:
            reference = checked_artifact(root, manifest[name])
            require(reference["path"] == name, "SQLite companion path differs")
            references.append(reference)
        else:
            original = root / name
            require(not original.exists() and not original.is_symlink(),
                    "Unmanifested SQLite companion")
    try:
        with TemporaryDirectory(prefix="acceptance-sqlite-") as directory:
            destination = Path(directory)
            for reference in references:
                shutil.copyfile(root / reference["path"], destination / Path(reference["path"]).name)
            yield destination / Path(main["path"]).name
    finally:
        for reference in references:
            checked_artifact(root, reference)


def testcase_identity(node: str) -> tuple[str, str]:
    parts = node.split("::")
    require(len(parts) >= 2 and parts[0].endswith(".py"), "Invalid planned pytest node")
    return (".".join([parts[0][:-3].replace("/", "."), *parts[1:-1]]), parts[-1])


def _counter_attribute(suite: ElementTree.Element, key: str, expected: int) -> None:
    value = suite.get(key)
    require(value is not None and value.isdigit() and int(value) == expected,
            "JUnit " + key + " counter is inconsistent")


def _read_junit_document(path: Path) -> ElementTree.Element:
    with path.open("rb") as stream:
        raw = stream.read(8_000_001)
    require(len(raw) <= 8_000_000, "JUnit report exceeds bounded parser size")
    # pytest emits UTF-8. Match declarations in the same representation we parse;
    # BOM-less UTF-16/32 can otherwise hide them behind NUL bytes.
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError("JUnit report must be UTF-8") from error
    require("\x00" not in text, "JUnit report must be UTF-8")
    upper = text.upper()
    require("<!DOCTYPE" not in upper and "<!ENTITY" not in upper,
            "JUnit declarations are not accepted")
    document = ElementTree.fromstring(text, parser=ElementTree.XMLParser(encoding="utf-8"))
    require(document.tag in {"testsuite", "testsuites"}, "Unexpected JUnit root")
    return document


def _validate_junit_identities(
    cases: list[ElementTree.Element], selectors: tuple[str, ...] | list[str],
) -> None:
    actual = [(case.get("classname"), case.get("name")) for case in cases]
    expected = [testcase_identity(node) for node in selectors]
    require(len(set(expected)) == len(expected), "Duplicate planned test nodes")
    require(Counter(actual) == Counter(expected), "JUnit exact executed nodes differ")
    require(len(set(actual)) == len(actual), "JUnit repeats an executed testcase")


def _require_successful_junit(element: ElementTree.Element) -> None:
    require(not any(list(element.iter(name)) for name in ("error", "failure", "skipped")),
            "JUnit contains a skipped or unsuccessful testcase")


def _validate_junit_root_counters(document: ElementTree.Element, tests: int) -> None:
    if document.tag != "testsuites":
        return
    for key, count in (("tests", tests), ("errors", 0), ("failures", 0), ("skipped", 0)):
        if key in document.attrib:
            _counter_attribute(document, key, count)


def _validate_junit_suite_counters(suite: ElementTree.Element) -> None:
    _counter_attribute(suite, "tests", len(list(suite.iter("testcase"))))
    for key in ("errors", "failures", "skipped"):
        _counter_attribute(suite, key, 0)


def _validate_junit_cases(cases: list[ElementTree.Element]) -> None:
    for case in cases:
        _require_successful_junit(case)
        seconds(float(case.get("time", "0")), "Invalid JUnit duration")


def validate_junit(path: Path, selectors: tuple[str, ...] | list[str]) -> dict:
    document = _read_junit_document(path)
    suites = list(document.iter("testsuite"))
    require(bool(suites), "JUnit contains no test suite")
    cases = list(document.iter("testcase"))
    require(bool(cases), "JUnit contains no executed testcase")
    _validate_junit_identities(cases, selectors)
    _require_successful_junit(document)
    _validate_junit_root_counters(document, len(cases))
    for suite in suites:
        _validate_junit_suite_counters(suite)
    _validate_junit_cases(cases)
    return {"executed_nodes": list(selectors), "passed": len(cases),
            "failed": 0, "skipped": 0, "errors": 0}


def check_signature(path: Path, signature: bytes, reason: str) -> None:
    with path.open("rb") as stream:
        require(stream.read(len(signature)) == signature, reason)


def _browser_operation_values(report: dict) -> None:
    for key in ("operations", "phase_seconds", "preview_seconds"):
        rows = sequence(report.get(key), "Browser omits " + key)
        labels = [mapping(row, "Malformed browser operation").get("operation") for row in rows]
        require(labels == list(BROWSER_OPERATIONS), "Browser operation sequence is incomplete")
    for row in report["operations"]:
        seconds(row.get("seconds"), "Invalid browser operation duration")
    for row in report["preview_seconds"]:
        seconds(row.get("seconds"), "Invalid browser preview duration")
    for row in report["phase_seconds"]:
        seconds(row.get("preview_http"), "Invalid browser phase duration")
        seconds(row.get("commit_and_live_inspection"), "Invalid browser commit duration")
        saved = row.get("manual_save_and_saved_inspection")
        if row["operation"] in {"Review applications", "Review approval"}:
            require(saved is None, "Browser staged operation unexpectedly claims Save")
        else:
            require(seconds(saved, "Missing browser Save duration") <= 90,
                    "Browser exceeded its unchanged 90-second Save budget")


def _browser_save_values(report: dict) -> None:
    observations = sequence(report.get("save_observations"), "Missing browser Save observations")
    require(len(observations) == 17, "Browser does not prove all 17 explicit Saves")
    heads = []
    for row in observations:
        row = mapping(row, "Malformed browser Save")
        head = row.get("saved_head")
        require(nonempty(head), "Browser Save omits Saved identity")
        require(row.get("method") in {"full-payload continuity", "independent GET"},
                "Unrecognized browser Save verification")
        heads.append(head)
    require(len(set(heads)) == len(heads), "Browser Save identities repeat")
    require(report.get("last_saved_head") == heads[-1], "Browser final Saved HEAD differs")
    for key in ("last_checkpoint_fingerprint", "last_tour_fingerprint"):
        require(isinstance(report.get(key), str) and HASH.fullmatch(report[key]),
                "Browser omits final state fingerprints")


def _read_browser_artifacts(root: Path, files: dict[str, dict]) -> tuple[dict, dict, dict]:
    def read(name: str) -> dict:
        return mapping(read_json(root, files["browser/" + name]), "Malformed browser JSON")

    required = {
        "evidence.json", "fixture.json", "progress.json", "tour.sqlite",
        "backend.log", "frontend.log", "official-week6.png", "official-week6-cs.png",
    }
    require({"browser/" + name for name in required} <= files.keys(),
            "Browser required artifacts are missing")
    require(not (root / "browser/failure.json").exists(), "Browser failure artifact exists")
    return read("evidence.json"), read("fixture.json"), read("progress.json")


def _browser_fixture_values(report: dict, fixture: dict, progress: dict) -> None:
    for value in (report, fixture, progress):
        require((value.get("players"), value.get("W"), value.get("offset")) == (1000, 80, 80),
                "Browser population or calendar differs")
        seconds(value.get("fixture_seconds"), "Missing fixture preparation duration")
    require(report.get("success") is True, "Browser did not complete successfully")
    require(fixture.get("operations") == [], "Browser fixture is not a fresh pre-Tour input")
    require(report["fixture_seconds"] == fixture["fixture_seconds"] == progress["fixture_seconds"],
            "Browser fixture identities differ")


def _browser_progress_values(report: dict, progress: dict) -> None:
    for key in (
        "operations", "preview_seconds", "phase_seconds", "save_observations",
        "last_saved_head", "last_checkpoint_fingerprint", "last_tour_fingerprint",
        "backend_pids", "restart_ready_seconds",
    ):
        require(progress.get(key) == report.get(key), "Browser progress and final evidence differ")


def _browser_process_values(report: dict) -> list[int]:
    pids = sequence(report.get("backend_pids"), "Missing browser process identities")
    require(len(pids) == 2 and all(type(pid) is int and pid > 0 for pid in pids)
            and len(set(pids)) == 2, "Browser did not prove distinct backend processes")
    seconds(report.get("restart_ready_seconds"), "Missing browser restart duration")
    require(seconds(report.get("total_seconds"), "Missing browser total duration") <= 1080,
            "Browser exceeded its unchanged 18-minute command budget")
    return pids


def _browser_ranking_values(report: dict) -> None:
    ranks = sequence(report.get("ranking_rows"), "Missing actual browser ranking")
    require(bool(ranks), "Browser ranking is empty")
    ids = [mapping(row, "Malformed browser ranking row").get("player_id") for row in ranks]
    require(all(nonempty(identity) for identity in ids) and len(ids) == len(set(ids)),
            "Browser ranking player identities are invalid")


def validate_browser(root: Path, files: dict[str, dict]) -> dict:
    report, fixture, progress = _read_browser_artifacts(root, files)
    _browser_fixture_values(report, fixture, progress)
    _browser_progress_values(report, progress)
    _browser_operation_values(report)
    _browser_save_values(report)
    pids = _browser_process_values(report)
    _browser_ranking_values(report)
    for name in ("official-week6.png", "official-week6-cs.png"):
        check_signature(root / "browser" / name, PNG_SIGNATURE, "Browser screenshot is not PNG")
    check_signature(root / "browser/tour.sqlite", SQLITE_SIGNATURE, "Browser database is not SQLite")
    return {
        "players": 1000, "weeks_per_year": 80, "season_start_year_week": 80,
        "final_observed_week": 6, "operations": len(BROWSER_OPERATIONS),
        "explicit_saves": 17, "backend_pids": pids,
        "last_saved_head": report["last_saved_head"],
        "total_seconds": report["total_seconds"],
        "basis": "pinned_executed_browser_assertions_and_retained_artifacts",
        "does_not_prove_all_80_browser_weeks": True,
    }
