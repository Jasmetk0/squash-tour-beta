"""DIAGNOSTIC, first runtime hook of the package: who registers exit handlers and who runs.

EXIT_TRACE names the log. EXIT_OLD=1 leaves out `leave_at_once`, which is the end before #2421.
"""
import atexit
import gc
import io
import os
import sys
import threading
import time
import traceback
import weakref

real, log, count = atexit.register, os.environ.get("EXIT_TRACE"), [0]


def say(text):
    if log:
        with open(log, "a", encoding="utf-8") as stream:
            stream.write(f"{os.getpid()} {time.time():.2f} {text}\n")


def state():
    process, util = sys.modules.get("multiprocessing.process"), sys.modules.get("multiprocessing.util")
    children = [(child.name, child.daemon) for child in process.active_children()] if process else []
    waiting = [(key[0], repr(value)) for key, value in util._finalizer_registry.items()] if util else []
    weak = [repr(info.func) for info in weakref.finalize._registry.values() if info.atexit]
    files = [repr(item) for item in gc.get_objects()
             if isinstance(item, (io.TextIOWrapper, io.BufferedWriter, io.BufferedRandom)) and not item.closed]
    threads = [(thread.name, thread.daemon) for thread in threading.enumerate()]
    return f"children={children} finalizers={waiting} weakrefs={weak} open_files={files} threads={threads}"


def register(func, *args, **kwargs):
    count[0] += 1
    number, name = count[0], f"{getattr(func, '__module__', '?')}.{getattr(func, '__qualname__', func)}"
    calls = [f"{frame.filename.replace(chr(92), '/').rsplit('/', 1)[-1]}:{frame.lineno}"
             for frame in reversed(traceback.extract_stack()[:-1]) if "pyimod" not in frame.filename]
    say(f"registered {number} {name} by {' < '.join(calls)[:120]}")

    def handler():
        ours = name.endswith(".leave_at_once")
        if ours and os.environ.get("EXIT_OLD"):
            say(f"left out {number} {name}")
            return None
        say(f"runs {number} {name}" + (" " + state() if ours else ""))
        return func(*args, **kwargs)

    real(handler)
    return func


atexit.register = register
