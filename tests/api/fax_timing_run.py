"""GitHub Actions driver. Only pinned PR inputs or the same branch's own capture."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

BASE = "684cf199d713d007a8a84668ae5659be19bf85e9"
PACKAGE = "9d37897799cd5891af2baf410fc3d824aa106a81"
ORIGINALS = {
    "audit": (
        "native",
        16624681008,
        "31023aa79540d17b74e08bf6f4542052c8536f7e57bf23201423fe3e4d1b9917",
    ),
    "W6": (
        "probe",
        16623594875,
        "8086c1bf22102ba598d06fd7c372b2cc2edd130b8593878e1d3fd22b93cda1cc",
    ),
}


def api(path):
    return [
        "gh",
        "api",
        "repos/" + os.environ["GITHUB_REPOSITORY"] + "/actions/" + path,
    ]


def extract(target, case):
    target.parent.mkdir(parents=True, exist_ok=True)
    repo = os.environ["GITHUB_REPOSITORY"]
    if case in ORIGINALS:
        kind, artifact, digest = ORIGINALS[case]
        run = "48985392168"
        branch = "codex/fax-005-007-native"
        name = f"fax-{kind}-seven-{run}"
        prefix = "test_native_seven_editions0/"
    else:
        run = os.environ["CAPTURE_RUN"]
        assert run.isdecimal()
        branch = os.environ["GITHUB_REF_NAME"]
        name = f"fax-before-slot-{run}"
        items = json.loads(subprocess.check_output(api(f"runs/{run}/artifacts")))
        (item,) = [a for a in items["artifacts"] if a["name"] == name]
        artifact, digest = item["id"], item["digest"].removeprefix("sha256:")
        prefix = case + "/"
    source = json.loads(subprocess.check_output(api("runs/" + run)))
    assert (
        source["head_repository"]["full_name"] == repo
        and source["head_branch"] == branch
    )
    assert (
        source["event"] == "workflow_dispatch"
        and source["path"] == ".github/workflows/prealpha-fax-reference-preparation.yml"
    )
    if case in ORIGINALS:
        assert source["head_sha"] == BASE and repo == "Jasmetk0/squash-tour-beta"
    info = json.loads(subprocess.check_output(api(f"artifacts/{artifact}")))
    assert info["name"] == name and info["workflow_run"]["id"] == int(run)
    assert info["workflow_run"]["head_sha"] == source["head_sha"]
    with tempfile.TemporaryFile(dir=target.parent) as file:
        subprocess.run(api(f"artifacts/{artifact}/zip"), stdout=file, check=True)
        file.seek(0)
        actual = hashlib.file_digest(file, "sha256").hexdigest()
        assert actual == digest and info["digest"] == "sha256:" + actual
        print("ZIP verified", source["head_sha"], name, artifact, actual, flush=True)
        with zipfile.ZipFile(file) as archive:
            for entry in archive.infolist():
                if entry.filename.startswith(prefix) and not entry.is_dir():
                    dest = target / entry.filename.removeprefix(prefix)
                    assert dest.resolve().is_relative_to(target)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(entry) as src, dest.open("xb") as dst:
                        shutil.copyfileobj(src, dst)
    assert (target / "pair.db").is_file()


def compare(case, study):
    if case == "package":
        case = "W6"
        study = "package"
    scratch = Path(os.environ["RUNNER_TEMP"]).resolve()
    if case == "finish":
        extract(scratch / "probe/test_native_seven_editions0", "slot-5-8")
        return
    source = scratch / "original"
    extract(source, case)
    # The probe itself always comes from HEAD. Swap only the production tree.
    programs = {"B": Path.cwd() / "src"}
    if case == "audit":
        order = "B"
    elif study == "package":
        order = "APPA"
    elif study == "profile":
        assert case == "W6"
        order = "B"
    else:
        order = "ABBA"
    for label, revision in (("A", BASE), ("P", PACKAGE)):
        if label not in order:
            continue
        subprocess.run(["git", "fetch", "--depth=1", "origin", revision], check=True)
        folder = scratch / label
        folder.mkdir()
        if label == "A":
            # Extract only the immutable production source for A.
            with tempfile.TemporaryFile() as tar:
                subprocess.run(["git", "archive", BASE, "src"], stdout=tar, check=True)
                tar.seek(0)
                subprocess.run(
                    ["tar", "-xf", "-", "-C", str(folder)], stdin=tar, check=True
                )
        else:
            shutil.copytree(programs["A"], folder / "src")
            # These are the only two production files changed in #2097.
            for name in ("canonical_text.py", "repositories.py"):
                path = Path("src/beta_engine/infrastructure/db") / name
                (folder / path).write_bytes(
                    subprocess.check_output(["git", "show", revision + ":" + str(path)])
                )
        programs[label] = folder / "src"
    verified = []
    missed = []
    # Keep sampling and phase counters out of all four comparison legs.
    legs = [(label, study == "profile" and case != "audit") for label in order]
    if study == "compare":
        legs.append(("B", True))
    for label, profile in legs:
        with tempfile.TemporaryDirectory(dir=scratch) as dest:
            root = Path(dest) / "copy"
            shutil.copytree(source, root)
            print(
                "PROFILE" if profile else "MEASURE",
                label,
                case,
                programs[label],
                flush=True,
            )
            env = dict(os.environ, PYTHONPATH=str(programs[label]))
            env.pop("GH_TOKEN", None)
            result = subprocess.run(
                [
                    sys.executable,
                    "-u",
                    "-m",
                    "tests.api.fax_timing",
                    str(root),
                    case,
                    "profile" if profile else "plain",
                ],
                env=env,
                check=False,
                stdout=subprocess.PIPE,
                text=True,
            )
            print(result.stdout, flush=True)
            result.check_returncode()
            if case != "audit":
                (proof,) = [
                    line
                    for line in result.stdout.splitlines()
                    if line.startswith("VERIFIED ")
                ]
                verified.append(proof)
                assert proof == verified[0], verified
                target = "cold" if case == "W6" else case
                for line in result.stdout.splitlines():
                    if (
                        label == "B"
                        and line.startswith(f"CLIENT {target} ")
                        and line.endswith("TIMEOUT")
                    ):
                        missed.append((target, profile))
    assert not missed, f"Candidate missed HTTP limit (request, profiled) {missed}"


if __name__ == "__main__":
    compare(*sys.argv[1:])
