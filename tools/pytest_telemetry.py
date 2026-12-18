"""Opt-in timing for the existing serial pytest invocation."""

from __future__ import annotations

import json
import os
import platform
import shutil
import sqlite3
import ssl
import subprocess
import sys
import sysconfig
from collections import Counter, defaultdict
from contextlib import closing
from datetime import UTC, datetime
from hashlib import sha256
from importlib.metadata import distributions
from pathlib import Path
from time import perf_counter

import pytest

if __package__:
    from .verify_critical_matrix import PLAN_SCHEMA
else:
    from verify_critical_matrix import PLAN_SCHEMA

# Dedicated acceptance jobs can choose other calendars or supplied stores.
# A path digest cannot authenticate their contents across critical runners.
EXTERNAL_INPUTS = frozenset({
    "GLOBAL_SLOT_PREPARED_DATABASE", "GLOBAL_SLOT_PREPARED_V2_DATABASE", "GLOBAL_SLOT_CALENDAR",
    "NATIVE_GROUP_CALENDAR", "SAVED_V2_RESTORE_FIXTURE_DIR", "SQUASH_LAB_FIXTURE_ROOT",
    "SQUASH_GEN1_DATABASE_URL", "G2_ATTEST_KEY", "G2_ATTEST_MANIFEST_OVERRIDE",
})


# Reviewed fixture bindings at 642e20957, limited to real shared history
# and storage fault inputs. Same-ID replacement can affect both sides of
# a selector comparison. Additional fixtures and new cases remain valid.
REQUIRED_SEEDS = {
    ("tests/api/test_calendar_global_slots.py::"
     "test_save_reuses_only_an_unchanged_authenticated_sporting_component"): "prepared_slots",
    ("tests/api/test_calendar_global_slots.py::"
     "test_successful_global_save_seeds_next_checkpoint_decode[False]"): "prepared_slots",
    ("tests/api/test_calendar_global_slots.py::"
     "test_successful_global_save_seeds_next_checkpoint_decode[True]"): "prepared_slots",
    ("tests/api/test_crash_phase_recovery_http.py::"
     "test_process_killed_at_transaction_phase_recovers_to_exactly_one_effect[execute-after_commit]"): "storage_fault_seed",
    ("tests/api/test_crash_phase_recovery_http.py::"
     "test_process_killed_at_transaction_phase_recovers_to_exactly_one_effect[execute-before_commit]"): "storage_fault_seed",
    ("tests/api/test_crash_phase_recovery_http.py::"
     "test_process_killed_at_transaction_phase_recovers_to_exactly_one_effect[execute-first_write]"): "storage_fault_seed",
    ("tests/api/test_crash_phase_recovery_http.py::"
     "test_process_killed_at_transaction_phase_recovers_to_exactly_one_effect[save-after_commit]"): "storage_fault_seed",
    ("tests/api/test_crash_phase_recovery_http.py::"
     "test_process_killed_at_transaction_phase_recovers_to_exactly_one_effect[save-before_commit]"): "storage_fault_seed",
    ("tests/api/test_crash_phase_recovery_http.py::"
     "test_process_killed_at_transaction_phase_recovers_to_exactly_one_effect[save-first_write]"): "storage_fault_seed",
    ("tests/api/test_crash_phase_recovery_http.py::"
     "test_two_engine_instances_on_one_database_apply_each_command_exactly_once"): "storage_fault_seed",
    ("tests/api/test_gen2_internal.py::"
     "test_serial_result_bytes_are_exact_and_scoped"): "prepared_slots",
    ("tests/api/test_native_working_checkpoint_fingerprint.py::"
     "test_reopened_working_inspect_uses_the_same_v13_checkpoint_hash"): "prepared_slots",
    ("tests/api/test_resilience_v2_commit_boundary_http.py::"
     "test_failed_commit_itself_is_not_counted_as_committed"): "storage_fault_seed",
    ("tests/api/test_resilience_v2_commit_boundary_http.py::"
     "test_fault_after_save_committed_never_promises_rollback[busy]"): "storage_fault_seed",
    ("tests/api/test_resilience_v2_commit_boundary_http.py::"
     "test_fault_after_save_committed_never_promises_rollback[memory]"): "storage_fault_seed",
    ("tests/api/test_resilience_v2_commit_boundary_http.py::"
     "test_fault_before_commit_never_claims_a_commit[memory]"): "storage_fault_seed",
    ("tests/api/test_resilience_v2_commit_boundary_http.py::"
     "test_fault_before_commit_never_claims_a_commit[sqlite_busy]"): "storage_fault_seed",
    ("tests/api/test_resilience_v2_commit_boundary_http.py::"
     "test_online_integrity_checks_run_one_at_a_time_and_are_bounded"): "storage_fault_seed",
    ("tests/api/test_resilience_v2_crash_operations_http.py::"
     "test_save_status_recognises_a_save_whose_reply_was_lost[after_commit]"): "storage_fault_seed",
    ("tests/api/test_resilience_v2_crash_operations_http.py::"
     "test_save_status_recognises_a_save_whose_reply_was_lost[before_commit]"): "storage_fault_seed",
    ("tests/api/test_saved_v2_digest_reuse_http.py::"
     "test_save_reuses_v2_digests_and_rejects_a_damaged_historical_node"): "digest_seed",
    ("tests/api/test_saved_v2_digest_reuse_http.py::"
     "test_warm_tour_reads_do_not_materialize_every_historical_payload"): "digest_seed",
    ("tests/api/test_storage_fault_resilience_http.py::"
     "test_disk_full_during_execute_save_and_restore_rolls_back_and_exact_retry_matches_control"): "storage_fault_seed",
    ("tests/api/test_storage_fault_resilience_http.py::"
     "test_storage_health_endpoint_is_read_only_and_reports_integrity"): "storage_fault_seed",
    ("tests/api/test_storage_fault_resilience_http.py::"
     "test_writer_lock_timeout_is_retryable_503_and_the_retry_plays_exactly_once"): "storage_fault_seed",
}


