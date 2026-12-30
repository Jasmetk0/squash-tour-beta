"""Real Windows process probes, separate from simulator and worker tests."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

from experiments.phase2_r_adaptive_workers.accounting import TAIL, run_process


@unittest.skipUnless(sys.platform == "win32", "requires Windows Job Objects")
class TestAccounting(unittest.TestCase):
    def leg(self, script, *, timeout=10, interval_ms=10, exe=sys.executable):
        env = os.environ.copy()
        env["__PYVENV_LAUNCHER__"] = "not-a-real-venv"
        return run_process(
            [exe, "-c", script],
            cwd=Path.cwd(),
            env=env,
            timeout=timeout,
            interval_ms=interval_ms,
        )

    def test_interpreter_and_peaks(self):
        leg = self.leg(
            "import os,sys,time; print(sys.executable); print(sys.prefix); "
            "assert '__PYVENV_LAUNCHER__' not in os.environ; "
            "b=bytearray(4*1024**2);time.sleep(.12)"
        )
        self.assertEqual((leg["reason"], leg["exit_code"]), ("exit", 0), leg)
        self.assertEqual(leg["excerpt"].splitlines(), [sys.executable, sys.prefix])
        m = leg["metrics"]
        self.assertEqual(m["survivors"], 0)
        self.assertGreater(m["samples"], 0)
        for key in (
            "parent_peak_ws_bytes",
            "parent_peak_private_bytes",
            "tree_peak_commit_bytes",
        ):
            self.assertGreater(m[key], 4 * 1024**2)
        if not m["hidden_console"]:
            self.assertEqual(m["processes_total"], 1)
            self.assertEqual(m["children_cpu_ms"], 0)

    def test_child_accounting_and_output(self):
        child = (
            "import time; b=bytearray(4*1024**2); "
            "print('x'*200000); start=time.process_time();\n"
            "while time.process_time()-start<.08: pass\n"
            "time.sleep(.12);print('done')"
        )
        leg = self.leg(
            f"import subprocess,sys;subprocess.run([sys.executable,'-c',{child!r}],check=True)"
        )
        self.assertEqual((leg["reason"], leg["exit_code"]), ("exit", 0), leg)
        self.assertLessEqual(len(leg["excerpt"]), TAIL)
        self.assertTrue(leg["excerpt"].rstrip().endswith("done"))
        m = leg["metrics"]
        self.assertEqual(m["survivors"], 0)
        self.assertGreaterEqual(m["processes_total"], 2)
        self.assertGreaterEqual(m["processes_peak"], 2)
        self.assertGreater(m["children_peak_ws_bytes"], 0)
        self.assertGreater(m["children_peak_private_bytes"], 0)
        self.assertGreater(m["children_cpu_ms"], 0)
        self.assertAlmostEqual(
            m["children_cpu_ms"] + m["parent_cpu_ms"], m["tree_cpu_ms"]
        )

    def test_observer_control_and_nonzero_exit(self):
        leg = self.leg("raise SystemExit(7)", interval_ms=0)
        self.assertEqual((leg["reason"], leg["exit_code"]), ("exit", 7), leg)
        m = leg["metrics"]
        self.assertEqual(m["samples"], 0)
        self.assertIsNone(m["tree_peak_ws_bytes"])
        self.assertGreater(m["tree_peak_commit_bytes"], 0)

    def test_orphan_cleanup(self):
        leg = self.leg(
            "import subprocess,sys;"
            "subprocess.Popen([sys.executable,'-c','import time;time.sleep(30)'])"
        )
        self.assertEqual(leg["reason"], "orphan", leg)
        self.assertGreater(leg["metrics"]["at_exit"], 0)
        self.assertEqual(leg["metrics"]["survivors"], 0)

    def test_timeout_cleanup(self):
        leg = self.leg("import time;time.sleep(30)", timeout=0.25)
        self.assertEqual(leg["reason"], "timeout", leg)
        self.assertEqual(leg["metrics"]["survivors"], 0)

    def test_missing_interpreter_and_invalid_limits(self):
        failed = self.leg(
            "print('unexpected')", exe=str(Path.cwd() / "absent" / "python.exe")
        )
        self.assertEqual(failed["reason"], "error")
        self.assertIsNone(failed["exit_code"])
        for bad in (-1, float("nan"), 0):
            with self.assertRaises(ValueError):
                self.leg("print('unexpected')", timeout=bad)
        with self.assertRaises(ValueError):
            self.leg("print('unexpected')", interval_ms=-1)
