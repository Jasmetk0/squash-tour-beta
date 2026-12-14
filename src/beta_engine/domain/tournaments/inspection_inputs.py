"""Value reuse limited to private, decoded history within one inspection week."""

from contextlib import contextmanager
from contextvars import ContextVar

_inputs = ContextVar("closed_inspection_inputs", default=None)


@contextmanager
def inspection_inputs():
    token = _inputs.set({})
    try:
        yield
    finally:
        _inputs.reset(token)


def verified_plan(binding, draw, build):
    cache = _inputs.get()
    if cache is None:
        return build(draw)
    # Scope owns all models. Include the complete current input, including
    # mutable nested event data, rather than a claimed digest or edition ID.
    key = (binding.model_dump_json(), draw.model_dump_json())
    if key not in cache:
        plan = build(draw)
        if len(cache) < 16:
            cache[key] = plan
        return plan
    return cache[key]