def require_seed(node_id, fixture_names):
    expected = REQUIRED_SEEDS.get(node_id)
    if expected and expected not in fixture_names:
        raise ValueError(f"{node_id} lost its reviewed {expected} fixture")


def checked_inputs():
    external = EXTERNAL_INPUTS.intersection(os.environ)
    if external:
        raise ValueError(f"Unexpected Fast CI input override {sorted(external)}")
    actual = subprocess.check_output(["git", "rev-parse", "--verify", "HEAD"], text=True).strip()
    if actual != os.environ["GITHUB_SHA"]:
        raise ValueError("The tested Git checkout differs from the event SHA")
    require_complete_checkout()
    return actual


def require_complete_checkout():
    # git diff can silently omit modified or missing files marked
    # assume-unchanged or skip-worktree. Only pytest needs a full checkout.
    tracked = subprocess.check_output(["git", "ls-files", "-v", "-z", "--", "."])
    if not tracked.endswith(b"\0") or any(not entry.startswith(b"H ") for entry in tracked[:-1].split(b"\0")):
        raise ValueError("Critical pytest requires a complete Git index without hidden files")
    subprocess.run(["git", "diff", "--exit-code", "--quiet", "HEAD", "--", "."], check=True)
    if subprocess.check_output(["git", "ls-files", "--others", "--exclude-standard"]):
        raise ValueError("Untracked files in the tested checkout")


# Inputs capable of changing the selected interpreter, native loader/compiler,
# locale or time-zone semantics. Hash values only; never publish raw paths.
HOST_SETTINGS = (
    "PATH", "LANG", "LANGUAGE", "LC_ALL", "LC_CTYPE", "LC_NUMERIC", "LC_TIME",
    "TZ", "TZDIR", "LD_LIBRARY_PATH", "LD_PRELOAD", "LD_AUDIT",
    "CC", "CXX", "CFLAGS", "CPPFLAGS", "CXXFLAGS", "LDFLAGS", "LIBRARY_PATH",
    "CPATH", "C_INCLUDE_PATH", "CPLUS_INCLUDE_PATH", "COMPILER_PATH",
    "GCC_EXEC_PREFIX", "PYTHONHOME", "PYTHONNOUSERSITE",
)


def settings_digest():
    # pytest sets the active test and its own version during pytest.main.
    # The summary already records the version independently.
    settings = {
        key: value for key, value in os.environ.items()
        if key.startswith(("BETA_ENGINE_", "G2_", "SQUASH_", "PYTEST_", "GLOBAL_SLOT_", "NATIVE_GROUP_", "SAVED_V2_"))
        and key not in {"PYTEST_CURRENT_TEST", "PYTEST_VERSION"}
    }
    settings.update({key: os.environ.get(key) for key in HOST_SETTINGS})
    settings["PYTHONHASHSEED"] = os.environ.get("PYTHONHASHSEED")
    # Normalize the checked-out source root, never emit runner paths.
    settings["PYTHONPATH"] = [
        "<checkout>/src" if Path(entry).resolve() == Path.cwd() / "src" else entry
        for entry in os.environ.get("PYTHONPATH", "").split(os.pathsep)
    ]
    return sha256(json.dumps(settings, sort_keys=True).encode()).hexdigest()


