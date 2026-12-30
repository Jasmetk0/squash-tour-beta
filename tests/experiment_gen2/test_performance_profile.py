"""One profile sets many switches, never against an explicit one, and changes no career."""

import json
import logging
import os
import re
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

from beta_engine.experiment_gen2 import performance_profile as profile

ROOT = Path(__file__).resolve().parents[2]
FAST = {
    "ARCHIVE_FACTS": "1", "ARCHIVE_READERS": "load", "COMPACT_HISTORY": "1", "COMPLETED_RESULT_REUSE": "1", "CONTENT_GUARD": "1",
    "CPP_CANONICAL": "on", "CPP_WEEK_COMPOSITION": "1", "DRAW_PLAN_REUSE": "1", "ENTRY_EVIDENCE_REUSE": "1",
    "FINALS_AHEAD": "1", "HISTORY_ON_DEMAND": "1", "MATCH_WORKERS": "1", "NATIVE_MATCH_RNG": "1",
    "PREPARED_APPLICATION_REUSE": "1", "SAVED_READER": "1", "SHARED_FIELD_SETS": "1", "STEP_GC_PAUSE": "1",
    "TERMINAL_DIGEST_REUSE": "1", "THREADED_DEFLATE": "1", "VERIFIED_HEADS": "process", "WEEK_TEXT_REUSE": "1",
}


def _full(short):
    return {profile.PREFIX + name: value for name, value in short.items()}


def _short(environ):
    return {name.removeprefix(profile.PREFIX): value for name, value in environ.items()
            if name.startswith(profile.PREFIX) and name not in (profile.PROFILE, profile.SUPPLIED)}


@pytest.mark.pr_critical
def test_the_profile_is_exactly_the_reviewed_set():
    """A change of this table is a change of what an operator runs."""
    assert profile.values("off") == {}
    assert profile.values("fast") == _full(FAST)
    checked = profile.values("fast-verify")
    assert checked.keys() == profile.values("fast").keys()
    for name, value in checked.items():
        allowed = profile.SWITCHES[name].values
        assert value == ("verify" if "verify" in allowed else FAST[name.removeprefix(profile.PREFIX)]), name
    # The owner decided that these four never become a default.
    assert not {"SEALED_MATCHES", "FINALS_DIRECT_EVENTS", "DENSE_ARCHIVE"} & FAST.keys()
    assert "stored" not in FAST.values()


@pytest.mark.pr_critical
def test_every_switch_of_the_source_is_listed():
    found = set()
    for path in (ROOT / "src").rglob("*"):
        if path.suffix in {".py", ".cpp", ".hpp"}:
            found.update(re.findall(r"SQUASH_GEN2_[A-Z0-9_]*[A-Z0-9]", path.read_text(encoding="utf-8")))
    assert "SQUASH_GEN2_MATCH_WORKERS" in found
    assert found <= profile.SWITCHES.keys(), "Add the new switch to performance_profile.SWITCHES"


@pytest.mark.pr_critical
@pytest.mark.parametrize("selected", [None, "", "off"])
def test_nothing_changes_without_a_profile(selected):
    environ = _full({"MATCH_WORKERS": "1", "MAX_READERS": "2"}) | {"PATH": "x"}
    if selected is not None:
        environ[profile.PROFILE] = selected
    before = dict(environ)
    profile.apply(environ)
    assert environ == before


@pytest.mark.pr_critical
def test_an_explicit_switch_wins_and_an_empty_one_does_not():
    environ = _full({"PROFILE": "fast", "MATCH_WORKERS": "0", "VERIFIED_HEADS": "stored",
                     "DENSE_ARCHIVE": "1", "THREADED_DEFLATE": "", "MAX_READERS": "3"})
    profile.apply(environ)
    assert _short(environ) == FAST | {"MATCH_WORKERS": "0", "VERIFIED_HEADS": "stored",
                                      "DENSE_ARCHIVE": "1", "MAX_READERS": "3"}
    assert profile.summary(environ) == ("Gen II performance profile: fast; set separately: "
                                        "DENSE_ARCHIVE=1, MATCH_WORKERS=0, VERIFIED_HEADS=stored")


