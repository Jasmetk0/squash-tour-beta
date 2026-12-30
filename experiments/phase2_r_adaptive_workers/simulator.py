"""Fit and replay R1 traces offline. This module never executes or mutates matches."""

from __future__ import annotations

import argparse
import json
from collections import Counter, deque
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from statistics import median

from .policy import (
    MAX_CHILDREN,
    MAX_QUEUE,
    Config,
    Costs,
    Decision,
    Inputs,
    _ms,
    decide,
)


@dataclass(frozen=True)
class Slot:
    """Observed serial costs. No timing from this Slot is passed to the scheduler."""

    size: int
    compute_ms: float  # total parent play time, divided evenly across this slot
    wall_ms: float  # includes preview_ms, excludes gap_ms
    gap_ms: float = 0.0
    preview_ms: float = 0.0
    cap: int | None = MAX_CHILDREN
    cancelled: bool = False
    replay: bool = False

    def __post_init__(self):
        if type(self.size) is not int or self.size < 0:
            raise ValueError("Invalid trace size")
        if not all(
            _ms(v)
            for v in (self.compute_ms, self.wall_ms, self.gap_ms, self.preview_ms)
        ):
            raise ValueError("Invalid trace timing")
        if self.size and not self.cancelled and not self.compute_ms:
            raise ValueError("Serial timing must include parent match computation")
        if self.cap is not None and (type(self.cap) is not int or self.cap < 0):
            raise ValueError("Invalid trace cap")
        if type(self.cancelled) is not bool or type(self.replay) is not bool:
            raise ValueError("Invalid trace flags")
        if self.wall_ms + 0.01 < self.compute_ms + self.preview_ms:
            raise ValueError("Overlapping serial timings")


@dataclass
class _Child:
    greeting: float
    pending: deque = field(default_factory=deque)  # turn ID, completion time


class _Clock:
    """Small deterministic event loop. There is one control thread and one pool."""

    def __init__(self, environment: Costs):
        self.now = 0.0
        self.env = environment
        self.children = []
        self.last_use = 0.0
        self.last_close = None
        self.peak_pending = 0

    def resize(self, keep: int) -> int:
        # Only at a boundary. Pending replies here can belong only to a
        # cancelled Preview. Retain the earliest-ready children first.
        if self.children and not keep:
            self.last_close = self.now
        del self.children[keep:]
        spawned = keep - len(self.children)
        self.now += self.env.launch_ms * spawned
        self.children.extend(
            _Child(self.now + self.env.start_ms) for _ in range(spawned)
        )
        return spawned

    def request(self, turn, depth, remaining, play_ms):
        for level in range(depth):
            for child in self.children:
                if not remaining:
                    return 0
                if child.greeting > self.now or len(child.pending) > level:
                    continue
                self.now += self.env.ipc_ms / 2
                start = (
                    max(self.now, child.pending[-1][1]) if child.pending else self.now
                )
                child.pending.append((turn, start + play_ms))
                self.peak_pending = max(
                    self.peak_pending, sum(len(c.pending) for c in self.children)
                )
                remaining -= 1
        return remaining

    def reply(self):
        # A greeting may precede the next result. Wake and refill then.
        when, index = min(
            (child.pending[0][1], i)
            for i, child in enumerate(self.children)
            if child.pending
        )
        greeting = min(
            (c.greeting for c in self.children if c.greeting > self.now), default=when
        )
        if greeting < when:
            self.now = greeting
            return None
        turn, _ = self.children[index].pending.popleft()
        self.now = max(self.now, when) + self.env.ipc_ms / 2
        return turn

    def play(self, turn: int, slot: Slot, decision: Decision) -> tuple[int, int, int]:
        play_ms = (
            slot.compute_ms / slot.size
            if slot.size and slot.compute_ms
            else self.env.compute_ms
        )
        waiting = self.request(turn, decision.queue, slot.size, play_ms)
        self.now += slot.preview_ms
        if slot.cancelled:
            return 0, 0, slot.size - waiting
        if not decision.use:
            self.now += slot.compute_ms
            return slot.size, 0, 0

        parent = accepted = 0
        while parent + accepted < slot.size:
            waiting = self.request(turn, decision.queue, waiting, play_ms)
            if any(child.pending for child in self.children):
                # Old speculative replies incur service but never count.
                if self.reply() == turn:
                    accepted += 1
            else:
                # The stock parent advances one match, then checks greetings.
                self.now += play_ms
                parent += 1
                waiting -= 1
        return parent, accepted, 0

    def inputs(self, slot):
        return Inputs(
            slot.size,
            slot.cap,
            len(self.children),
            sum(c.greeting <= self.now for c in self.children),
            self.now - self.last_use,
            replay=slot.replay,
            since_close_ms=None
            if self.last_close is None
            else self.now - self.last_close,
        )


