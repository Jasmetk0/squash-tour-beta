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
* A failure stays silent. The click repeats it and tells the reason.

``SQUASH_GEN2_PREVIEW_AHEAD=1`` enables it (experimental, off).
"""

import asyncio
import os
import weakref

FLAG = "SQUASH_GEN2_PREVIEW_AHEAD"
DELAY = 0.05  # s, what the page asks for right after its overview comes first
COMMAND_ID = "preview-ahead"  # of a round, never confirmed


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
    return None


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

    def __init__(self, current):
        self.current = current  # () -> the open runtime or None
        self.form = None  # what the client sends beside the action, known from its last Preview
        self.reviewed = None  # the position of that Preview, which the user may still confirm
        self.timer = None

    def cancel(self):
        timer, self.timer = self.timer, None
        if timer is not None:
            timer.cancel()

    def heard(self, command):
        """The client asks for a Preview itself."""
        self.cancel()
        value = command.model_dump()
        self.form = {key: value[key] for key in ("seed", "operator_label", "audit_reason")}
        self.reviewed = _position(value)

    def after(self, runtime, view):
        """An overview is on its way to the client."""
        self.cancel()
        if self.form is None or (action := expected(view)) is None:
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
            pass
