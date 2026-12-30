"""R2 lab only. Resource decisions for the existing match pool, no sporting inputs."""

from __future__ import annotations

import math
from dataclasses import dataclass

VERSION = "r2.v1"
MAX_CHILDREN = 4
MAX_QUEUE = 2


@dataclass(frozen=True)
class Config:
    variant: str = "off"
    cold_min: int = 16
    warm_min: int = 2
    idle_ms: float = 1000.0
    cooldown_ms: float = 250.0
    queue: int = 2
    version: str = VERSION


@dataclass(frozen=True)
class Costs:
    start_ms: float  # time to first greeting after parent launch
    compute_ms: float  # one parent match
    ipc_ms: float  # parent service per worker match
    launch_ms: float = 0.0  # synchronous cost per new child

    def valid(self) -> bool:
        return (
            all(
                _ms(value)
                for value in (
                    self.start_ms,
                    self.compute_ms,
                    self.ipc_ms,
                    self.launch_ms,
                )
            )
            and self.compute_ms > 0
            and self.ipc_ms > 0
            and self.start_ms + self.launch_ms > 0
        )


@dataclass(frozen=True)
class Inputs:
    matches: int
    cap: int | None
    live: int = 0
    ready: int = 0
    idle_ms: float = 0.0
    failed: bool = False
    can_spawn: bool = True
    replay: bool = False
    busy: bool = False
    since_close_ms: float | None = None


@dataclass(frozen=True)
class Decision:
    keep: int  # total pool target, not a number to add
    use: bool  # route this turn through the existing match source
    queue: int  # depth per child, zero for no new requests
    reason: str
    predicted_ms: float | None = None


def engine_cap() -> int:
    """Ask the pinned engine at a boundary. Never undo charges for existing helpers."""
    from beta_engine.experiment_gen2 import match_workers as mw

    try:
        if mw._mode() is None or mw.other_helpers():
            return 0
        cap = mw._count()
        return min(cap, MAX_CHILDREN) if type(cap) is int and cap >= 2 else 0
    except (OSError, ValueError, RuntimeError, AttributeError):
        return 0


def _ms(value) -> bool:
    # Bounded before float conversion so malformed traces cannot overflow a fit.
    return type(value) in (float, int) and 0 <= value <= 1e12


def _valid_config(c: Config) -> bool:
    return (
        c.version == VERSION
        and c.variant in ("A", "B")
        and type(c.cold_min) is int
        and type(c.warm_min) is int
        and 2 <= c.warm_min <= c.cold_min
        and _ms(c.idle_ms)
        and _ms(c.cooldown_ms)
        and type(c.queue) is int
        and 1 <= c.queue <= MAX_QUEUE
    )


def _valid_input(x: Inputs) -> bool:
    return (
        type(x.matches) is int
        and 0 <= x.matches <= 2**31 - 1
        and type(x.live) is int
        and type(x.ready) is int
        and 0 <= x.ready <= x.live <= MAX_CHILDREN
        and all(
            type(flag) is bool for flag in (x.failed, x.can_spawn, x.replay, x.busy)
        )
        and _ms(x.idle_ms)
        and (x.since_close_ms is None or _ms(x.since_close_ms))
    )


def _stop(reason: str) -> Decision:
    return Decision(0, False, 0, reason)


def _hold(x: Inputs, config: Config, live: int, reason: str) -> Decision:
    if live and x.idle_ms >= config.idle_ms:
        return _stop("idle_expired")
    return Decision(live, False, 0, reason)


def _forecast(n: int, width: int, costs: Costs, *, cold: bool) -> float:
    # Deliberately conservative. No credit for Preview think time or for the
    # parent playing while children import. Charge every accepted reply.
    startup = costs.start_ms + width * costs.launch_ms if cold else 0.0
    return startup + math.ceil(n / width) * costs.compute_ms + n * costs.ipc_ms


def decide(
    x: Inputs, config: Config = Config(), costs: Costs | None = None
) -> Decision:
    """Decide only at a turn boundary. Drain before acting on changes while busy."""
    if x.busy is True and type(x.live) is int and 0 <= x.live <= MAX_CHILDREN:
        return Decision(x.live, False, 0, "drain")
    if not _valid_input(x):
        return _stop("invalid")
    if config.variant == "off":
        return _stop("disabled")
    if not _valid_config(config):
        return _stop("config")
    if x.replay:
        return _stop("replay")
    if x.failed or x.live == 1:
        return _stop("failure")
    if type(x.cap) is not int or x.cap < 2:
        return _stop("budget")
    if not isinstance(costs, Costs) or not costs.valid():
        return _stop("unfitted")

    cap = min(MAX_CHILDREN, x.cap)
    live = min(cap, x.live)
    if x.matches < 2:
        return _hold(x, config, live, "small")
    if not live:
        if not x.can_spawn:
            return _stop("spawn_blocked")
        if x.since_close_ms is not None and x.since_close_ms < config.cooldown_ms:
            return _stop("cooldown")

    # Never grow a live pool or replace failed children. Retain ready children
    # first on a budget cut. A warming pool can still finish its initial turn.
    cold = min(x.ready, live) < 2
    width = live or min(cap, x.matches)
    if config.variant == "A":
        startup = costs.start_ms + width * costs.launch_ms
        if cold and (
            x.matches < config.cold_min or x.matches * costs.compute_ms < 2 * startup
        ):
            return _hold(x, config, live, "startup")
        if x.matches < config.warm_min:
            return _hold(x, config, live, "small")
        return Decision(
            width, True, config.queue, "threshold_cold" if cold else "threshold_warm"
        )

    # B: only pay to launch as many as help. On ties choose fewer. A live pool
    # has sunk launch cost, but missing greetings still carry uncertainty.
    choices = (width,) if live else range(2, width + 1)
    forecast, target = min(
        (_forecast(x.matches, k if cold else min(k, x.ready), costs, cold=cold), k)
        for k in choices
    )
    if forecast >= x.matches * costs.compute_ms:
        return _hold(x, config, live, "cost")
    return Decision(
        target, True, config.queue, "cost_cold" if cold else "cost_warm", forecast
    )