@pytest.mark.pr_critical
def test_a_profile_can_be_repeated_replaced_and_left_out():
    environ = _full({"PROFILE": "fast", "DRAW_PLAN_REUSE": "0"})
    profile.apply(environ)
    first = dict(environ)
    profile.apply(environ)  # also what a child process does with the inherited environment
    assert environ == first
    environ[profile.PROFILE] = "fast-verify"
    profile.apply(environ)
    assert _short(environ) == _short(profile.values("fast-verify")) | {"DRAW_PLAN_REUSE": "0"}
    environ["SQUASH_GEN2_MATCH_WORKERS"] = "0"  # named after the profile was filled in
    profile.apply(environ)
    assert _short(environ)["MATCH_WORKERS"] == "0"
    environ[profile.PROFILE] = "off"
    profile.apply(environ)
    assert environ == _full({"PROFILE": "off", "DRAW_PLAN_REUSE": "0", "MATCH_WORKERS": "0"})

    environ = dict(first)
    profile.leave_out(environ)
    assert environ == _full({"DRAW_PLAN_REUSE": "0"})


def test_an_audit_leaves_the_profile_out_and_only_saves_memory():
    from beta_engine.experiment_gen2.internal import _audit_settings

    settings = {"SQUASH_GEN2_STEP_GC_PAUSE": "1", "SQUASH_GEN2_COMPACT_HISTORY": "1"}
    environ = {profile.PROFILE: "fast"}
    profile.apply(environ)
    assert len(environ) > 10
    _audit_settings(environ)
    assert environ == settings
    environ = {"SQUASH_GEN2_COMPACT_HISTORY": "0", "SQUASH_GEN2_STEP_GC_PAUSE": ""}
    _audit_settings(environ)
    assert environ == {**settings, "SQUASH_GEN2_COMPACT_HISTORY": "0"}


@pytest.mark.pr_critical
@pytest.mark.parametrize("wrong", [
    {"PROFILE": "quick"}, {"PROFILE": "1"},
    {"PROFILE": "fast", "MATCH_WORKERS": "2"}, {"PROFILE": "fast", "VERIFIED_HEADS": "1"},
    {"PROFILE": "fast", "MATCH_WORKER": "0"}, {"PROFILE": "fast", "READ_V2": "1"},
])
def test_a_wrong_setting_is_refused_before_anything_changes(wrong):
    environ = _full(wrong)
    for call in (profile.check, profile.apply):
        with pytest.raises(ValueError, match="SQUASH_GEN2_" + list(wrong)[-1]):
            call(environ)
    assert environ == _full(wrong)


@pytest.mark.pr_critical
def test_without_a_profile_a_wrong_setting_is_only_reported(caplog):
    environ = _full({"MATCH_WORKERS": "2", "MATCH_WORKER": "1", "READ_V2": "1"})
    before = dict(environ)
    with caplog.at_level(logging.WARNING, logger=profile.__name__):
        profile.apply(environ)
    assert environ == before
    assert [record.getMessage().split()[0] for record in caplog.records] == [
        "SQUASH_GEN2_MATCH_WORKER", "SQUASH_GEN2_MATCH_WORKERS"]


@pytest.mark.pr_critical
def test_the_regression_and_the_measurements_use_this_profile():
    """The regression names each switch, because many tests start the runtime without the profile."""
    import yaml

    from tools import measure_gen2_integration as measurement
    from tools.desktop import launcher

    workflow = yaml.safe_load((ROOT / ".github/workflows/gen2-integration-regression.yml").read_text(encoding="utf-8"))
    job = workflow["jobs"]["gen2-modes"]
    modes = {mode["id"]: mode for mode in job["strategy"]["matrix"]["mode"]}
    for selected, mode in (("fast", modes["on"]), ("fast-verify", modes["verify"])):
        named = {name: mode[re.fullmatch(r"\$\{\{ matrix\.mode\.(\w+) \}\}", value)[1]]
                 for name, value in job["env"].items() if name.startswith(profile.PREFIX)}
        used = {name: value for name, value in named.items() if value not in {"0", "off"}}
        # It changes the shape of one answer, so its own tests turn it on.
        assert used == {name: value for name, value in profile.values(selected).items()
                        if name != "SQUASH_GEN2_HISTORY_ON_DEMAND"}
    assert {name: measurement.VALUES.get(name, "1") for name in measurement.PROFILE} == {
        name: value for name, value in profile.values("fast").items() if name != "SQUASH_GEN2_CPP_CANONICAL"}
    assert launcher.GEN2_PROFILES == profile.PROFILES


