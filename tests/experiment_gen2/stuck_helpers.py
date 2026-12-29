"""Hold helper processes the way a computer can: they exist, but never run their work."""

import multiprocessing.spawn
import os
import threading
from contextlib import contextmanager


@contextmanager
def new_processes_never_start(directory):
    """Every process that is spawned meanwhile hangs before it reads what its parent sent."""
    if os.name != "nt":
        # A first spawn also starts Python's shared resource tracker. If it
        # inherits the sleeping executable, Python waits for it at shutdown
        # even after every test worker has been reaped. Stall only the workers.
        from multiprocessing import resource_tracker

        resource_tracker.ensure_running()
        program, original = directory / "python", multiprocessing.spawn._python_exe
        program.write_text("#!/bin/sh\nexec sleep 3600\n", encoding="utf-8")
        program.chmod(0o700)
        multiprocessing.spawn._python_exe = os.fsencode(program)
        try:
            yield
        finally:
            multiprocessing.spawn._python_exe = original
        return
    # Python looks at its standard input when it starts. Windows lets it wait
    # there as long as another process reads from the same pipe.
    kept = os.dup(0)
    theirs, ours = os.pipe()
    os.dup2(theirs, 0)
    os.close(theirs)
    reader = threading.Thread(target=os.read, args=(0, 1), daemon=True)
    reader.start()
    try:
        yield
    finally:
        os.write(ours, b"\n")
        reader.join()
        os.close(ours)
        os.dup2(kept, 0)
        os.close(kept)
