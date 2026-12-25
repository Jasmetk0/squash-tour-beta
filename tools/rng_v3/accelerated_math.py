"""Optional Clang trial. Unsupported inputs run the same Python contract."""

from types import SimpleNamespace
from beta_engine.core import numerics_v3 as kernel


def _guard(fast, standard):
    def operation(*args):
        value = fast(*args)
        return standard(*args) if value is None else value

    return operation


def operations():
    import _rng_v3 as native

    if not hasattr(native, "fast_exp"):
        raise RuntimeError("The fast arithmetic trial requires Clang with 384-bit _BitInt support")
    exp = _guard(native.fast_exp, kernel.exp)
    log = _guard(native.fast_log, kernel.log)
    power = _guard(native.fast_power, kernel.stamina_power)

    def total(values):
        items = tuple(values)
        result = native.fast_total(items)
        return kernel.total(items) if result is None else result

    math = SimpleNamespace(
        exp=exp,
        log=log,
        expm1=kernel.expm1,
        log1p=kernel.log1p,
        cos=_guard(native.fast_cos, kernel.cos),
        sqrt=_guard(native.fast_sqrt, kernel.sqrt),
        pi=kernel.pi,
    )
    return SimpleNamespace(exp=exp, log=log, stamina_power=power, total=total, math=math)