def replay(
    slots,
    variant: str,
    costs: Costs,
    *,
    environment: Costs | None = None,
    config: Config | None = None,
) -> dict:
    """Replay one process from cold. Costs train the policy, environment prices the trace."""
    config = config or Config(variant=variant)
    if variant not in ("serial", "stock", "A", "B") or config.variant != variant:
        raise ValueError("Unknown or inconsistent replay variant")
    if not costs.valid() or (environment is not None and not environment.valid()):
        raise ValueError("A valid timing model is required")
    clock = _Clock(environment or costs)
    counts, reasons = Counter(), Counter()
    timeline, started = [], False
    wall = 0.0
    for turn, slot in enumerate(slots):
        clock.now += slot.gap_ms
        start = clock.now
        x = clock.inputs(slot)
        if variant == "serial":
            decision = Decision(0, False, 0, "serial")
        elif variant == "stock":
            # Pinned prepare() starts once, even ahead of a singleton.
            keep = x.live
            if not started and not x.replay:
                keep = min(MAX_CHILDREN, x.cap) if x.cap and x.cap >= 2 else 0
                started = True
            use = bool(keep and x.matches >= 2 and not x.replay)
            decision = Decision(keep, use, MAX_QUEUE if use else 0, "stock")
        else:
            decision = decide(x, config, costs)
        spawned = clock.resize(decision.keep)
        parent, accepted, discarded = clock.play(turn, slot, decision)
        # Non-match work is serial and held fixed across counterfactuals.
        clock.now += max(0.0, slot.wall_ms - slot.compute_ms - slot.preview_ms)
        if decision.use:
            clock.last_use = clock.now
        elapsed = clock.now - start
        wall += elapsed
        counts.update(
            parent=parent, accepted=accepted, discarded=discarded, spawned=spawned
        )
        reasons[decision.reason] += 1
        timeline.append(
            dict(
                size=slot.size,
                ready=x.ready,
                live=decision.keep,
                wall_ms=elapsed,
                parent=parent,
                accepted=accepted,
                discarded=discarded,
                spawned=spawned,
                reason=decision.reason,
            )
        )
    return dict(
        counts,
        wall_ms=wall,
        elapsed_ms=clock.now,
        peak_pending=clock.peak_pending,
        reasons=dict(reasons),
        timeline=timeline,
    )


def _events(row):
    # L5 can start helpers on zero-match commands before the draw. Keep those
    # commands in their true order even if the published object sorted its keys.
    commands = row.get("commands")
    if (
        isinstance(commands, dict)
        and commands
        and all(key.split("-", 1)[0].isdigit() for key in commands)
    ):
        order = sorted(commands, key=lambda key: int(key.split("-", 1)[0]))
        return [commands[key] for key in order]
    return row["slots"]


def _eligible(row):
    return (
        row["status"] == "PASS"
        and row.get("profile", True) is True
        and not row.get("verify")
        and row["mode"] in ("serial", "stock", "cap2", "cap3", "cap4")
    )