def component_digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def platform_diagnostic(components):
    """Identify a differing platform input without publishing its raw value."""
    return {
        "platform": component_digest(components),
        "components": {name: component_digest(value) for name, value in components.items()},
    }


def host_qualification(*, report_platform=False):
    """Bounded Linux runtime qualification, not an attestation of the whole OS.

    Recompute at both ends of each pytest process; do not cache across calls.
    Neither raw executable paths nor raw environment values enter the receipt.
    Non-Linux local profiling cannot satisfy the Linux acceptance verifier.
    """
    if platform.system() != "Linux":
        return None

    import _hashlib
    import _sqlite3
    import _ssl
    import zlib

    digests = {}

    def executable(name):
        path = shutil.which(name)
        if path is None:
            raise ValueError("Required host executable is unavailable")
        return Path(path).resolve(strict=True)

    def file_digest(path):
        path = Path(path).resolve(strict=True)
        if path not in digests:
            with path.open("rb") as stream:
                digests[path] = sha256_stream(stream)
        return digests[path]

    def native_binary(path):
        path = Path(path).resolve(strict=True)
        # Inspect actual resolved shared objects, excluding ASLR addresses and
        # the kernel's virtual DSO. Refuse missing or ambiguous dependencies.
        output = subprocess.check_output(
            [str(executable("ldd")), str(path)], text=True,
            env={**os.environ, "LC_ALL": "C"}, stderr=subprocess.STDOUT,
        )
        libraries = {}
        for line in output.splitlines():
            item = line.strip().split(" (0x", 1)[0].strip()
            if item.startswith("linux-vdso.so."):
                continue
            if " => " in item:
                name, target = item.split(" => ", 1)
            else:
                target = item
                name = Path(target).name
            if not Path(target).is_absolute() or name in libraries:
                raise ValueError("Unresolved or ambiguous native host dependency")
            libraries[name] = file_digest(target)
        if not libraries:
            raise ValueError("Missing native dependency evidence")
        return {"binary": file_digest(path), "libraries": libraries}

    release = platform.freedesktop_os_release()
    with closing(sqlite3.connect(":memory:")) as connection:
        sqlite_options = sorted(row[0] for row in connection.execute("PRAGMA compile_options"))
    os_component = {
        "distribution": [release["ID"], release["VERSION_ID"]],
        "kernel": platform.release(), "architecture": platform.machine(),
        "libc": platform.libc_ver(), "byteorder": sys.byteorder,
        "privilege": os.geteuid() == 0,
    }
    if report_platform:
        print("PYTEST_HOST_PLATFORM " + json.dumps(platform_diagnostic(os_component), sort_keys=True))
    python_component = {
        "executable": native_binary(sys.executable),
        "abi": sysconfig.get_config_var("SOABI"),
        "openssl": ssl.OPENSSL_VERSION, "sqlite_options": sqlite_options,
        "extensions": {module.__name__: native_binary(module.__file__)
                       for module in (_hashlib, _sqlite3, _ssl, zlib)},
    }
    native_component = {
        name: native_binary(executable(name))
        for name in ("git", "bash", "c++", "g++", "gcc", "as", "ld")
    }
    native_component["ldd"] = file_digest(executable("ldd"))
    # The driver is not the whole compiler; include its actual C++ frontend,
    # linker frontend and C++ standard-library binary as selected by g++.
    compiler = executable("g++")
    for flag in ("-print-prog-name=cc1plus", "-print-prog-name=collect2",
                 "-print-file-name=libstdc++.so"):
        selected = subprocess.check_output([str(compiler), flag], text=True).strip()
        path = Path(selected) if Path(selected).is_absolute() else executable(selected)
        native_component[flag] = native_binary(path)

    return {
        "platform": component_digest(os_component),
        "python_native": component_digest(python_component),
        "native_tools": component_digest(native_component),
    }


def sha256_stream(stream):
    digest = sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(block)
    return digest.hexdigest()


