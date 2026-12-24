"""Opt-in: freeze the next slot right after Save, so that its matches start earlier.

Match workers used to start with the Preview of a slot. The Execute that follows
at once then mostly waited for them. After the Save of a played slot this module
freezes the next due slot of the same week from the new Saved head, exactly as
its Preview would, and lets the children start.

Nothing is decided here. The frozen slot stays in the private step scope, which
already hands it from Preview to Execute: only for the same Tour, checkpoint,
world, lifecycle, Health and source objects and the same Saved head. Any other
command, reload or Restore changes one of them, and the slot is frozen again.
A match is a pure function of its frozen inputs, so an unused one is dropped.
Preview, its review, Execute, all validation and Save stay as they are.

``SQUASH_GEN2_SLOT_AHEAD=1`` enables it together with ``SQUASH_GEN2_MATCH_WORKERS``.
A Replay never uses it.
"""

import logging
import os

from beta_engine.domain.tournaments.inspection_inputs import inspection_inputs
from beta_engine.experiment_gen2 import match_workers

FLAG = "SQUASH_GEN2_SLOT_AHEAD"


def _played_whole_slot(steps):
    command = steps[-1].get("command") if steps and isinstance(steps[-1], dict) else None
    return isinstance(command, dict) and command.get("action") == "next-slot"


def after_save(rt, steps):
    """Start the next slot of the week for the committed Save. Never fails it."""
    if (os.environ.get(FLAG) != "1" or rt._replay or not _played_whole_slot(steps)
            or not match_workers.ready(rt)):
        return
    from beta_engine.application.calendar_global_slot_service import freeze_due_slot

    try:
        with inspection_inputs(match_guard_budget=0, draw_plans=rt._draw_plans()), rt._step_scope():
            slot = freeze_due_slot(None, rt._ctx(), rt.state, head=rt.head_id, native_inputs=rt._native_inputs())
            match_workers.begin(rt, slot)
    except ValueError:
        return  # the week has no further slot, or its Preview will name what is missing
    except Exception as failure:
        logging.getLogger(__name__).warning(
            "Gen II next slot not prepared ahead: %s", type(failure).__name__)
