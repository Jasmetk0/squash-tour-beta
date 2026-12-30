"""Y1 Native Cup grammar. Valid proper prefixes are useful witnesses too."""

import random

CHAIN = (
    "create",
    "schedule",
    "week2",
    "week3",
    "submit",
    "approve",
    "draw",
    "semis",
    "final",
    "confirm",
    "publish",
)
READS = ("read", "reopen", "reject-save", "reject-restore", "audit", "restart")
FIELDS = {"version", "seed", "weeks", "players", "rng", "operations"}
RNG = ("logical-week.v2", "sport-rng.v3")


def valid(case):
    if not isinstance(case, dict) or set(case) != FIELDS:
        return False
    if not all(type(case[k]) is int for k in ("version", "seed", "weeks", "players")):
        return False
    if case["version"] != 1 or case["weeks"] not in (52, 61) or case["rng"] not in RNG:
        return False
    if not (8 <= case["players"] <= 24 and 1 <= case["seed"] < 2**31):
        return False
    ops = case["operations"]
    if not isinstance(ops, list) or not 1 <= len(ops) <= 80 or ops[0] != "create":
        return False
    stage = 0
    forked = restored = False
    for op in ops:
        if op in READS:
            continue
        if op == "fork" and stage == 3 and not forked:
            forked = True
        elif op == "restore-draw" and stage == 9 and not restored:
            stage = 7
            restored = True
        elif stage < len(CHAIN) and op == CHAIN[stage]:
            stage += 1
        else:
            return False
    return True


def generate(seed, size):
    """The generator owns its own stream. It never advances an engine RNG."""
    gen = random.Random(seed)
    ops = []
    for op in CHAIN:
        ops.append(op)
        if gen.randrange(3) == 0:
            ops.append(gen.choice(READS[:4]))
        if op == "week2":
            if size == "quick":
                ops.extend(["reject-save", "reopen"])
                break
            if size == "replay" or gen.getrandbits(1):
                ops.append("fork")
        if op == "final" and size == "replay":
            ops.extend(["restore-draw", "reopen", "semis", "final"])
    if size == "replay":
        ops.extend(["restart", "audit"])
    return dict(
        version=1,
        seed=gen.choice([802, 803]),
        weeks=gen.choice([52, 61]),
        players=gen.choice([8, 12, 16, 24]),
        rng=gen.choice(RNG),
        operations=ops,
    )
