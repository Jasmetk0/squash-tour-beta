"""The internal Gen II engine for careers whose players retire automatically at 25.

The retirement age is a stored rule of every Run. A low age and the matching population
let strong players of a short test career leave exactly in the Finals cutoff week. Only
the creation needs this module, every later process reads the rule from the career.
"""

import contextlib
import json
import os
import subprocess
import sys

RETIREMENT_AGE = 25
EARLIER = "GEN2_TEST_FINALS_WITH_RETIRED_PLAYERS"


def invoke(*args):
    return [sys.executable, "-m", __name__, *map(str, args)]


def create(*args):
    return json.loads(subprocess.run(invoke(*args), check=True, stdout=subprocess.PIPE, text=True, timeout=120).stdout)


@contextlib.contextmanager
def earlier_engine(monkeypatch):
    """Every started process admits retired players to the Finals, as the engine did before."""
    from tests.support import gen2_http

    with monkeypatch.context() as patch:
        patch.setenv(EARLIER, "1")
        patch.setattr(gen2_http, "invoke", invoke)
        yield


def install_retirement():
    from beta_engine.experiment_gen2 import native_creation

    standard = native_creation.NativeSetup.model_fields["lifecycle_policy"].default
    prepare = native_creation._prepare

    class EarlyRetirement(native_creation.NativeSetup):
        lifecycle_policy: type(standard) = standard.model_copy(update={"automatic_retirement_age": RETIREMENT_AGE})

    def prepared(name, clock, generation, *args, **kwargs):
        return prepare(name, clock, generation.model_copy(update={"max_age": RETIREMENT_AGE - 1}), *args, **kwargs)

    native_creation.NativeSetup, native_creation._prepare = EarlyRetirement, prepared


def install_earlier_admission():
    from beta_engine.experiment_gen2 import native_finals_admission

    native_finals_admission.eligible_native_identities = lambda life, **_: life.players


if __name__ == "__main__":
    if sys.argv[1] == "create":
        install_retirement()
    if os.environ.get(EARLIER):
        install_earlier_admission()
    from beta_engine.experiment_gen2.internal import main

    sys.exit(main())