def _check_identity(rows):
    if (
        len({(r.get("base"), r.get("sources"), r.get("native_sha256")) for r in rows})
        > 1
    ):
        raise ValueError("Mixed engine or binary fingerprints")
    signatures = {}
    for row in rows:
        key = row["case"], str(row["seed"])
        if signatures.setdefault(key, row.get("signature")) != row.get("signature"):
            raise ValueError("Sporting signatures differ")


def _points(rows) -> dict:
    samples = dict(start_ms=[], compute_ms=[], ipc_ms=[], launch_ms=[])
    for row in rows:
        mode = row["mode"]
        slots = _events(row)
        if mode == "serial":
            for slot in slots:
                size, elapsed = slot["size"], slot.get("compute_ms", 0)
                if _ms(elapsed) and elapsed and size > 0 and not slot.get("cancelled"):
                    samples["compute_ms"].append(elapsed / size)
            continue

        spawned = row["spawned"]
        if type(spawned) is not int or spawned < 0:
            raise ValueError("Invalid spawned count")
        greetings = row.get("worker", {}).get("greeting_ms") or [
            s["start_ms"] for s in slots if s.get("start_ms")
        ]
        launches = [s["launch_ms"] for s in slots if s.get("launch_ms")]
        if not all(_ms(ms) for ms in greetings + launches):
            raise ValueError("Invalid launch or greeting")
        if spawned and launches:
            launch = sum(launches)
            samples["launch_ms"].append(launch / spawned)
            if greetings:
                samples["start_ms"].append(max(0.0, min(greetings) - launch))
        for slot in slots:
            accepted = slot["accepted"]
            ipc = slot.get("ipc_ms", 0)
            if _ms(ipc) and ipc and accepted > 0 and not slot.get("cancelled"):
                samples["ipc_ms"].append(ipc / accepted)
    return samples


def _model(samples) -> Costs:
    missing = [key for key, values in samples.items() if not values]
    if missing:
        raise ValueError(f"Missing timings for {missing}")
    costs = Costs(**{key: median(values) for key, values in samples.items()})
    if not costs.valid():
        raise ValueError("Invalid timing model")
    return costs


def fit(rows) -> Costs:
    """Robust component fit on a single backend, before any held-out scoring."""
    rows = [r for r in rows if _eligible(r)]
    _check_identity(rows)
    if len({r["backend"] for r in rows}) != 1:
        raise ValueError("Fit needs one backend")
    return _model(_points(rows))


def _slots(row) -> list[Slot]:
    return [
        Slot(
            s["size"],
            s.get("compute_ms", 0) if s["size"] else 0,
            s["wall_ms"],
            s.get("gap_ms", 0),
            s.get("preview_ms", 0),
            s.get("cap", MAX_CHILDREN),
            s.get("cancelled", False),
            s.get("replay", False),
        )
        for s in _events(row)
    ]


def _pair_key(row):
    return (
        row["case"],
        str(row["seed"]),
        row["block"],
        row.get("profile"),
        tuple(s["size"] for s in _events(row)),
    )


def _observations(held):
    observed = {}
    for row in held:
        if row["mode"] == "stock" and _events(row):
            ms = sum(s["wall_ms"] for s in _events(row))
            observed.setdefault(_pair_key(row), []).append(ms)
    return observed


def _trained_forecast(slots, costs):
    """Price the same operations with only training match costs and fixed serial overhead."""
    forecast = []
    for slot in slots:
        compute = 0.0 if slot.cancelled else slot.size * costs.compute_ms
        overhead = slot.wall_ms - slot.compute_ms
        forecast.append(replace(slot, compute_ms=compute, wall_ms=overhead + compute))
    return replay(forecast, "stock", costs)["wall_ms"]


def _sensitivity(slots, costs, environment):
    """Individual changes to lifecycle parameters, keeping the data split fixed."""
    alternatives = {
        "queue1": dict(queue=1),
        "idle0": dict(idle_ms=0.0),
        "cooldown0": dict(cooldown_ms=0.0),
    }
    out = {}
    fields = ("wall_ms", "spawned", "accepted", "peak_pending")
    for variant in ("A", "B"):
        for label, options in alternatives.items():
            config = Config(variant, **options)
            model = replay(
                slots, variant, costs, environment=environment, config=config
            )
            out[f"{variant}.{label}"] = {k: model[k] for k in fields}
    return out


