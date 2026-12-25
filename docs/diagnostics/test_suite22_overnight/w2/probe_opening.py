"""Inject a single return-value mutation after a real opening HTTP Save succeeds."""
import json
import resource
import subprocess
import sys
import time
from unittest.mock import patch

import pytest

from tests.api import test_calendar_population_sporting_checkpoint as opening

NODE = ("tests/api/test_calendar_followup_eight_knockout_flow.py"
        "::test_real_eight_knockout_save_replay_week_and_restore[52]")
FAULT = "opening-reply-only"


class Reports:
    def __init__(self):
        self.openings = 0
        self.assertions = []
        self.phases = []

    def pytest_runtest_logreport(self, report):
        self.phases.append([report.when, report.outcome])
        if report.failed and report.when in {"setup", "call"}:
            detail = str(report.longrepr)
            # Pytest shortens long dictionary values under -q. Match the exact
            # assertion and the injected dictionary key independently.
            for line in (
                'assert opening_match == persisted.payload["content"]["calendar_standalone_match"]',
                ('assert stored["payload"]["content"]["calendar_standalone_match"] == '
                 'opening_saved["payload"]["content"]["calendar_standalone_match"]'),
            ):
                if line in detail and "'fault'" in detail:
                    self.assertions.append(line)


def probe(expected):
    reports = Reports()
    original = opening._request

    def mutate(method, url, *args):
        status, response = original(method, url, *args)
        if method == "POST" and url.endswith("/calendar-opening-knockout/save") and status == 201:
            content = response["saved_revision"]["payload"]["content"]
            assert content["calendar_standalone_match"]
            content["calendar_standalone_match"] = {"fault": FAULT}
            reports.openings += 1
        return status, response

    started = time.monotonic()
    with patch.object(opening, "_request", mutate):
        code = pytest.main(["--override-ini", "addopts=", "-q", "--tb=short", NODE], plugins=[reports])
    usage = resource.getrusage(resource.RUSAGE_SELF)
    print(json.dumps({
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "case": NODE, "fault": FAULT, "observed": reports.openings,
        "caught_at": reports.assertions, "pytest_status": int(code), "phases": reports.phases,
        "wall_after_import_s": time.monotonic() - started, "total_user_s": usage.ru_utime,
        "total_sys_s": usage.ru_stime, "maxrss_kib": usage.ru_maxrss,
        "inblock": usage.ru_inblock, "oublock": usage.ru_oublock,
    }), flush=True)
    assert reports.openings == 1
    assert (int(code), len(reports.assertions)) == ((1, 1) if expected == "caught" else (0, 0))


if __name__ == "__main__":
    assert sys.argv[1:] in (["caught"], ["missed"])
    probe(sys.argv[1])
