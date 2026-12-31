"""One performance profile for the many switches of the Gen II engine.

``SQUASH_GEN2_PROFILE`` selects a tested combination:

``off``          Every switch as before. Also the meaning of an unset variable.
``fast``         The performance profile.
``fast-verify``  The same, and every reused or parallel result is also produced
                 by the ordinary path and compared. Slow, needs the compiled module.

A profile only fills in the switches its process did not name. An explicit
``SQUASH_GEN2_*`` variable always wins, so one part can be turned off while a
defect is searched. An empty variable counts as not named.

``SWITCHES`` is the only list of the ``SQUASH_GEN2_*`` names, and a test compares
it with the source. A new optimization adds one line there. It stays outside the
profile until its line names a value for it.

A profile never enters a career: it changes no command, no fingerprint and no
stored format. Switches that change the trust model or the archive stay outside,
see docs/GEN2_PERFORMANCE_PROFILE.md.
"""

import logging
from dataclasses import dataclass

PREFIX = "SQUASH_GEN2_"
PROFILE = PREFIX + "PROFILE"
SUPPLIED = PREFIX + "PROFILE_SUPPLIED"  # what the profile filled in, also for child processes
PROFILES = ("off", "fast", "fast-verify")
_LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class Switch:
    values: tuple[str, ...] | None  # None: any text, for example a path or a number
    fast: str | None = None  # None: not a part of the profile
    verify: str | None = None


_CHECKED = ("0", "1", "verify")
_IN = Switch(("0", "1"), fast="1", verify="1")
_IN_CHECKED = Switch(_CHECKED, fast="1", verify="verify")
_SETTING = Switch(None)

SWITCHES = {PREFIX + name: switch for name, switch in {
    # Compiled canonical writer. Python takes over where the module is missing.
    "CPP_CANONICAL": Switch(("off", "0", "on", "verify"), fast="on", verify="verify"),
    "CPP_WEEK_COMPOSITION": _IN,
    "NATIVE_MATCH_RNG": _IN_CHECKED,
    # Reuse of a value already proven in this process.
    "ARCHIVE_FACTS": _IN_CHECKED,
    "COMPLETED_RESULT_REUSE": _IN,
    "CONTENT_GUARD": _IN_CHECKED,
    "DRAW_PLAN_REUSE": _IN_CHECKED,
    "ENTRY_EVIDENCE_REUSE": _IN_CHECKED,
    "PREPARED_APPLICATION_REUSE": _IN_CHECKED,
    "TERMINAL_DIGEST_REUSE": _IN_CHECKED,
    "WEEK_TEXT_REUSE": _IN,
    # "stored" would keep proofs beyond the process, a different trust model.
    # "background" opens a career before its past seasons are verified, not decided yet.
    "VERIFIED_HEADS": Switch(("0", "off", "process", "background", "stored", "verify"), fast="process", verify="verify"),
    # Memory and helper processes.
    # The readers of a first open. They stay idle while ARCHIVE_FACTS=verify compares both ways.
    "ARCHIVE_READERS": Switch(("0", "1", "load"), fast="load", verify="load"),
    "COMPACT_HISTORY": _IN_CHECKED,
    "FINALS_AHEAD": _IN,
    "MATCH_WORKERS": _IN_CHECKED,
    "SHARED_FIELD_SETS": _IN_CHECKED,
    "STEP_GC_PAUSE": _IN,
    "THREADED_DEFLATE": _IN,
    # Admin reads.
    "HISTORY_ON_DEMAND": _IN,
    "SAVED_READER": _IN,
    # On by default, "0" is the way back.
    "NATIVE": Switch(("0", "1")),
    "SERIAL_RESULT_BYTES": Switch(("0", "1")),
    # Never a part of the profile. DENSE_ARCHIVE, FINALS_DIRECT_EVENTS,
    # SEALED_MATCHES and VERIFIED_HEADS=stored by decision of the owner:
    # they change what a check covers or how a career is stored.
    "DENSE_ARCHIVE": Switch(("0", "1")),
    "COLUMN_BODIES": Switch(("0", "1")),  # another stored format, being prepared
    "FINALS_DIRECT_EVENTS": Switch(_CHECKED),
    "SEALED_MATCHES": Switch(_CHECKED),
    "VERIFIED_HEADS_KEY": _SETTING,
    "CLOSING_FACTS": Switch(("0", "1")),  # measured in issue 2480, not decided yet
    "PREVIEW_AHEAD": Switch(("0", "1")),  # measured in issue 2480, not decided yet, see next_preview.py
    "HELD_WEEKS": Switch(("0", "1")),  # likewise, see held_weeks.py
    "WINDOW_READERS": Switch(("0", "1")),  # likewise
    "CLOSING": Switch(("v1", "v2")),  # read only when a career is created, see closing_rule.py
    "INSPECTION_FINE_PARTS": Switch(("0", "1")),
    "REPLAY_READ_REUSE": Switch(_CHECKED),
    "READ_V2": Switch(("0", "1")),
    # Limits, identities and tool settings.
    "MAX_READERS": _SETTING,
    "SLOT_WORKERS": _SETTING,
    "DATABASE": _SETTING,
    "RUN_ID": _SETTING,
    "BRANCH_ID": _SETTING,
    "BATCH_ABBA": _SETTING,
    "SANITIZED_MODULE_PATH": _SETTING,
    "PROFILE": Switch(PROFILES),
    "PROFILE_SUPPLIED": _SETTING,
}.items()}


