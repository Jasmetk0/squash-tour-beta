"""One opt-in calendar for the ranking feedback experiment. Season zero only."""

LEGACY = "experiment.gen2.fax-w13.v1"
CHAIN = "experiment.gen2.fax-chain.v1"

# The published 80-event test calendar has two simultaneous events on W13,
# W20 and W55. Do not shift any dates to manufacture a second event.
TARGETS = {13: (17, 18), 20: (26, 27), 27: (36,), 34: (45,), 41: (54,), 48: (63,), 55: (72, 73)}
EVENT_WEEK = {
    f"FAX-ACCEPT-WT-{n:03}": target for target, numbers in TARGETS.items() for n in numbers
}
OFFSETS = {"fax-main": 7, "fax-close-main": 6, "fax-qualification": 5, "fax-draw": 1}


def windows(targets):
    stages = {}
    for target in targets:
        if not 9 <= target <= 60:
            raise ValueError("This FAX experiment needs an in-season notice and publication")
        for stage, offset in OFFSETS.items():
            cut = target - offset
            if cut in stages:
                raise ValueError("Overlapping FAX decision stages need separate command identities")
            stages[cut] = stage
    return dict(sorted(stages.items()))


def target_week(stages, week):
    if week not in stages:
        raise ValueError("FAX operation is outside its reviewed stage")
    return week + OFFSETS[stages[week]]


def select(adapter, selected, *, enabled):
    if adapter == CHAIN:
        if not enabled or selected != sorted(EVENT_WEEK):
            raise ValueError("FAX chain requires G2_FAX_CHAIN=1 and its exact ten Editions")
        return True
    legacy = ([f"FAX-ACCEPT-WT-{n:03}" for n in group] for group in ((17, 27), (17, 18, 26, 27)))
    if adapter != LEGACY or selected not in legacy:
        raise ValueError("Unexpected FAX selection")
    return False


# W19 contains four decisions and the notice for a fifth target. W20 has
# decisions for three later targets before playing both of its own Editions.
OVERLAP = {13: (17, 18), 20: (26, 27), 24: (32,), 25: (33,), 26: (34, 35), 27: (36,)}
OVERLAP_WEEKS = {
    f"FAX-ACCEPT-WT-{n:03}": target for target, numbers in OVERLAP.items() for n in numbers
}


def concurrent(targets):
    """At most one target per operation, with any number of Editions for that target."""
    schedule = {}
    for target in targets:
        for week, name in windows((target,)).items():
            due = schedule.setdefault(week, {})
            if name in due:
                raise ValueError("A target may occur only once in the decision calendar")
            due[name] = target
    return dict(sorted(schedule.items()))


def single_action(group):
    return next(iter(group)) if len(group) == 1 else "fax-window"


def checked_parts(due, action, data):
    if not due or action != single_action(due):
        raise ValueError("FAX operation is outside its reviewed stage")
    parts = data if action == "fax-window" else {action: data}
    if set(parts) != set(due) or any(type(value) is not dict for value in parts.values()):
        raise ValueError("A simultaneous FAX decision must include every due operation exactly once")
    if parts.get("fax-draw"):
        raise ValueError("A FAX draw cannot provide its own inputs")
    return parts
