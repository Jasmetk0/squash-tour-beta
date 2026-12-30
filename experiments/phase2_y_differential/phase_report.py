"""Descriptive within-operation timings for complete, aligned Y pairs."""

import math

from .performance import distribution, paired


_CLOCKS = ("wall_s", "cpu_s")


def _valid_clock(t):
    try:
        return type(t) in (int, float) and t >= 0 and math.isfinite(t)
    except OverflowError:
        return False


def _layout(samples):
    if not isinstance(samples, list) or not samples:
        raise ValueError("missing operation samples")
    layout = []
    for index, sample in enumerate(samples):
        if not isinstance(sample, dict):
            raise ValueError(f"invalid sample at {index}")
        position = sample.get("index", index)
        operation = sample.get("operation")
        phases = sample.get("phases")
        if (
            type(position) is not int
            or position != index
            or not isinstance(operation, str)
            or not operation
            or not isinstance(phases, dict)
        ):
            raise ValueError(f"invalid operation or missing phases at {index}")
        for name, clocks in phases.items():
            if (
                not isinstance(name, str)
                or not name
                or not isinstance(clocks, dict)
                or clocks.keys() != set(_CLOCKS)
                or not all(_valid_clock(t) for t in clocks.values())
            ):
                raise ValueError(f"invalid phase timing at {index} ({operation})")
        layout.append((operation, tuple(phases)))
    return layout


def _validate(pairs):
    if not pairs:
        raise ValueError("no pairs")
    expected = None
    for i, pair in enumerate(pairs):
        if (
            not isinstance(pair, dict)
            or pair.get("status", "PASS") != "PASS"
            or pair.get("order") not in ("AB", "BA")
            or pair.get("case_sha256") != pairs[0].get("case_sha256")
            or not isinstance(pair.get("runs"), dict)
            or pair["runs"].keys() != {"A", "B"}
        ):
            raise ValueError(f"incomplete or mismatched pair {i}")
        for side, run in pair["runs"].items():
            if not isinstance(run, dict) or run.get("status", "PASS") != "PASS":
                raise ValueError(f"incomplete pair {i} leg {side}")
            layout = _layout(run.get("samples"))
            if expected is None:
                expected = layout
            compared = pair.get("compared", len(layout))
            if (
                layout != expected
                or type(compared) is not int
                or compared != len(layout)
            ):
                raise ValueError(f"operation or phase mismatch at pair {i} leg {side}")
    return expected


def _summary(a, b):
    result = paired(a, b)
    result["delta_s"] = distribution([y - x for x, y in zip(a, b, strict=True)])
    for stats in result.values():
        if stats is not None:
            del stats["p95"]
            if not all(math.isfinite(value) for value in stats.values()):
                raise ValueError("timing statistics exceed numeric range")
    return result


def _timing(pairs, index, phase, field):
    columns = [
        [pair["runs"][side]["samples"][index]["phases"][phase][field] for pair in pairs]
        for side in "AB"
    ]
    overall = _summary(*columns)
    by_order = {}
    for order in ("AB", "BA"):
        positions = [i for i, pair in enumerate(pairs) if pair["order"] == order]
        if positions:
            group = _summary(*[[col[i] for i in positions] for col in columns])
            ratio = group["ratio"] or {}
            by_order[order] = dict(
                n=len(positions),
                delta_s_p50=group["delta_s"]["p50"],
                ratio_n=ratio.get("n", 0),
                ratio_p50=ratio.get("p50"),
            )
    return dict(**overall, by_order=by_order)


def summarize_phases(pairs):
    """Match complete input by ordinal before dropping empty phase maps.

    The producer owns which phases to instrument. Key order must match across
    legs but cannot prove chronology after canonical JSON serialization.
    """
    layout = _validate(pairs)
    operations = []
    for i, (operation, names) in enumerate(layout):
        if names:
            phases = {
                name: {field: _timing(pairs, i, name, field) for field in _CLOCKS}
                for name in names
            }
            operations.append(dict(index=i, operation=operation, phases=phases))
    return dict(
        n=len(pairs),
        order="".join(p["order"] for p in pairs),
        operations_per_leg=len(layout),
        operations=operations,
        note=(
            "Observed ranges only. Paired B-A seconds and B/A by execution order. "
            "Zero A timings remain in deltas and are omitted from ratios. "
            "Clock resolution can produce zero samples."
        ),
    )
