"""DIAGNOSTIC: helper processes, errors and threads at the end of the launcher, new and previous end.

The multiprocessing handler is registered before ours, as in the package.
"""
import concurrent.futures
import multiprocessing
import multiprocessing.util  # noqa: F401  registers its handler first, as in the package
import os
import signal
import subprocess
import sys
import threading
import time

LIMIT = 12


def sleep(seconds, stubborn, ready):
    if stubborn:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
    ready.send(os.getpid())
    time.sleep(seconds)
    print("child finished", flush=True)


def child(seconds, *, daemon, stubborn=False):
    context = multiprocessing.get_context("spawn")
    ours, theirs = context.Pipe(False)
    process = context.Process(target=sleep, args=(seconds, stubborn, theirs), daemon=daemon)
    process.start()
    print("pid", ours.recv(), flush=True)


def late(seconds):
    time.sleep(seconds)
    print("work finished", flush=True)


def executor():
    global pool
    pool = concurrent.futures.ProcessPoolExecutor(1, mp_context=multiprocessing.get_context("spawn"))
    pool.submit(late, 2)


def fail():
    raise RuntimeError("main failed")


CASES = {
    "nothing": lambda: None,
    "daemon child": lambda: child(600, daemon=True),
    "ordinary child, 3 s": lambda: child(3, daemon=False),
    "stuck ordinary child": lambda: child(600, daemon=False),
    "daemon child that ignores SIGTERM": lambda: child(600, daemon=True, stubborn=True),
    "running process pool, 2 s": executor,
    "ordinary thread, 2 s": lambda: threading.Thread(target=late, args=(2,)).start(),
    "daemon thread": lambda: threading.Thread(target=late, args=(600,), daemon=True).start(),
    "exception from main": fail,
}


def case(name, old):
    from tools.desktop import launcher

    def main():
        CASES[name]()
        return 0

    launcher.main = main
    if old:
        launcher.leave_at_once = lambda codes: None
    launcher.run()


def alive(pid):
    if sys.platform == "win32":
        listed = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
        return f" {pid} " in listed
    try:
        with open(f"/proc/{pid}/stat") as stat:
            return stat.read().rsplit(")", 1)[1].split()[0] != "Z"
    except FileNotFoundError:
        return False


def measure(name, old):
    started = time.monotonic()
    process = subprocess.Popen([sys.executable, "-m", "tools.desktop.check_leaving_children", name, *(["old"] if old else [])],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    lines = []
    reader = threading.Thread(target=lambda: lines.extend(process.stdout), daemon=True)
    reader.start()
    try:
        code = process.wait(timeout=LIMIT)
    except subprocess.TimeoutExpired:
        code = "still waiting"
        process.kill()
    seconds = time.monotonic() - started
    pids = [int(line.split()[1]) for line in lines if line.startswith("pid")]
    left = [pid for pid in pids if alive(pid)]
    for pid in left:
        os.kill(pid, signal.SIGTERM if sys.platform == "win32" else signal.SIGKILL)
    reader.join(2)
    said = [line.strip() for line in lines if not line.startswith("pid")]
    return code, round(seconds), said[-1:] if code != "still waiting" else [], len(left) if code != "still waiting" else 0


def compare():
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        runs = {(name, old): pool.submit(measure, name, old) for name in CASES for old in (False, True)}
    different = []
    for name in CASES:
        new, old = (runs[name, which].result() for which in (False, True))
        same = (new[0], *new[2:]) == (old[0], *old[2:]) and abs(new[1] - old[1]) <= 3
        print(("ok   " if same else "DIFF ") + f"{name}: new {new}, old {old}", flush=True)
        if not same:
            different.append(name)
    return different


if __name__ == "__main__":
    if len(sys.argv) > 1:
        case(sys.argv[1], "old" in sys.argv[2:])
    else:
        sys.exit(1 if compare() else 0)
