"""Choose the implementation of a career's recorded match contract.

Only native sport-rng.v3 uses NativeSportMatches. PortableRngV3 is its Python
reference and always runs the Replay audit. The same performance switch selects
the optional compiled v3 implementation, never the career's RNG version.

Legacy careers retain the following behavior.

One match derives about 3,300 child seeds and creates about 2,500 generators
that mostly give a single number. ``match_rng.hpp`` computes the same seeds
(BLAKE2b) and the same MT19937 values as ``DeterministicRng`` does with the
standard library, so results, identities and the random number contract stay as
they are. ``DeterministicRng`` remains the reference and the default.

``SQUASH_GEN2_NATIVE_MATCH_RNG=1`` enables it where the compiled extension
offers it, otherwise the ordinary class runs. ``verify`` requires the extension
and compares every seed and every value of a match with ``DeterministicRng``.

A Replay audit has to stay independent of the compiled code that produced the
results, so it computes its matches with ``DeterministicRng`` unless ``verify``
runs both.
"""

import os
from contextlib import contextmanager

from beta_engine.core.rng import DeterministicRng, match_rng_source
from beta_engine.experiment_gen2.ledger import G2IntegrityError

FLAG = "SQUASH_GEN2_NATIVE_MATCH_RNG"


class CheckedRng:
    """Runs both generators and fails on the first difference."""

    __slots__ = ("_native", "_reference")

    def __init__(self, native, reference):
        self._native, self._reference = native, reference
        self._same(native.seed, reference.seed)

    @staticmethod
    def _same(native, reference):
        # repr also separates -0.0 from 0.0, whose saved texts differ.
        if type(native) is not type(reference) or repr(native) != repr(reference):
            raise G2IntegrityError("Compiled match generator differs from the Python reference")
        return reference

    @property
    def seed(self):
        return self._reference.seed

    def branch(self, scope, *parts):
        return CheckedRng(self._native.branch(scope, *parts), self._reference.branch(scope, *parts))

    def derive(self, scope, *parts):
        return self._same(self._native.derive(scope, *parts), self._reference.derive(scope, *parts))

    def first_randoms(self, scope, *children):
        return self._same(self._native.first_randoms(scope, *children),
                          self._reference.first_randoms(scope, *children))

    def random(self):
        return self._same(self._native.random(), self._reference.random())

    def uniform(self, a, b):
        return self._same(self._native.uniform(a, b), self._reference.uniform(a, b))

    def randint(self, a, b):
        return self._same(self._native.randint(a, b), self._reference.randint(a, b))

    def choice(self, sequence):
        return self._same(self._native.choice(sequence), self._reference.choice(sequence))


class NativeSportMatches:
    """Bind the saved career seed to the existing sporting fixture seed."""

    def __init__(self, stream, *, replay):
        from beta_engine.core.portable_rng_v3 import PortableRngV3
        from beta_engine.experiment_gen2.match_rng_v3 import candidate_factory

        self.sport_rng = stream
        mode = os.environ.get(FLAG)
        self.verify = not replay and mode == "verify"
        self.reference = PortableRngV3
        self.make = candidate_factory(replay=replay or mode not in {"1", "verify"})
        if self.verify and self.make is self.reference:
            raise RuntimeError("Requested verification requires the compiled v3 extension")

    def __call__(self, seed):
        from beta_engine.core.types import Seed, SeedScope

        # The canonical decimal coordinate accommodates each existing seed width.
        args = (SeedScope.MATCH, "fixture", str(seed.value))
        parent = Seed(self.sport_rng.seed)
        actual = self.make(parent).branch(*args)
        if self.verify:
            return CheckedRng(actual, self.reference(parent).branch(*args))
        return actual


def configured_match_rng(*, replay=False, stream=None):
    """The generator source of the current switch, or None for the ordinary class."""
    if stream is not None:
        return NativeSportMatches(stream, replay=replay)
    mode = os.environ.get(FLAG)
    if mode not in {"1", "verify"} or (replay and mode != "verify"):
        return None
    try:
        from beta_engine.experiment_gen2.native_module import native_module

        _g2_canonical = native_module()
        native = _g2_canonical.match_rng
    except (ImportError, AttributeError, OSError) as error:
        if mode == "verify":
            raise RuntimeError("Requested verification requires the compiled extension") from error
        return None
    if mode == "1":
        return native

    def checked(seed):
        generator = native(seed)
        return None if generator is None else CheckedRng(generator, DeterministicRng(seed))

    return checked


def current_stream():
    """The saved sporting stream of this scope, or None. A child of this process needs the same."""
    return getattr(match_rng_source.get(), "sport_rng", None)


@contextmanager
def active_match_rng(*, replay=False, stream=None):
    """Use the configured source for the matches of one step of this thread."""
    from beta_engine.core.sport_arithmetic import selected
    from beta_engine.experiment_gen2.native_math import accelerator, match_rounder

    backend = accelerator(stream, replay=replay)
    token = match_rng_source.set(configured_match_rng(replay=replay, stream=stream))
    try:
        with selected(stream, backend, rounder=match_rounder(replay=replay)):
            yield
    finally:
        match_rng_source.reset(token)
