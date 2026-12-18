"""Fresh-process ORM exclusion control for synthetic four-edition FAX setup."""

import importlib.abc
import runpy
import sys

_TARGETS = {
    "build": "tests.api.gen2_fax_four_synthetic_fixture",
    "replay": "tools.audit_gen2_fax_saved_pilot",
}
_BLOCKED = ("sqlalchemy", "beta_engine.infrastructure.db")


def _prohibited(module):
    return any(module == prefix or module.startswith(prefix + ".") for prefix in _BLOCKED)


class _RejectStockORM(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if _prohibited(fullname):
            raise ImportError("Unexpected Gen I ORM import while validating a FAX setup frame: " + fullname)


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in _TARGETS:
        raise SystemExit("Use: python -m tools.probe_gen2_fax_frame_without_orm build|replay [arguments]")
    mode = sys.argv.pop(1)
    if mode == "replay" and [v for i, v in enumerate(sys.argv[1:], 1) if sys.argv[i-1] == "--mode"] != ["four-setup"]:
        raise SystemExit("This import guard proves only the pure four-setup audit; use --mode four-setup")
    if any(_prohibited(name) for name in sys.modules):
        raise SystemExit("Run this guard in a fresh process without any stock ORM imports")
    sys.meta_path.insert(0, _RejectStockORM())
    runpy.run_module(_TARGETS[mode], run_name="__main__", alter_sys=True)


if __name__ == "__main__":
    main()
