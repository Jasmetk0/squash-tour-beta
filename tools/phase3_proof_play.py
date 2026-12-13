"""HTTP costs on private copies of one small real #2176 prefix. No uploaded state."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

from tests.api.test_calendar_global_slots import ready
from tests.api.test_calendar_tour_flow import command
from tests.api.test_gen2_edition_proof import _digest, _issue, _layout, _migrate
from tests.api.test_gen2_internal import TOUR, call, gen2_save, invoke, serve
from tests.api.test_saved_revision_history_api import ApiServer

OPTIONS = ("--run", "run", "--branch", "branch")


def timed(report, key, function, *args):
    start = perf_counter()
    value = function(*args)
    report[key] = perf_counter() - start
    return value


def transition(url, view, report):
    payload = command(view, "transition", name="play-after-read")
    preview = timed(report, "preview", call, "POST", url + "/preview", 200, payload)
    result = timed(report, "execute", call, "POST", url + "/execute?include_inspection=true", 201, {
        "command": payload, "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": True,
    })
    draft = result["inspection"]
    assert not draft["saved"] and call("GET", url, 200) == draft
    head = timed(report, "save", gen2_save, url, draft)
    saved = timed(report, "after_save", call, "GET", url, 200)
    assert saved["saved"] and saved["saved_head_revision_id"] == head
    for key in ("checkpoint_fingerprint", "edition_evidence", "contributions"):
        assert draft[key] == saved[key]
    return saved


def trial(root, source, digest, label):
    root.mkdir(mode=0o700)
    proof, path = _layout(root)
    shutil.copyfile(source, path)
    assert _digest(path) == digest
    report = dict(arm=label, input=digest, issue=0.0)

    def launch(*args):
        return [sys.executable, "-m", "beta_engine.experiment_gen2.verified_admin",
                *map(str, args), "--key", str(proof.key), "--proof", str(proof.proof)]

    with_proof = label.startswith("P")
    started = perf_counter()
    if with_proof:
        issued = timed(report, "issue", _issue, proof, path)
        assert _digest(path) == digest
    for index in (1, 2):
        before = perf_counter()
        with serve(path, *OPTIONS, launcher=launch if with_proof else invoke) as (base, _):
            current = call("GET", base + TOUR, 200)
            report[f"open_get_{index}"] = perf_counter() - before
            if with_proof:
                assert current["saved_head_revision_id"] == issued["head"]
            if index == 1:
                initial = current
                assert timed(report, "warm_get", call, "GET", base + TOUR, 200) == current
            else:
                assert current == initial
                saved = transition(base + TOUR, current, report)
    before = perf_counter()
    with serve(path, *OPTIONS) as (base, _):
        reopened = call("GET", base + TOUR, 200)
        report["restart"] = perf_counter() - before
        assert saved["draft_version"] == 1 and reopened == {**saved, "draft_version": 0}
    report["through_restart"] = perf_counter() - started
    before = perf_counter()
    audit = subprocess.run(invoke("audit", path, *OPTIONS), text=True, capture_output=True, timeout=120)
    report["audit"] = perf_counter() - before
    assert audit.returncode == 0, audit.stderr
    replayed = json.loads(audit.stdout)
    assert replayed["head"] == saved["saved_head_revision_id"]
    assert replayed["steps"] == replayed["revisions"] == 6 and replayed["anchor"] == "not-used"
    report["through_audit"] = perf_counter() - started
    print("PROOF_PLAY", json.dumps(report), flush=True)
    # A live HTTP Save allocates a new UUID. Check its exact identity in each replay
    # and compare the sporting state, ranking and closed contributions across trials.
    return initial, tuple(saved[k] for k in ("checkpoint_fingerprint", "state",
                                             "edition_evidence", "contributions"))


def main(root):
    native = root / "ready.sqlite"
    with ApiServer(database_url=f"sqlite:///{native}") as admin:
        ready(admin)
    source = root / "published.sqlite"
    _migrate(native, source)
    digest = _digest(source)
    expected = None
    for label in ("S1", "P1", "P2", "S2"):
        observed = trial(root / label, source, digest, label)
        if expected is not None:
            assert observed == expected
        expected = observed
    assert _digest(source) == digest
    print("PROOF_PLAY_VERIFIED", digest, flush=True)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="gen2-private-") as directory:
        main(Path(directory))
