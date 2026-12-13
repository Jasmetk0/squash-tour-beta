"""Optional command-local sampler. Custom and ordinary RNGs keep their own branch logic."""
from contextvars import ContextVar

from beta_engine.core import DeterministicRng


segment_provider = ContextVar("match_segment_provider", default=None)


def for_segment(source, player_ids):
    provider = segment_provider.get()
    if provider is None or type(source) is not DeterministicRng:
        return source
    return provider(source, player_ids)