def values(profile):
    """The switches a profile sets, by their complete names."""
    if profile not in PROFILES:
        raise ValueError(f"{PROFILE} must be one of {', '.join(PROFILES)}, not {profile!r}")
    if profile == "off":
        return {}
    column = "fast" if profile == "fast" else "verify"
    return {name: getattr(switch, column) for name, switch in SWITCHES.items() if switch.fast is not None}


def _supplied(environ):
    """What an earlier call filled in here or in a parent process, unless it was changed since."""
    pairs = (pair.partition("=") for pair in environ.get(SUPPLIED, "").split(",") if pair)
    return {name: value for name, _, value in pairs if environ.get(name) == value}


def _named(environ, supplied):
    """What the process set itself. An empty variable counts as not named."""
    return {name: value for name, value in environ.items()
            if name.startswith(PREFIX) and value and name not in supplied and name != SUPPLIED}


def _problem(name, value):
    switch = SWITCHES.get(name)
    if switch is None:
        return f"{name} is not a Gen II setting"
    if switch.values is not None and value not in switch.values:
        return f"{name} must be one of {', '.join(switch.values)}, not {value!r}"
    return None


def _problems(named):
    return [found for name, value in sorted(named.items()) if (found := _problem(name, value))]


def _refuse_problems(named):
    problems = _problems(named)
    if named.get(PREFIX + "READ_V2") == "1":
        problems.append(f"{PROFILE} belongs to normal Admin reads; disable {PREFIX}READ_V2")
    if problems:
        raise ValueError("; ".join(problems))


def _resolve(environ):
    """The selected profile, what the process named itself and what the profile adds."""
    before = _supplied(environ)
    named = _named(environ, before)
    profile = named.get(PROFILE, "off")
    wanted = values(profile)
    if wanted:
        _refuse_problems(named)
    return profile, named, {name: value for name, value in wanted.items() if name not in named}, before


def check(environ):
    """Refuse a setting that ``apply`` would refuse, without changing anything."""
    _resolve(environ)


def apply(environ):
    """Fill in the selected profile. Repeating it changes nothing.

    With a profile an unknown name or value is refused: otherwise a misspelled
    exception would silently leave the switch on. Without one it is only
    reported, each switch keeps treating it as before.
    """
    profile, named, added, before = _resolve(environ)
    if profile == "off":
        for problem in _problems(named):
            _LOG.warning("%s; the engine ignores it", problem)
    if added == before:
        return  # a running server may call this again
    for name in before.keys() - added.keys():
        del environ[name]
    environ.update(added)
    environ[SUPPLIED] = ",".join(f"{name}={value}" for name, value in sorted(added.items()))
    if not added:
        del environ[SUPPLIED]
    _LOG.info("%s", summary(environ))


def leave_out(environ):
    """Forget a profile of this process or its parent, keep the switches named one by one.

    For an independent Replay: a profile chosen for playing must not reach the
    proof of what was played.
    """
    for name in _supplied(environ):
        del environ[name]
    environ.pop(SUPPLIED, None)
    environ.pop(PROFILE, None)


def summary(environ):
    """One line for a log: the profile and every switch that differs from it."""
    profile, named, _, _ = _resolve(environ)
    different = {name.removeprefix(PREFIX): value for name, value in sorted(named.items())
                 if name != PROFILE and SWITCHES.get(name, _SETTING).values is not None
                 and value != values(profile).get(name)}
    text = f"Gen II performance profile: {profile}"
    if different:
        text += "; set separately: " + ", ".join(f"{name}={value}" for name, value in different.items())
    return text