def _environment(**settings):
    clean = {name: value for name, value in os.environ.items() if not name.startswith(("SQUASH_GEN2_", "G2_"))}
    return clean | {profile.PREFIX + name: value for name, value in settings.items()}


@pytest.mark.pr_critical
def test_the_runtime_and_its_helper_processes_receive_the_profile():
    script = (
        "import json, os, subprocess, sys\n"
        "from beta_engine.experiment_gen2.internal import configure_internal_runtime\n"
        "configure_internal_runtime()\n"
        "if sys.argv[1:]:\n"
        "    print(json.dumps({k: v for k, v in os.environ.items() if k.startswith(('SQUASH_GEN2_', 'G2_'))}))\n"
        "else:\n"
        "    sys.exit(subprocess.run([sys.executable, '-c', sys.orig_argv[-1], 'child']).returncode)\n"
    )
    done = subprocess.run([sys.executable, "-c", script], env=_environment(PROFILE="fast", MATCH_WORKERS="0"),
                          capture_output=True, text=True, timeout=120, check=True)
    seen = json.loads(done.stdout)
    assert _short(seen) == FAST | {"MATCH_WORKERS": "0"}
    assert seen["G2_CPP_CANONICAL"] == "on"  # the runtime setting derived from the profile


@pytest.mark.pr_critical
def test_the_command_line_explains_a_wrong_profile():
    done = subprocess.run([sys.executable, "-m", "beta_engine.experiment_gen2.internal", "serve-managed", "unused"],
                          env=_environment(PROFILE="quick"), capture_output=True, text=True, timeout=120, check=False)
    assert done.returncode == 2 and "SQUASH_GEN2_PROFILE must be one of off, fast, fast-verify" in done.stderr


def test_a_career_is_equal_with_and_without_the_profile(tmp_path):
    """Real processes: play and Save, then the ordinary command line proves the career."""
    from beta_engine.experiment_gen2.native_encoding import _load
    from tests.experiment_gen2.test_gen2_hybrid_handoff import _copy, _migrate

    base, proofs = _migrate(tmp_path), []
    try:
        _load()
        selected = ("off", "fast", "fast-verify")
    except ImportError:
        selected = ("off", "fast")  # fast falls back to Python, its verification does not
    for name in selected:
        target = tmp_path / f"{name}.sqlite"
        _copy(base, target)
        done = subprocess.run([sys.executable, str(Path(__file__).resolve()), str(target)], capture_output=True,
                              text=True, timeout=300, env=_environment(PROFILE=name), check=False)
        assert done.returncode == 0, (done.stderr, done.stdout)
        audit = subprocess.run([sys.executable, "-m", "beta_engine.experiment_gen2.internal", "audit", str(target),
                                "--run", "run", "--branch", "branch"], capture_output=True, text=True, timeout=300,
                               env=_environment(PROFILE=name), check=False)
        assert audit.returncode == 0, audit.stderr
        proofs.append((json.loads(done.stdout.splitlines()[-1]), json.loads(audit.stdout)))
    assert all(proof == proofs[0] for proof in proofs[1:])


def _main():
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    from tests.experiment_gen2.test_gen2_hybrid_handoff import _execute

    fast = os.environ[profile.PROFILE] != "off"
    with closing(L5Store(Path(sys.argv[1]), run_id="run")) as store:
        with closing(L5Runtime.open(store, "run", "branch")) as rt:
            assert (rt._draw_plans() is not None) == (rt._terminal_digests() is not None) == fast
            for index in range(2):
                _execute(rt, f"step-{index}")
            rt.save("both")
            proof = [rt.head_root, rt.cp_fp, rt.tour_fingerprint]
        with closing(L5Runtime.open(store, "run", "branch")) as rt:
            assert proof == [rt.head_root, rt.cp_fp, rt.tour_fingerprint]
    print(json.dumps(proof))


if __name__ == "__main__":
    _main()
