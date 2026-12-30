"""Collect an additional Windows process-tree measurement with the repo helper."""
import json
import subprocess
import sys
import time

from tools.desktop.process_tree import ProcessTree


def main():
    if sys.platform != "win32" or not __debug__:
        raise RuntimeError("Requires Windows and assertions")
    # Block until the parent has assigned this interpreter to the job. All
    # later helpers inherit the job. The observer remains outside it.
    bootstrap = ("import sys; assert sys.stdin.readline() == 'start\\n'; "
                 "from experiments.phase2_x_storage.__main__ import main; main()")
    command = [sys.executable, "-c", bootstrap, *sys.argv[1:]]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True) as child:
        try:
            tree = ProcessTree(child)
        except BaseException:
            child.kill()
            raise
        start = time.perf_counter()
        output, _ = child.communicate("start\n")
        elapsed = time.perf_counter() - start
        peak = tree.finish()
        if child.returncode:
            raise SystemExit(child.returncode)
    result = json.loads(output)
    result["windows_tree"] = dict(peak, wall_s=elapsed, interval_s=0.5,
                                  scope="Whole CLI including generation, shared pages counted per process")
    result["command"] = result["command"].replace("phase2_x_storage ", "phase2_x_storage.tree ")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
