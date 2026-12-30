"""Late imports keep engine profile selection ahead of engine imports."""


def resolve(name):
    if name == "stock":
        from .inputs import stock
        return stock
    if name == "batch":
        from .batch import calculate
        return calculate
    if name == "heap":
        from functools import partial
        from .batch import calculate
        return partial(calculate, strategy="heap")
    if name == "native":
        from .native import calculate
        return calculate
    if name == "ledger":
        from .ledger import Ledger
        return Ledger()
    raise ValueError(f"unknown variant {name!r}")
