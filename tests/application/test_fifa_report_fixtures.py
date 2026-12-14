"""Isolation requirements for tests consuming the same FIFA evidence."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

import pytest
from pydantic import BaseModel

from tests.support import fifa_reports

pytestmark = pytest.mark.pr_critical


class _Evidence(BaseModel):
    observations: list[int]


def test_reports_are_private_even_after_failure_and_parallel_access() -> None:
    evidence = _Evidence(observations=[1])
    source = {"rows": [evidence], "index": {"first": evidence}}

    def consume(fresh, value):
        report = fresh()
        assert report["rows"][0] is report["index"]["first"]
        report["rows"][0].observations.append(value)
        return report["rows"][0].observations

    with contextmanager(fifa_reports.report_copies)(source) as fresh:
        with pytest.raises(RuntimeError, match="failed consumer"):
            consume(fresh, 2)
            raise RuntimeError("failed consumer")
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(consume, fresh, value) for value in (3, 4)]
            assert [job.result() for job in jobs] == [[1, 3], [1, 4]]
        assert fresh()["rows"][0].observations == [1]
    assert evidence.observations == [1]


def test_reports_reject_corrupt_copies_and_source_mutation(monkeypatch) -> None:
    source = {"fit_allowed": False}
    with (
        pytest.raises(ValueError, match="source changed"),
        contextmanager(fifa_reports.report_copies)(source) as fresh,
    ):
        monkeypatch.setattr(fifa_reports, "deepcopy", lambda _: {"fit_allowed": 0})
        with pytest.raises(ValueError, match="Invalid copy"):
            fresh()
        source["fit_allowed"] = True
