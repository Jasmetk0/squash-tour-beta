"""Optional CPython call-site timers for the real SQLite connection used by Save."""

import dis
import sqlite3
import sys
from contextlib import ExitStack, contextmanager

from tools.gen2_portable_cold_probe import sample


def _transaction_calls(save):
    """Only these two literal calls have no parameter or expression before CALL."""
    names = {"BEGIN IMMEDIATE": "sql_begin", "COMMIT": "sql_commit"}
    sites = {}
    pending = None
    for instruction in dis.get_instructions(save):
        if instruction.opname == "LOAD_CONST":
            pending = names.get(instruction.argval) if isinstance(instruction.argval, str) else None
        elif instruction.opname == "CALL" and pending:
            if instruction.arg != 1:
                raise RuntimeError("Unknown transaction call signature")
            sites[instruction.offset] = pending
            pending = None
    if len(sites) != 2 or set(sites.values()) != set(names.values()):
        raise RuntimeError("Unsupported Save transaction sites")
    return sites


@contextmanager
def sqlite_calls(runtime, store, current):
    """Use local CALL events only. Never expand SQL or collect statement parameters."""
    monitor = getattr(sys, "monitoring", None)
    if monitor is None or sys.implementation.name != "cpython":
        raise RuntimeError("Use CPython 3.12+ for --sqlite-calls")
    if (sys.getprofile() or sys.gettrace()
            or any(monitor.get_tool(i) is not None for i in range(6))):
        raise RuntimeError("Run --sqlite-calls alone in a fresh interpreter")

    transaction = runtime.save.__code__
    sites = _transaction_calls(runtime.save)
    inserts = {
        store._put_utf8.__code__: "sql_insert_blob",
        store.put_revision.__code__: "sql_insert_revision",
        store.index_put.__code__: "sql_insert_index",
    }

    def entering(code, offset, function, arg0):
        cmd = current.get()
        if cmd is None or not cmd.saving:
            return
        name = sites.get(offset) if code is transaction else inserts.get(code)
        if name is None:
            return
        # CALL sees either Connection.execute with the receiver in arg0
        # or a bound builtin with the receiver in __self__.
        many = name == "sql_insert_index"
        method = sqlite3.Connection.executemany if many else sqlite3.Connection.execute
        if function is method:
            receiver = arg0
        elif getattr(function, "__name__", None) == method.__name__:
            receiver = getattr(function, "__self__", None)
        else:
            return
        if id(receiver) == cmd.db_id:
            cmd.sql = (code, offset, name, sample())

    def leaving(code, offset, function, arg0):
        cmd = current.get()
        if cmd is None or cmd.sql is None:
            return
        owner, site, name, start = cmd.sql
        if owner is code and offset == site:
            end = sample()
            cmd.sql = None
            cmd.add(name, start, end)

    # C_RETURN/C_RAISE are ancillary to a monitored CALL. Register for
    # both so failed calls cannot leave a timer pending or mask a rollback.
    tool = 4
    events = monitor.events
    with ExitStack() as stack:
        monitor.use_tool_id(tool, "gen2-save-probe")
        stack.callback(monitor.free_tool_id, tool)
        for event, callback in (
            (events.CALL, entering), (events.C_RETURN, leaving), (events.C_RAISE, leaving)
        ):
            monitor.register_callback(tool, event, callback)
            stack.callback(monitor.register_callback, tool, event, None)
        for code in (transaction, *inserts):
            monitor.set_local_events(tool, code, events.CALL)
            stack.callback(monitor.set_local_events, tool, code, 0)
        yield
