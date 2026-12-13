import json
import pytest


class Filter:
    @pytest.hookimpl(tryfirst=True)
    def pytest_collection_finish(self, session):
        kept = [item for item in session.items if "prepared_slots" in item.fixturenames]
        print("CONSUMERS", json.dumps([i.nodeid for i in kept]), flush=True)
        assert any("test_serial_result_bytes_are_exact_and_scoped" in i.nodeid for i in kept)
        assert len(kept) >= 3
        session.config.hook.pytest_deselected(items=[item for item in session.items if item not in kept])
        session.items[:] = kept


raise SystemExit(pytest.main(["-o", "addopts=", "-v", "-m", "pr_critical", "--maxfail=1", "--durations=20"],
                             plugins=[Filter()]))
