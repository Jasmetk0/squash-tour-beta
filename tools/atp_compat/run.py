"""Local-only backend compatibility checks. See README.md for pinned companion checkouts."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
PINS = {
    "base": "c0adda32e6f395b9d2a374657316fba438ca16db",
    "rng": "640fc6125fe6e09f2db79ba819ecd2d5e71cbfb0",
    "port": "9eafc4db30057f0984fad44b055e84eb2251a76f",
    "wc": "e58230cadc415890d3933dd73429f54d79fd4e76",
    "night": "cb57c43469df0fa353aaba56705e214290db8adb",
}
RNG_TESTS = (
    "tests/experiment_gen2/test_gen2_v3_contracts.py",
    "tests/support/gen2_legacy_rng.py",
    "tests/experiment_gen2/test_gen2_legacy_saved_rng.py",
    "tests/experiment_gen2/test_gen2_sport_rng_v3.py",
)
TRANSFER = "tools/rng_v3/accept_transfer.py"
WC_TESTS = (
    "tests/experiment_gen2/test_gen2_wc_reserve_authority_v2_boundaries.py",
    "tests/experiment_gen2/test_gen2_wc_reserve_authority_v2_lifecycle.py",
    "tests/api/test_gen2_wc_reserve_authority_v2_e2e.py",
    "tests/api/test_gen2_ordinary_template_carry.py::test_archived_preseason_uses_the_lifecycle_stream_when_present",
)


def verify(repo, sha):
    assert (repo / ".git").exists(), repo
    git = ["git", "-C", str(repo)]
    assert subprocess.check_output(git + ["rev-parse", "HEAD"], text=True).strip() == sha
    subprocess.run(git + ["diff", "--exit-code", "--quiet", "HEAD"], check=True)
    print("Verified", repo, sha, flush=True)


def isolated_checkout(tmp, sha):
    verify(Path.cwd(), sha)
    work = tmp / "atp"
    subprocess.run(["git", "init", "-q", work], check=True)
    subprocess.run(["git", "-C", work, "fetch", "-q", "--depth=1", Path.cwd().as_uri(), sha], check=True)
    subprocess.run(["git", "-C", work, "checkout", "-q", "--detach", sha], check=True)
    inputs = work / ".checks"
    inputs.mkdir()
    for name, pin in PINS.items():
        repo = Path.cwd() / ".checks" / name
        verify(repo, pin)
        (inputs / name).symlink_to(repo, target_is_directory=True)
    return work


def install_inputs(work, transfers):
    def copy(name, relative):
        target = work / relative
        assert not target.exists(), target
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(work / ".checks" / name / relative, target)

    copy("night", TRANSFER)
    for path in RNG_TESTS:
        copy("rng", path)
    if transfers:
        fixtures = Path("tests/fixtures/gen2_legacy_rng")
        shutil.copytree(work / ".checks/rng" / fixtures, work / fixtures)


def run(args, tmp):
    work = isolated_checkout(tmp, args.atp)
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("G2_", "SQUASH_GEN2_", "PYTEST_", "TEST_RNG_"))}
    env.update(PYTHONPATH=".:src", PYTHONHASHSEED="0", PYTHONDONTWRITEBYTECODE="1",
               RUNNER_TEMP=str(tmp), PYTHONOPTIMIZE="0")
    failures = []

    def step(label, *cmd, required=False):
        start = time.monotonic()
        print("Starting", label, flush=True)
        status = subprocess.run([sys.executable, "-B", "-u", *cmd], cwd=work, env=env)
        print(label, "exit", status.returncode, "seconds", round(time.monotonic() - start, 2), flush=True)
        if required:
            status.check_returncode()
        if status.returncode:
            failures.append(label)
        return status.returncode == 0

    saved = (args.saved or args.paired) and step("ATP W9 Draw", HERE / "save.py")
    if saved and args.paired:
        step("ATP-only W9 backup through W11 and root Replay", HERE / "resume.py", "--control", required=True)
    step("RNG + Portable", HERE / "compose.py", required=True)
    step("WC and both edition boundaries", HERE / "reserves.py", required=True)
    install_inputs(work, args.transfers)
    pytest = ("-m", "pytest", "-vv", "--tb=short", "--durations=4")
    step("Signed fixture after advancing the parent", *pytest,
         "tests/experiment_gen2/test_gen2_v3_contracts.py::test_used_parent_does_not_change_frozen_v3_fixture")
    step("Archived ATP v3 import", *pytest, TRANSFER + "::test_w52_v3_archived_main_transfer")
    step("WC lifecycle and stream boundary", *pytest, *WC_TESTS)
    step("Portable streamed verification", *pytest,
         "tests/experiment_gen2/test_gen2_portable_stream_verification.py")
    if saved:
        step("W9 imported Draw through W11 and root Replay", HERE / "resume.py",
             "--compare" if args.paired else "--import")
    if args.transfers:
        step("Historical and cohort transfers", *pytest,
             TRANSFER + "::test_historical_fork_transfer_before_continuation",
             TRANSFER + "::test_v3_cohort_fork_transfer_before_continuation")
    if failures:
        raise SystemExit(f"FAILED groups: {failures}")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--atp", required=True, help="Full SHA of the candidate in the current directory")
    parser.add_argument("--saved", action="store_true", help="Save a Q31 Draw before composition and import it after")
    parser.add_argument("--paired", action="store_true", help="Include --saved and an ATP-only control on SQLite backup")
    parser.add_argument("--transfers", action="store_true", help="Also test legacy and v3 cohort forks")
    with tempfile.TemporaryDirectory(prefix="atp-compat-") as directory:
        run(parser.parse_args(), Path(directory).resolve())
