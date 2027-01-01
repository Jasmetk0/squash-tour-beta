"""Opt-in: prepare the next Preview while the user still reads the page.

After an overview the next action is nearly always the one the page offers. This
asks the runtime for exactly the Preview a click would ask for, as if the user
had opened and closed it, so it can change nothing that a Preview cannot.

* It runs on the thread that serves the requests, shortly after the overview has
  been sent. A request that comes first cancels it, one that comes later waits
  for work it needs anyway, or once for a wrong guess.
* An equal request at the same position gets the retained Preview, under the key
  that already lets an Execute use it. Any other request is calculated as ever.
* The client chooses a new command ID for each round. That Preview is calculated
  again, but from the round that is already prepared, and the match helpers have
  been playing it meanwhile (``match_workers``).
* A week or season transition reads nothing but the action and the seed of its
  command. Its calculation is kept without the command ID (``share_transition``).
  Every check of the command and the position runs again for the click.
* While a round is reviewed, its Execute is calculated up to the point where it
  would write (``Applied``). The Execute of exactly this Preview continues there,
  with its own checks of the command, of the position and of the complete slot.
* Then the results of the Editions that this round finishes are collected for the
  overview after it (``LiveEvidence.prepare``).
* A failure stays silent. The click repeats it and tells the reason.

``SQUASH_GEN2_PREVIEW_AHEAD=1`` enables it (experimental, off).
"""

import asyncio
import copy
import functools
import hashlib
import os
import weakref
from typing import NamedTuple

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.ledger import G2ConflictError

FLAG = "SQUASH_GEN2_PREVIEW_AHEAD"
DELAY = 0.05  # s, what the page asks for right after its overview comes first
PAUSE, ROUNDS = 0.02, 1500  # s between two looks at the helpers, and how many of them
COMMAND_ID = "preview-ahead"  # of a round or a transition, never confirmed
TRANSITIONS = frozenset({"transition", "season-transition"})


def enabled():
    return os.environ.get(FLAG) == "1"


def expected(view):
    """The action that this overview offers next, or None if that is not clear."""
    if entry := view.get("pending_auto_entry"):
        if not isinstance(entry.get("data"), dict):
            return None
        return {"action": "resolve-live-entry", "command_id": entry["command_id"], "data": entry["data"]}
    slot = view.get("next_slot")
    if slot and any(not match["completed"] for match in slot["matches"]):
        return {"action": "next-slot", "command_id": COMMAND_ID}
    if view.get("saved"):  # a transition starts from a Save, and no blocker means nothing else is open
        for action, blockers in (("transition", "transition_blockers"),
                                 ("season-transition", "season_transition_blockers")):
            if view.get(blockers) == []:
                return {"action": action, "command_id": COMMAND_ID}
    return None


def _without_id(rt, command):
    return rt._preview_cache_key(command.model_copy(update={"command_id": COMMAND_ID}))


def _digest(result):
    """Of the review and of the new week that an Execute would save."""
    impact, successor = result
    content = hashlib.sha256(canonical_hash(impact).encode())
    content.update(successor.events[-1].model_dump_json().encode())
    return content.digest()


def recorded(store, calculate):
    """The result and the digest of every stored text it has read, None if one is not known."""
    reads, before, inflate = [], store.counters.blobs_read, store._inflate_bytes

    def recorded(digest, body):
        reads.append(digest)
        return inflate(digest, body)

    store._inflate_bytes = recorded
    try:
        result = calculate()
    finally:
        del store._inflate_bytes
    return result, tuple(dict.fromkeys(reads)) if store.counters.blobs_read - before == len(reads) else None


def _candidate(rt, original, session, ctx, state, command):
    """The calculated transition, kept for another Preview of the same one at the same position.

    A second use refuses what a new calculation would: it reads and authenticates
    the same stored texts again and compares the complete new week and its review.
    """
    key, kept = _without_id(rt, command), rt._prepared_transition
    rt._prepared_transition = None
    if kept is not None and kept[0] == key and kept[1] is state and kept[2] is ctx[4]:
        for digest in kept[4]:
            rt.store.get_utf8_bytes(digest)
        if _digest(kept[3]) != kept[5]:
            raise G2ConflictError("The prepared transition changed before its Preview")
        rt._prepared_transition = kept
        return kept[3]
    kept = None  # its memory belongs to the calculation
    result, reads = recorded(rt.store, lambda: original(session, ctx, state, command))
    # Only the native calculation is known to read nothing else of the command.
    if (result[0].get("native_transition") is True and getattr(result[1], "events", None)
            and reads is not None and key == _without_id(rt, command)):
        rt._prepared_transition = key, state, ctx[4], result, reads, _digest(result)
    return result


def share_transition(rt, service, command):
    """This service with the kept calculation in front of its own, or the service itself.

    Only a Preview for the public keeps one: the others hand out their own objects.
    """
    if not enabled() or command.action not in TRANSITIONS or getattr(rt, "_replay", False):
        return service
    if not rt._public_preview:
        rt._prepared_transition = None
        return service
    shared = copy.copy(service)  # bound to itself it would be a cycle that refers to the runtime
    shared._transition_candidate = functools.partial(_candidate, rt, service._transition_candidate)
    return shared


def _attributes(model):
    """The very values of a model. They cannot change in place, or they belong to the open career."""
    return model, dict(model.__dict__)


def _same(known):
    model, attributes = known
    return all(model.__dict__.get(name, known) is value for name, value in attributes.items())


_PLANNED = {"editions", "slot_cursor", "checkpoint_fingerprint"}  # what a slot changes in the Tour


