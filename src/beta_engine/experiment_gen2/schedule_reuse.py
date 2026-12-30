"""The schedule of the next slot, once per unchanged state of the open career.

The page after an Execute, the page after its Save and the next Preview ask the
same questions about the same objects: which matches are next, and is the
qualification of each open Edition played. State, checkpoint and slots are
frozen; every step and every Restore brings new ones. The answer is given again
for these very objects only, as the kept digests of the runtime are, and only
the last answers are held, no longer than the runtime itself holds what they are
about. Belongs to the switch ``DRAW_PLAN_REUSE``; its mode
``verify`` computes every answer again and compares.
"""

from beta_engine.experiment_gen2.ledger import G2IntegrityError


class ScheduleReuse:
    def __init__(self, *, verify=False):
        self.verify = verify
        self.schedule = None  # (state, checkpoint, answer)
        self.history, self.qualified = None, {}  # id of an authority: (authority, week, answer)

    def prune(self, state, checkpoint):
        """Let go of everything that is not about these current objects, a closed window above all."""
        if self.schedule is not None and not (self.schedule[0] is state and self.schedule[1] is checkpoint):
            self.schedule = None
        if self.history is not getattr(checkpoint, "events", None):
            self.history, self.qualified = None, {}

    def _answer(self, known, compute, *args, **kwargs):
        if self.verify and compute(*args, **kwargs) != known:
            raise G2IntegrityError("A kept slot schedule differs from the current state")
        return known

    def next_schedule(self, compute, state, checkpoint):
        known = self.schedule
        if known is not None and known[0] is state and known[1] is checkpoint:
            return self._answer(known[2], compute, state, checkpoint)
        answer = compute(state, checkpoint)
        self.schedule = state, checkpoint, answer
        return answer

    def qualification_complete(self, compute, authority, slots, *, current):
        if self.history is not slots:
            self.history, self.qualified = slots, {}
        known = self.qualified.get(id(authority))
        if known is not None and known[0] is authority and known[1] == current:
            return self._answer(known[2], compute, authority, slots, current=current)
        answer = compute(authority, slots, current=current)
        self.qualified[id(authority)] = authority, current, answer
        return answer
