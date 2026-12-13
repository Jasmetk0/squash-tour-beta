"""EXPERIMENT — DO NOT MERGE. Generation II-L isolated prototype.

An alternative physical representation of one Run's Saved history (an
append-only authenticated ledger of checkpoint events plus content-addressed
components) and an in-process runtime that executes real native next-slot
steps on top of it. It lives in its OWN SQLite file, is not imported by any
production module, and never writes production tables. See
``docs/diagnostics/EXPERIMENT_GEN2_RUNTIME_LEDGER_20261206.md``.
"""