class Applied(NamedTuple):
    """The slot of a retained Preview, calculated while the user reads it."""

    prepared: object
    inputs: tuple  # the Tour and the checkpoint it started from
    values: tuple  # as ``_apply_slot`` returns them
    outputs: tuple  # the planned Tour and the new checkpoint among them
    content: bytes
    reads: tuple
    encoding: object
    history: object
    finished: tuple

    @classmethod
    def of(cls, prepared, state, checkpoint, values, reads, evidence):
        planned, _result, successor = values
        if (any(getattr(planned, name) is not value for name, value in state if name not in _PLANNED)
                or any(getattr(successor, name) is not value for name, value in checkpoint if name != "events")):
            return None  # not the change of an ordinary slot
        return cls(prepared, (_attributes(state), _attributes(checkpoint)), values,
                   (_attributes(planned), _attributes(successor)), cls.digest(values, state), reads, *evidence)

    @staticmethod
    def digest(values, state):
        """Of the new models besides the slot itself, whose text the Execute compares anyway."""
        planned, result, _successor = values
        known = {id(edition) for edition in state.editions}
        content = hashlib.sha256(canonical_hash(result).encode())
        for edition in planned.editions:
            if id(edition) not in known:
                content.update(edition.model_dump_json().encode())
        return content.digest()

    def fits(self, rt, prepared):
        """For this Execute only. What it has read is authenticated again."""
        state, checkpoint = self.inputs
        if (self.prepared is not prepared or state[0] is not rt.state or checkpoint[0] is not rt.cp
                or not (_same(state) and _same(checkpoint))):
            return False
        for digest in self.reads:
            rt.store.get_utf8_bytes(digest)
        if not all(map(_same, self.outputs)) or self.digest(self.values, rt.state) != self.content:
            raise G2ConflictError("The prepared slot changed before its Execute")
        return True


def _free(runtime):
    """Nothing else needs the memory or the step lock, for example an import."""
    from beta_engine.experiment_gen2.runtime_l5 import _idle_step

    with _idle_step() as idle:
        return idle and getattr(runtime, "kept_reader", None) is None


def _position(command):
    return (command["expected_saved_head"], command["expected_checkpoint_fingerprint"],
            command["expected_tour_fingerprint"])


class NextPreview:
    """The guess of one open Admin."""

    def __init__(self, current, evidence=lambda: None):
        self.current = current  # () -> the open runtime or None
        self.evidence = evidence  # () -> the ``LiveEvidence`` of its overviews or None
        self.form = None  # what the client sends beside the action, known from its last Preview
        self.reviewed = None  # the position of that Preview, which the user may still confirm
        self.draft = None  # the position of the last overview that is not Saved
        self.saves = True  # the user Saves every step: a Preview before it is lost and holds the Save up
        self.timer = None

    def cancel(self):
        timer, self.timer = self.timer, None
        if timer is not None:
            timer.cancel()

    def heard(self, command):
        """The client asks for a Preview itself."""
        self.cancel()
        if (evidence := self.evidence()) is not None:
            evidence.forget()
        value = command.model_dump()
        self.form = {key: value[key] for key in ("seed", "operator_label", "audit_reason")}
        self.reviewed = _position(value)
        if self.reviewed == self.draft:
            self.saves = False

    def saving(self):
        """The client asks for a Save, which ends every guess."""
        self.cancel()
        self.saves = True

    def after(self, runtime, view):
        """An overview is on its way to the client."""
        self.cancel()
        self.draft = None if view.get("saved", True) else (
            view["saved_head_revision_id"], view["checkpoint_fingerprint"], view["tour_fingerprint"])
        if self.form is None or (self.draft and self.saves) or (action := expected(view)) is None:
            return
        command = {**self.form, **action, "expected_saved_head": view["saved_head_revision_id"],
                   "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
                   "expected_tour_fingerprint": view["tour_fingerprint"]}
        if _position(command) != self.reviewed:  # else it would replace a Preview that is being read
            self.timer = asyncio.get_running_loop().call_later(DELAY, self._prepare, weakref.ref(runtime), command)

    def _prepare(self, runtime, command):
        from beta_engine.application.calendar_tour_contracts import CalendarTourCommand

        self.timer, runtime = None, runtime()
        if runtime is None or runtime is not self.current() or not _free(runtime):
            return
        try:
            runtime.preview_payload(CalendarTourCommand.model_validate(command))
        except Exception:
            return
        if command["action"] == "next-slot":
            self.collect(runtime)

    def collect(self, runtime, command=None):
        """Take over what the helpers play, and with the reviewed ``command`` calculate its slot."""
        self.cancel()
        self.timer = asyncio.get_running_loop().call_later(
            PAUSE, self._collect, weakref.ref(runtime), command, ROUNDS)

    def _collect(self, runtime, command, rounds):
        from beta_engine.experiment_gen2 import match_workers

        self.timer, known = None, runtime()
        if known is None or known is not self.current() or not _free(known):
            return
        try:
            played = match_workers.collect(known)
            if not played:
                if played is False and rounds:
                    self.timer = asyncio.get_running_loop().call_later(
                        PAUSE, self._collect, runtime, command, rounds - 1)
            elif command is not None:
                known.apply_ahead(command)
                # Its own turn, a click that waits already goes first.
                self.timer = asyncio.get_running_loop().call_later(PAUSE, self._project, runtime)
        except Exception:
            pass

    def _project(self, runtime):
        """What the overview after the calculated slot shows of the Editions that it finishes."""
        self.timer, known, evidence = None, runtime(), self.evidence()
        if (known is None or known is not self.current() or evidence is None or not _free(known)
                or known._applied is None):
            return
        planned, _result, successor = known._applied.values
        try:
            with known.inspection_scope():
                evidence.prepare(planned, successor)
        except Exception:
            pass
