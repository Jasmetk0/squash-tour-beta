# SQLAlchemy pool reset listener

On `642e209574408af660c8c44713e6e6133812aad9`, Python 3.11.16 with the
project's Fast CI lock installed SQLAlchemy 2.1.6.
The interpreter used SQLite 3.53.1. Start a fresh interpreter
with `PYTHONPATH=src:.` from the same checkout. Save the following code
verbatim as a temporary file outside the repository and run it with
`"$PYTHON" -B "$FILE"`. The SHA-256 of that Python block, including
its terminating newline, is in [the observations](warnings.json).

```python
"""Record listener warnings before and after importing production hooks."""

import json
import sqlite3
import sys
import warnings

import sqlalchemy
from sqlalchemy import create_engine, event
from sqlalchemy.pool import Pool


def exercise():
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        engine = create_engine("sqlite:///:memory:")
        try:
            with engine.connect() as connection:
                result = connection.exec_driver_sql("SELECT 1").scalar_one()
        finally:
            engine.dispose()
    assert result == 1
    return [[entry.category.__name__, str(entry.message)] for entry in seen]


assert "beta_engine.infrastructure.db.saved_v2_hooks" not in sys.modules
first = exercise()
from beta_engine.infrastructure.db import saved_v2_hooks  # noqa: E402

registered = event.contains(Pool, "reset", saved_v2_hooks._drop_pooled_snapshot)
later = [exercise(), exercise()]
print(json.dumps({
    "sqlalchemy": sqlalchemy.__version__,
    "sqlite": sqlite3.sqlite_version,
    "listener_registered": registered,
    "before": first,
    "after": later,
}, indent=2))
```

One fresh, in-memory SELECT followed by close and dispose emitted no
warning before importing `saved_v2_hooks`. Both subsequent independent
runs emitted one `SADeprecationWarning` after the import. The registered
pool reset listener was present. There was no Saved row or real career
in this reproduction.

`src/beta_engine/infrastructure/db/saved_v2_hooks.py` at Git blob
`7c0e1ca0eb3a34f975347838238f9a4fe3ed5927` registers
`_drop_pooled_snapshot` for reset and several other pool events.
It has two named positional parameters and accepts extra arguments.
SQLAlchemy expects an explicit third `reset_state` parameter on reset
and warns about future removal of the old-signature conversion.
Keep the invalidation behavior at every existing boundary. A dedicated
reset adapter and a real checkout, rollback and reuse test are candidates
for the production owner. No library, hook, warning filter or dependency
changed in the study. The isolated probe captures warnings only to
inspect their category and text.

| Process | Passing tests | pytest warnings | Printed groups |
|---|---:|---:|---:|
| fifa-a1 | 1 | 134 | 25 |
| fifa-b1 | 1 | 134 | 25 |
| fifa-b2 | 1 | 134 | 25 |
| fifa-a2 | 1 | 134 | 25 |
| fifa-sample | 1 | 134 | 25 |
| w52 | 1 | 140 | 22 |
| w80 | 1 | 140 | 22 |
| atp_preview | 1 | 18 | 11 |
| atp_adopt | 1 | 41 | 18 |
| stock-pair | 2 | 280 | 22 |
| stock-52 | 1 | 140 | 22 |
| stock-80 | 1 | 140 | 22 |
| fixed-80 | 1 | 140 | 22 |
| fixed-52 | 1 | 140 | 22 |
| fixed-pair | 2 | 280 | 22 |

The counts refer only to the 15 completed pytest invocations in the
corrected and layout series. Earlier pilots, backup continuations and
other checks are outside this table. These processes reported 2,129
warnings and printed 330 message groups. The pool-reset deprecation
was the only distinct printed message. pytest may collapse repeated
occurrences into a single group. Raw logs were retained locally during
verification and are represented by file hashes. The experiment measures
neither the incremental cost of the warnings nor the behavior of a future
SQLAlchemy release.
