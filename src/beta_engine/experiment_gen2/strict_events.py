"""An event this process has strictly decoded once is not decoded again from the same text.

A Restore, a Fork, a page of an older revision and a change to another Branch all
load a Saved revision whose open window is mostly the one already in memory. In
the middle of a season decoding it is nearly the complete time of such a load, and
a second copy of its models is most of the memory.

``events_of`` lends the events of a loaded career to the next load. Only an event
that was itself built by a strict decode of its stored text counts, never one that a
command of this session has built. The next load still

* reads and authenticates the stored text of every event,
* encodes the lent event and takes it only if that gives exactly this text,
  otherwise it decodes the text as without a loan,
* validates the window and compares both fingerprints with the revision.

It drops the events outside its own window before it decodes anything. Otherwise
the window of a Branch that has played on would stay beside the new one.

It belongs to the proofs of one process (``verified_heads``): with these off, and
with ``verify``, every load decodes everything. A Replay never uses it.
"""

from beta_engine.experiment_gen2 import verified_heads

_kept = None  # (career, loan) of the last reader of a public page, at most one
_handed, _COLLECT_EVERY = 0, 32


def decoded(rt, events, digests):
    """Note the events a load of ``rt`` has just built, or taken over from such a load."""
    rt.strictly_decoded = {digest: id(event) for digest, event in zip(digests, events, strict=True)}


def events_of(rt):
    """``({digest: event}, field sets)`` of the open window for another load, or None."""
    noted = getattr(rt, "strictly_decoded", None)
    if (not noted or rt._replay or rt._half_adopted or rt._native_writer is None
            or verified_heads.mode() not in ("process", "stored")):
        return None
    window = rt.windows["cp.events"]
    events = {digest: event for digest, event in zip(window.digests, window.objs, strict=True)
              if noted.get(digest) == id(event)}
    return (events, rt._field_sets) if events else None


def handed_over(rt):
    """``events_of`` a career that closes next, for the load that follows."""
    global _handed
    loan = events_of(rt)
    if loan is not None:
        # Its close would return the frozen heap to the collector, and the load
        # would walk every lent model for nothing: they are acyclic. A load that
        # fails still unfreezes. What little is cyclic, 1 to 2 MiB for each career,
        # waits for one of the next closes.
        _handed += 1
        rt.borrows_heap = _handed % _COLLECT_EVERY != 0
    return loan


def career_of(opened, run_id):
    return str(opened.path), run_id


def keep(career, rt):
    """Keep the events of ``rt`` after its close, for the next page of the same career or for its Admin.

    Nobody else may hold them. The managed app forgets them with the next command
    and while an Admin career is open, so they never add to its memory.
    """
    global _kept
    loan = handed_over(rt)
    _kept = None if loan is None else (career, loan)


def lend(career, rt):
    """``keep`` for a career that stays open."""
    global _kept
    loan = events_of(rt)
    _kept = None if loan is None else (career, loan)


def events_beside(rt, reader=None):
    """Offer strictly decoded events of two readers, under one field-set proof.

    The caller has already checked that the previous reader belongs to the
    same unchanged position and owner. Different field-set tables cannot be
    merged: a target runtime retains only one such table and its integrity
    proof. In that case keep the original live loan.
    """
    live = events_of(rt)
    if reader is None:
        return live
    previous = events_of(reader)
    if live is None:
        return previous
    if previous is None or previous[1] is not live[1]:
        return live
    return {**previous[0], **live[0]}, live[1]


def kept(career):
    owner, loan = _kept or (career, None)
    if owner != career:
        forget(release=True)  # another career cannot take over this Viewer loan
        return None
    # A load empties its loan of what it cannot use, the kept one stays complete for the next page.
    return loan and (dict(loan[0]), loan[1])


def release_heap():
    """Return a frozen heap whose next owner never took it over."""
    from beta_engine.experiment_gen2.runtime_l2 import _unfreeze_heap

    _unfreeze_heap()


def forget(*, release=False):
    global _kept
    if _kept is not None:
        _kept = None
        if release:
            release_heap()
