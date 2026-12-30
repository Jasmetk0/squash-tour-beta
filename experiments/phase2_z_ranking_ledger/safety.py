"""Windows one-process arms. No worker pool or subprocess is started inside a measured arm."""
import ctypes as c
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

MIB = 1024 * 1024


def free():
    if os.name == "nt":
        status = (c.c_uint64 * 8)(64)
        if not c.windll.kernel32.GlobalMemoryStatusEx(c.byref(status)):
            raise c.WinError()
        return status[2] // MIB, status[4] // MIB
    return os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") // MIB, None


def peaks():
    if os.name != "nt":
        return {}
    # PROCESS_MEMORY_COUNTERS_EX starts with two DWORDs followed by nine SIZE_Ts.
    info = (c.c_uint64 * 10)(80)
    if c.sizeof(c.c_void_p) != 8 or not c.windll.psapi.GetProcessMemoryInfo(
            c.c_void_p(-1), c.byref(info), c.sizeof(info)):
        raise OSError("requires x64 Windows process memory counters")
    return dict(peak_ws=info[1], peak_commit=info[8])


def guard(reserve=0):
    ram, commit = free()
    if ram < 650 + reserve or (commit is not None and commit < 900 + reserve):
        raise MemoryError(f"free MiB {ram}, commit {commit}, reserve {reserve}")
    if shutil.disk_usage(Path.cwd()).free < 2 * 1024 * MIB:
        raise OSError("less than 2 GiB free disk")


def child(module, args, reserve=120, timeout=300):
    """Stop only a disposable child created here. No shell or persistent server."""
    guard(reserve)
    cmd = [sys.executable, "-B", "-m", __package__ + "." + module, *map(str, args)]
    env = dict(os.environ, PYTHONHASHSEED="0", PYTHONUTF8="1", BETA_ENGINE_MATCH_WORKERS="0",
               SQUASH_GEN2_CPP_CANONICAL="off", SQUASH_COMPILED_CANONICAL="off")
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, env=env) as proc:
        start = time.monotonic()
        try:
            while True:
                try:
                    output = proc.communicate(timeout=0.25)[0]
                    break
                except subprocess.TimeoutExpired:
                    guard()
                    if time.monotonic() - start > timeout:
                        raise TimeoutError(module)
            if proc.returncode:
                raise RuntimeError(f"{module} exit {proc.returncode}")
            return output
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()