def fast_ci_identity():
    # Local profiling and archived v1 telemetry have no acceptance identity.
    # The Fast CI verifier always requires it, including on partial retries.
    if "TEST_TELEMETRY_PR_BASE" not in os.environ:
        return None
    actual = checked_inputs()
    lock = Path(".github/requirements/fast-ci-linux.lock.txt")
    installed = sorted((dist.name, dist.version) for dist in distributions())
    return {
        "checkout_sha": actual,
        "pr_base_sha": os.environ["TEST_TELEMETRY_PR_BASE"],
        "lock_sha256": sha256(lock.read_bytes()).hexdigest(),
        "installed_sha256": sha256(json.dumps(installed).encode()).hexdigest(),
        "settings_sha256": settings_digest(),
        "implementation": platform.python_implementation(),
        "optimization": sys.flags.optimize,
        "sqlite": sqlite3.sqlite_version,
        "host": host_qualification(report_platform=True),
    }


def linux_usage():
    """Cumulative process statistics. Child peaks are never added to parent RSS."""
    if not sys.platform.startswith("linux"):
        return None
    import resource

    fields = ("ru_utime", "ru_stime", "ru_maxrss", "ru_inblock", "ru_oublock")
    return {
        label: {field: getattr(usage, field) for field in fields}
        for label, usage in (("process", resource.getrusage(resource.RUSAGE_SELF)),
                             ("waited_children", resource.getrusage(resource.RUSAGE_CHILDREN)))
    }


def skip_reason(report):
    """Do not publish arbitrary pytest messages, paths or mount diagnostics."""
    if not report.skipped or not isinstance(report.longrepr, tuple):
        return None
    path, _, reason = report.longrepr
    source = Path(path).resolve()
    if (source == Path.cwd() / "tests/application/test_codeql_security_boundaries.py"
            and reason == "Skipped: requires an actual Windows junction"):
        return "windows_junction"
    if (source == Path.cwd() / "tests/support/fault_kit.py"
            and reason.startswith("Skipped: cannot mount a bounded tmpfs here (needs root): ")):
        return "bounded_tmpfs"
    return "unplanned"


def reviewed_input(report):
    """Emit only reviewed synthetic inputs. Never publish arbitrary subtest values."""
    if __package__:
        from .verify_critical_matrix import REVIEWED_SUBTESTS
    else:
        # python tools/run_pr_critical_shard.py puts tools/ on sys.path.
        from verify_critical_matrix import REVIEWED_SUBTESTS

    approved = REVIEWED_SUBTESTS.get(report.nodeid)
    args = getattr(getattr(report, "context", None), "kwargs", None)
    if not approved:
        return None
    if not isinstance(args, dict) or len(args) != 1:
        return None
    name, value = next(iter(args.items()))
    if not isinstance(name, str) or not isinstance(value, str):
        return None
    key = f"{name}={value}"
    return key if key in approved else None


