"""Time the Native Cup command boundary in a configured lab child."""

from contextlib import contextmanager
from time import perf_counter, process_time


@contextmanager
def measure(timings, phase):
    """Record elapsed and current-process CPU seconds for one phase of one operation.

    CPU includes threads of this process. Worker CPU belongs to the separate
    whole-leg accounting. A failed call propagates without retry or conversion.
    """
    wall, cpu = perf_counter(), process_time()
    try:
        yield
    finally:
        timings[phase] = {
            "wall_s": perf_counter() - wall,
            "cpu_s": process_time() - cpu,
        }


def timed_step(rt, action, name, timings, **options):
    """Same command and confirmation as tests.support.gen2_legacy_rng.step."""
    from tests.support.gen2_legacy_rng import command

    with measure(timings, "command"):
        cmd = command(rt, action, name, **options)
    with measure(timings, "preview"):
        preview = rt.preview(cmd)[0]
    with measure(timings, "payload"):
        payload = {
            "command": cmd.model_dump(mode="json"),
            "expected_preview_fingerprint": preview["preview_fingerprint"],
            "explicit_confirmation": True,
        }
    with measure(timings, "execute"):
        return rt.execute(payload)
