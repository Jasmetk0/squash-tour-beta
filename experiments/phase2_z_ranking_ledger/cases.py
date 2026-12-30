"""Small, synthetic, deterministic I1 inputs. No historical package or DB needed.

Only the reference calculator supplies preceding snapshots. model_copy(update=...)
can deliberately inject invalid in-memory values past construction checks.
Those cases test parity with I1, never permission to load invalid public data.
"""
from __future__ import annotations

from dataclasses import replace
from random import Random

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.calendar_official import (
    CalendarDisciplinaryZero as Zero,
    CalendarRankingPlayer as Player,
    CalendarRankingResult as Result,
    CalendarRankingWeek as Week,
    calculate_calendar_official_ranking as stock,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy as Policy


def _week(t, w=52):
    season, index = divmod(t, w)
    return Week(season_index=season, week=index + 1)


def _player(pid, token, entry=0, w=52, retired=False):
    return Player(player_id=pid, tie_break_token=token, tour_entry_week=_week(entry, w),
                  retired=retired)


def _award(pid, edition, points=1, completed=1, w=52, *, delay=1, **fields):
    return Result(player_id=pid, edition_id=edition, main_points=points,
                  completed_week=_week(completed, w),
                  first_publication_week=_week(completed + delay, w),
                  source_fingerprint=f"source/{edition}/{pid}", **fields)


def _zero(pid, zid, t, duration=2, w=52, run="run", branch="branch"):
    return Zero(player_id=pid, zero_id=zid, effective_week=_week(t, w),
                duration_weeks=duration, run_id=run, branch_id=branch,
                source_fingerprint=f"penalty/{zid}")


def _input(w=52, target=6, best=2):
    return dict(
        run_id="run", branch_id="branch", run_calendar=RunCalendar(
            w, 37 if w == 61 else 1, 2000, target // w + 3),
        policy=Policy(policy_id=f"Best {best}", best_n=best), week=_week(target, w),
        players=(_player("a", "y"), _player("b", "x")),
        results=(), previous=None, disciplinary_zeros=(),
    )


def _ties():
    base = _input()
    # a's token loses. Earlier keys must override it, including previous rank.
    right = _award("b", "R", 5)
    mixed = (_award("a", "A", 5), right, _award("b", "B", 1))
    yield "sum", dict(base, results=mixed)
    yield "profile", dict(base, results=mixed[1:] + (_award("a", "A", 6),))
    yield "age", dict(base, results=(right, _award("a", "L", 5, 2)))
    yield "age-padding", dict(base, results=(
        right, _award("a", "L", 5), _award("a", "Z", 0, 0)))
    yield "no-age-on-zero", dict(base, results=(_award("a", "Z", 0),))
    yield "token", base
    lead = stock(**dict(base, week=_week(5), results=(_award("a", "L"),)))
    yield "prior-rank", dict(base, previous=lead)
    yield "prior-vs-new", dict(base, previous=stock(**dict(
        base, week=_week(5), players=base["players"][:1])))
    yield "compound", dict(base, results=(
        _award("a", "A", 3, qualification_points=4, terminal_status="abandoned"),
        _award("b", "B", 50, ranked=False), _award("b", "C", 6)))
    yield "unicode", dict(
        base, players=tuple(_player(pid, token) for pid, token in (
            ("x\0", "\U00010000"), ("x\n", "\ue000"), ("🏆", "e\u0301"),
            ("é", "é"), ("\x7f", "中"), ("e\u0301", "α"))),
        results=tuple(_award("🏆", eid) for eid in (
            "\U00010000", "\ue000", "élan", "e\u0301lan", "\0", "é")))
    yield "retired-and-debut", dict(base, players=(
        _player("a", "y", retired=True), _player("b", "x", 6)),
        results=(_award("a", "R"),))
    for label, amount in (("i64-limit", 2**63 - 1), ("unsigned", 2**64 - 1),
                          ("wide", 2**180 + 17)):
        yield label, dict(base, results=(_award("a", "L", amount),
                                        _award("b", "R", amount, qualification_points=1)))
    yield "sum-overflow", dict(base, results=(
        _award("a", "A", 2**63 - 1), _award("a", "B", 1), _award("b", "C", 2**63 - 1)))


def _boundaries():
    for w in (1, 3, 52, 61, 137):
        t = 2 * w
        base = _input(w, t)
        old = replace(base["run_calendar"], season_count=2)
        previous = stock(**dict(base, week=_week(t - 1, w), run_calendar=old))
        args = dict(base, previous=previous, policy=Policy(policy_id="season-3", best_n=3),
                    results=(_award("a", "expired", 40, w - 1, w),
                             _award("a", "retained", 2, w - 1, w, validity_weeks=w+1),
                             _award("a", "new", 1, t - 1, w),
                             _award("b", "custom", 20, t - 2, w, validity_weeks=1)),
                    disciplinary_zeros=(_zero("a", "expired", t - 1, 1, w),
                                        _zero("a", "current", t, 1, w)))
        yield f"W{w}-rollover-extension", args
        yield f"W{w}-reordered", dict(args, results=args["results"][::-1],
                                     players=args["players"][::-1],
                                     disciplinary_zeros=args["disciplinary_zeros"][::-1])
    base = _input()
    zeros = (_zero("a", "z2", 6), _zero("a", "z1", 5), _zero("a", "z0", 5))
    for count in (1, 2, 3):
        yield f"zeros-{count}", dict(base, results=(_award("a", "X"), _award("a", "Y")),
                                    disciplinary_zeros=zeros[:count])
    yield "wide-clock", dict(_input(2**65, 2**65 + 1),
                             results=(_award("a", "old", 2, 0, 2**65),
                                      _award("b", "now", 1, 2**65, 2**65)))
    yield "wide-duration", dict(base, disciplinary_zeros=(_zero("a", "wide", 5, 2**180),),
                                results=(_award("a", "wide", validity_weeks=2**180),))


def _invalid():
    base = _input()
    a, b = base["players"]
    r = _award("a", "A")
    z = _zero("a", "Z", 5)
    yield "legacy", dict(base, run_calendar=RunCalendar.legacy_fax())
    yield "week-outside-clock", dict(base, week=_week(60, 61))
    yield "duplicate-identity-first", dict(base, players=(a, a), results=(r, r))
    yield "duplicate-token", dict(base, players=(a, _player("b", "y")))
    yield "future-debut", dict(base, players=(a, _player("b", "x", 7)))
    yield "unknown", dict(base, results=(_award("?", "A", completed=7),))
    yield "duplicate-result", dict(base, results=(r, _award("a", "A", 0)))
    yield "duplicate-before-unknown", dict(base, players=(b,), results=(r, r))
    yield "future-publication", dict(base, results=(_award("a", "A", completed=6),))
    yield "same-week", dict(base, results=(_award("a", "A", delay=0),))
    yield "invalid-clock-unranked", dict(base, results=(
        r.model_copy(update={"completed_week": _week(60, 61), "ranked": False}),))
    for key, value in (("player_id", "?"), ("branch_id", "foreign"),
                       ("run_id", "foreign"), ("duration_weeks", 0),
                       ("effective_week", _week(7))):
        yield "zero-" + key, dict(base, disciplinary_zeros=(z.model_copy(update={key: value}),))
    yield "duplicate-zero", dict(base, disciplinary_zeros=(z, z))
    yield "zero-validity-injection", dict(base, results=(r.model_copy(update={"validity_weeks": 0}),))
    prev = stock(**dict(base, week=_week(5)))
    for key, value in (("run_id", "wrong"), ("branch_id", "wrong"), ("week", _week(4)),
                       ("input_fingerprint", "bad"), ("rows", prev.rows[::-1])):
        yield "previous-" + key, dict(base, previous=prev.model_copy(update={key: value}))
    for key, value in (("start_year", 2001), ("season_count", 1),
                       ("weeks_per_year", 61), ("season_start_year_week", 2)):
        yield "previous-clock-" + key, dict(base, previous=prev,
                                           run_calendar=replace(base["run_calendar"], **{key: value}))


def named():
    """Labelled pure-kernel examples, including intentional rejections."""
    yield "empty", dict(_input(), players=())
    yield "week-one", _input(target=0)
    yield from _ties()
    yield from _boundaries()
    yield from _invalid()


def fuzz(seed):
    """Bounded synthetic case with its own injected seed, independent of global RNG."""
    rng = Random(seed)
    w = rng.choice((1, 2, 7, 52, 61, 137))
    t = rng.randint(2, 4 * w + 1)
    args = _input(w, t, rng.choice((1, 2, 3, 15, 64)))
    # Force occasional wide-integer fallbacks while exercising ordinary kernels
    # on most seeds, even for many awards per player.
    points = (0, 1, 2, 3, 5, 2**70 if seed % 13 == 0 else 8)
    players, results, zeros = [], [], []
    for i in range(rng.randrange(1, 10)):
        pid = rng.choice(("é", "e\u0301", "a", "\0", "😀")) + str(i)
        entry = rng.choice((0, t - 1, t))
        players.append(_player(pid, str(100 - i), entry, w, rng.random() < 0.1))
        for j in range(rng.choice((0, 1, 2, 4, 18))):
            completed = rng.randrange(t)
            results.append(_award(
                pid, f"E{j}", rng.choice(points), completed, w,
                delay=rng.randint(1, t - completed), qualification_points=rng.randrange(3),
                ranked=rng.random() > 0.2, terminal_status=rng.choice(("abandoned", "completed")),
                validity_weeks=rng.choice((None, 1, w + 1))))
        for j in range(rng.randrange(3)):
            zeros.append(_zero(pid, f"{i}-{j}", rng.randrange(t+1), rng.randint(1, w+1), w))
    for items in (players, results, zeros):
        rng.shuffle(items)
    args.update(players=tuple(players), results=tuple(results), disciplinary_zeros=tuple(zeros))
    if seed % 2:
        args["previous"] = stock(**dict(args, week=_week(t-1, w),
                                        players=tuple(p for p in players
                                                      if p.tour_entry_week != args["week"]),
                                        results=(), disciplinary_zeros=()))
    if seed % 7 == 0:
        args["players"] += (players[0],)
    return args


def rolling(seed):
    """Feed all calls in order to the same candidate instance, including failures."""
    rng = Random(seed)
    w = rng.choice((3, 52, 61))
    base = _input(w, w+2)
    old = _award("a", "old", 5, 0, w, validity_weeks=1)
    live = _award("b", "live", 2, w, w, validity_weeks=11)
    args = dict(base, results=(old, live))
    for step, (label, changes) in enumerate((
        ("start", {}),
        ("correct-expired", dict(results=(_award("a", "old", 7, 0, w, validity_weeks=1), live))),
        ("correct-live", dict(results=(old, live.model_copy(update={"main_points": 3})))),
        ("remove", dict(results=(old,))),
        ("reinsert", dict(results=(live, old))),
        ("zero", dict(disciplinary_zeros=(_zero("b", "z", w+7, 2, w),))),
        ("retire", dict(players=(_player("a", "y"), _player("b", "x", retired=True)))),
        ("policy", dict(policy=Policy(policy_id="other", best_n=1))),
    )):
        args = dict(args, **changes, week=_week(w + 2 + step, w))
        if step == 0:
            args["run_calendar"] = replace(args["run_calendar"], season_count=10)
        yield label, args
        args = dict(args, previous=stock(**args))
    yield "stale", args
    original = dict(args, week=_week(w+10, w))
    yield "A", original
    yield "B", dict(original, run_id="other", branch_id="other", previous=None,
                    results=(old,), disciplinary_zeros=())
    yield "A-return", original
    yield "different-previous", dict(original, previous=stock(**dict(
        args, previous=None, results=(), disciplinary_zeros=())))
    yield "A-return-again", original