class PytestTelemetry:
    def __init__(self, path, *, partition, partitions, audit):
        self.path = path
        self.partition = partition
        self.partitions = partitions
        self.audit = audit
        self.identity = fast_ci_identity()
        self.runner_image = os.environ.get("ImageVersion")
        self.events_digest = sha256()
        self.started_at = datetime.now(UTC).isoformat()
        self.started = perf_counter()
        self.collection_seconds = None
        self.selected = None
        self.selected_nodeids = ()
        self.active_node = None
        self.shared_seed_setups = []
        self.first_failure_seconds = None
        self.phase_seconds = defaultdict(float)
        self.node_seconds = defaultdict(float)
        self.fixture_seconds = defaultdict(float)
        self.fixture_invocations = Counter()
        self.outcomes = Counter()
        self.torn_down = set()
        self.kernel_cohort_receipt = None

    def elapsed(self):
        return perf_counter() - self.started

    def event(self, kind, **fields):
        data = (json.dumps({"kind": kind, **fields}) + "\n").encode()
        self.stream.write(data)
        self.events_digest.update(data)
        # Preserve the last completed phases if pytest is interrupted.
        self.stream.flush()

    def failure(self):
        if self.first_failure_seconds is None:
            self.first_failure_seconds = self.elapsed()

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_collection(self):
        started = perf_counter()
        try:
            return (yield)
        finally:
            self.collection_seconds = perf_counter() - started

    def pytest_collectreport(self, report):
        if report.failed:
            self.failure()
            self.event("collection_failure", node_id=report.nodeid)
        elif report.skipped:
            self.event("collection_skip", node_id=report.nodeid)

    @pytest.hookimpl(trylast=True)
    def pytest_collection_finish(self, session):
        # The existing partition hook executes first. Keep duplicates visible.
        if self.identity:
            for item in session.items:
                require_seed(item.nodeid, item.fixturenames)
        nodes = [item.nodeid for item in session.items]
        self.selected = len(nodes)
        self.selected_nodeids = tuple(nodes)
        self.event("selection", node_ids=nodes)

    def pytest_runtest_logstart(self, nodeid, location):
        self.active_node = nodeid
        # A later test could restore a leak before the final check. Stop
        # before running it with a different engine or storage selection.
        if self.identity and settings_digest() != self.identity["settings_sha256"]:
            raise ValueError("Critical test environment changed between cases")

    def pytest_runtest_logfinish(self, nodeid, location):
        self.active_node = None

    def pytest_runtest_logreport(self, report):
        # pytest creates the outer report first, then labels unittest subtests
        # before logreport. Their durations are already in the enclosing call.
        if isinstance(report, getattr(pytest, "SubtestReport", ())):
            extra = {"reviewed_input": reviewed_input(report)} if self.identity else {}
            self.event("subtest", node_id=report.nodeid, outcome=report.outcome,
                       seconds=report.duration, xfail=hasattr(report, "wasxfail"), **extra)
            if report.failed:
                self.failure()
            return
        self.phase_seconds[report.when] += report.duration
        self.node_seconds[report.nodeid] += report.duration
        self.outcomes[f"{report.when}:{report.outcome}"] += 1
        if report.failed:
            self.failure()
        if report.when == "teardown":
            self.torn_down.add(report.nodeid)
        self.event(
            "phase", node_id=report.nodeid, phase=report.when,
            seconds=report.duration, outcome=report.outcome,
            xfail=hasattr(report, "wasxfail"), skip_reason=skip_reason(report),
        )

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_fixture_setup(self, fixturedef, request):
        started = perf_counter()
        try:
            return (yield)
        finally:
            seconds = perf_counter() - started
            # pytest invokes this hook on setup, not on reuse of a cached value.
            code = getattr(fixturedef.func, "__code__", None)
            source = fixturedef.baseid
            if code is not None:
                # Keep repository-relative paths and avoid embedding runner paths.
                path = Path(code.co_filename)
                try:
                    path = path.relative_to(Path.cwd())
                except ValueError:
                    path = Path(path.name)
                source = f"{path.as_posix()}:{code.co_firstlineno}"
            name = f"{source}::{fixturedef.argname}"
            self.fixture_seconds[name] += seconds
            self.fixture_invocations[name] += 1
            if (fixturedef.scope == "session"
                    and fixturedef.argname in {"prepared_slots", "storage_fault_seed"}):
                # The session itself has no case node ID, so retain the active
                # test at fixture setup. This is diagnostic cost attribution only.
                self.shared_seed_setups.append({
                    "fixture": name, "case_id": self.active_node, "seconds": seconds,
                })
            self.event(
                "fixture_setup", fixture=name, scope=fixturedef.scope,
                owner_node_id=request.node.nodeid, seconds=seconds,
            )

    def run(self, args, *, plugins, collection_reference=None):
        self.path.mkdir(parents=True, exist_ok=True)
        result = None
        with (self.path / "events.jsonl").open("wb") as self.stream:
            try:
                if collection_reference is not None:
                    reference = self.check_collection_reference(collection_reference)
                    if not plugins or not hasattr(plugins[0], "require_collection_plan"):
                        raise ValueError("Live shard requires the audited partition planner")
                    plugins[0].require_collection_plan(reference.counts, reference.digests)
                code = pytest.main(args, plugins=[*plugins, self])
                possible_success = code in (pytest.ExitCode.OK, pytest.ExitCode.NO_TESTS_COLLECTED)
                if self.identity and possible_success:
                    self.check_environment()
                result = code
                return result
            finally:
                planner = plugins[0] if plugins else None
                self.write_summary(result, getattr(planner, "partition_counts", None),
                                   getattr(planner, "partition_node_sha256", None),
                                   getattr(planner, "partition_estimated_seconds", None))

    def check_collection_reference(self, directory):
        if self.audit or self.identity is None:
            raise ValueError("Collection qualification requires a live execution identity")
        if __package__:
            from .verify_critical_matrix import (
                CriticalRun, attempt_number, checkout_proof, verify_collection_reference,
            )
        else:
            from verify_critical_matrix import (
                CriticalRun, attempt_number, checkout_proof, verify_collection_reference,
            )

        head = os.environ["TEST_TELEMETRY_PR_HEAD"]
        proof = checkout_proof(
            head, self.identity["pr_base_sha"], self.identity["checkout_sha"],
            attempt_number(os.environ["GITHUB_RUN_ATTEMPT"]),
        )
        source = CriticalRun(os.environ["GITHUB_RUN_ID"], head, proof)
        current = {
            "schema_version": PLAN_SCHEMA, "identity": self.identity, "python": platform.python_version(),
            "pytest": pytest.__version__, "runner_image": self.runner_image,
            "os": platform.system(), "arch": platform.machine(),
        }
        if __package__:
            from .fast_ci_kernel_cohort import run_witness
        else:
            from fast_ci_kernel_cohort import run_witness
        receipt = verify_collection_reference(
            directory, source, current, self.partition, self.partitions,
            qualify_kernel=run_witness,
        )
        if receipt.kernel_receipt is not None:
            (self.path / "kernel-witness.xml").write_bytes(receipt.kernel_junit)
            self.kernel_cohort_receipt = receipt.kernel_receipt
            print(f"Critical shard {self.partition}: same-run reviewed kernel witness verified.")
        print(f"Critical shard {self.partition} qualified against {receipt.name} before pytest.")
        return receipt

    def check_environment(self):
        if (fast_ci_identity() != self.identity
                or (self.identity and os.environ.get("ImageVersion") != self.runner_image)):
            raise ValueError("Critical test environment changed during pytest")

    def module_measurements(self):
        # Counts describe the actual selection and completed teardowns. Phase
        # durations include setup/call/teardown, not subtest double-counts.
        selected = Counter(node.split("::", 1)[0] for node in self.selected_nodeids)
        completed = Counter(node.split("::", 1)[0] for node in self.torn_down)
        seconds = defaultdict(float)
        for node, elapsed in self.node_seconds.items():
            seconds[node.split("::", 1)[0]] += elapsed
        return {module: [selected[module], completed[module], seconds[module]]
                for module in sorted(selected.keys() | completed.keys() | seconds.keys())}

    def write_summary(self, result, plan, partition_digests, partition_estimates=None):
        elapsed = self.elapsed()
        metadata = {
            field.removeprefix("GITHUB_").lower(): os.environ.get(field)
            for field in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_WORKFLOW",
                          "GITHUB_JOB", "GITHUB_EVENT_NAME", "GITHUB_SHA")
        }
        summary = {
            "schema_version": PLAN_SCHEMA if self.identity else 1,
            "identity": self.identity,
            "events_sha256": self.events_digest.hexdigest(),
            "linux_rusage": linux_usage(),
            "ci": metadata,
            "pr_head_sha": os.environ.get("TEST_TELEMETRY_PR_HEAD"),
            "python": platform.python_version(),
            "pytest": pytest.__version__,
            "os": platform.system(),
            "arch": platform.machine(),
            "runner_image": self.runner_image,
            "partition": None if self.audit else self.partition,
            "partitions": self.partitions,
            "partition_counts": plan,
            "partition_estimated_seconds": partition_estimates,
            "module_measurements": self.module_measurements(),
            "shared_seed_setups": self.shared_seed_setups,
            **({"partition_node_sha256": partition_digests} if self.identity else {}),
            **({"kernel_cohort_receipt": self.kernel_cohort_receipt}
               if self.kernel_cohort_receipt is not None else {}),
            "mode": "collection" if self.audit else "execution",
            "started_at": self.started_at,
            "exit_code": None if result is None else int(result),
            "selected_cases": self.selected,
            "cases_with_teardown_report": len(self.torn_down),
            "collection_seconds": self.collection_seconds,
            "test_process_wall_seconds": elapsed,
            "test_process_runner_minutes": elapsed / 60,
            "time_to_first_failure_seconds": self.first_failure_seconds,
            "phase_seconds": dict(self.phase_seconds),
            "phase_outcomes": dict(self.outcomes),
            "top_tests": [
                {"node_id": node, "seconds": seconds}
                for node, seconds in sorted(self.node_seconds.items(), key=lambda row: -row[1])[:10]
            ],
            "top_fixtures": [
                {"fixture": name, "seconds": seconds, "setups": self.fixture_invocations[name]}
                for name, seconds in sorted(self.fixture_seconds.items(), key=lambda row: -row[1])[:10]
            ],
        }
        report = json.dumps(summary, indent=2) + "\n"
        (self.path / "summary.json").write_text(report, encoding="utf-8")
        print(f"PYTEST_TELEMETRY {json.dumps(summary, separators=(',', ':'))}")