def compare(rows, *, train_seeds, backend: str) -> dict:
    """Fit on named seeds, score on separate serial traces. No reshuffling by performance."""
    selected = [r for r in rows if r["backend"] == backend and _eligible(r)]
    _check_identity(selected)
    train_seeds = set(map(str, train_seeds))
    train = [r for r in selected if str(r["seed"]) in train_seeds]
    held = [r for r in selected if str(r["seed"]) not in train_seeds]
    if not train_seeds or train_seeds != {str(r["seed"]) for r in train}:
        raise ValueError("Requested training seeds are missing")
    if not any(r["mode"] == "serial" and _events(r) for r in held):
        raise ValueError("No held-out serial traces")
    train_points = _points(train)
    costs = _model(train_points)

    # Realized prices are hidden from both policies. No replacement with
    # training prices in case of sparse validation data.
    held_points = _points(held)
    environment = _model(held_points)
    observed = _observations(held)
    variants = ("serial", "stock", "A", "B")
    records, errors, forecast_errors = [], [], []
    for row in held:
        if row["mode"] != "serial" or not _events(row):
            continue
        slots = _slots(row)
        models = {v: replay(slots, v, costs, environment=environment) for v in variants}
        record = {
            key: row.get(key) for key in ("case", "seed", "block", "order", "profile")
        }
        record["models"] = models
        record["sensitivity"] = _sensitivity(slots, costs, environment)
        if paired := observed.get(_pair_key(row)):
            actual = median(paired)
            record["trained_stock_ms"] = _trained_forecast(slots, costs)
            forecast_errors.append(abs(record["trained_stock_ms"] - actual))
            record["observed_stock_ms"] = actual
            errors.append(abs(models["stock"]["wall_ms"] - actual))
        records.append(record)

    return dict(
        schema="r2.replay.v1",
        backend=backend,
        train_seeds=sorted(train_seeds),
        held_seeds=sorted({str(r["seed"]) for r in held}),
        configs={v: asdict(Config(variant=v)) for v in ("A", "B")},
        costs=asdict(costs),
        train_n={k: len(v) for k, v in train_points.items()},
        environment=asdict(environment),
        held_n={k: len(v) for k, v in held_points.items()},
        stock_paired_n=len(errors),
        stock_median_absolute_error_ms=median(errors) if errors else None,
        trained_stock_median_absolute_error_ms=median(forecast_errors)
        if forecast_errors
        else None,
        simulated_median_ms={
            v: median(r["models"][v]["wall_ms"] for r in records) for v in variants
        },
        records=records,
    )


def fit_only(rows, backend, train_seeds):
    """Keep admission usable when held-out dispatch measurements are absent."""
    seeds = set(map(str, train_seeds))
    selected = [
        r
        for r in rows
        if r["backend"] == backend and str(r["seed"]) in seeds and _eligible(r)
    ]
    if not seeds or {str(r["seed"]) for r in selected} != seeds:
        raise ValueError("Missing training seeds")
    return dict(
        schema="r2.fit.v1",
        backend=backend,
        train_seeds=sorted(seeds),
        costs=asdict(fit(selected)),
        validation="NOT RUN",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rows", type=Path, nargs="+")
    parser.add_argument("--backend", required=True)
    parser.add_argument("--train-seeds", nargs="+", required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--fit-only", action="store_true")
    args = parser.parse_args()
    rows = [
        json.loads(line)
        for path in args.rows
        for line in path.read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]
    result = (fit_only if args.fit_only else compare)(
        rows, train_seeds=args.train_seeds, backend=args.backend
    )
    text = json.dumps(result, sort_keys=True, indent=2, allow_nan=False)
    if args.output:
        args.output.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)


if __name__ == "__main__":
    main()
