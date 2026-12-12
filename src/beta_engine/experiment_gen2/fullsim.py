"""EXPERIMENT Gen II-L3: native Full Simulation task over the ledger runtime.

The task reuses the PRODUCTION decision function (``NativeFullSimulationDriver.
_plan_step``) and the production child identity/seed/audit-chain helpers, so a
task here makes exactly the decisions production makes from the same state:

* it only ever executes ordinary sporting children (``next-slot``/``play``/
  ``transition``/``season-transition``) with the production child id and seed;
* it never approves Entry, draws, results or Season Transitions and never
  Saves: each of those is returned as a ``*_review_required`` /
  ``native_manual_save_required`` checkpoint for the operator;
* every step first re-authenticates every recorded child against the actual
  sporting receipts of the runtime's state (``authenticate_children``).

The task record lives in the store (``g2_tasks``) and is CONTROL state, never
sporting authority: its own digest only detects a corrupt record; the
children are re-proven from receipts at every step. The record is written
before a child executes (pending child) and after it (audit chain), so a crash
at any point resumes the SAME task: a pending child whose receipt exists in
the recovered draft is reconciled, otherwise the identical frozen request
(same id, same seed, same expected fingerprints) is executed.

Deviations from production (unapproved, K-16): no invocation lease (one
runtime per Branch is enforced by the store instead); the Season Transition
closing facts are bound to the reviewed source revision and checkpoint
fingerprint only (production ``closure_facts`` reads the relational Saved
store); ``source_content_hash`` is the ledger root of the reviewed HEAD.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

from beta_engine.application.calendar_tour_service import CalendarTourCommit
from beta_engine.application.native_full_simulation import (
    COMMAND_SCHEMA,
    OPERATION_SCHEMA,
    NativeFullSimulationCommand,
    NativeFullSimulationDriver,
    NativeFullSimulationPreview,
    NativeWeek,
    _progress,
    append_child,
    authenticate_children,
    validate_native_child,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.simulation_slots import fingerprint
from beta_engine.experiment_gen2.ledger import G2IntegrityError, sha

TASK_SCHEMA = "g2_full_simulation_task.v1"
# ``branch_id`` of a task row is the ledger Branch POINTER (the isolation unit).
_TABLE = """CREATE TABLE IF NOT EXISTS g2_tasks (
    run_id TEXT NOT NULL, branch_id TEXT NOT NULL, command_id TEXT NOT NULL,
    status TEXT NOT NULL, body TEXT NOT NULL, digest TEXT NOT NULL,
    PRIMARY KEY (run_id, branch_id, command_id))"""


def _fault(name):
    from beta_engine.experiment_gen2.runtime_l2 import _fault as fault

    fault(name)


def native_ctx(rt):
    """The production ``native_context`` keys, served from the runtime's current state."""
    clock = RunCalendar.from_metadata(rt.clock.to_metadata()) if hasattr(rt.clock, "to_metadata") else rt.clock
    state = rt.state
    week = NativeWeek(season_index=state.week.season_index, week=state.week.week)
    week.ordinal(clock)
    body = {"week": week.model_dump(mode="json"), "saved_head_revision_id": rt.head_id,
            "draft_version": rt.draft_version, "checkpoint_fingerprint": rt.cp_fp,
            "tour_fingerprint": rt.tour_fingerprint}
    blockers = rt.transition_blockers(season=state.week.week == clock.weeks_per_year)
    return {**body, "position_fingerprint": fingerprint(body), "calendar": clock, "state": state,
            "saved": not rt.pending, "blockers": sorted(set(blockers)),
            "revision": SimpleNamespace(payload=rt.payload, content_hash=rt.head_root),
            "competition": rt.cp}


def review(rt, request):
    """Production ``plan`` body for a runtime (the operator reviews this before Start)."""
    request = NativeFullSimulationPreview.model_validate(request)
    if (request.run_id, request.branch_id) != (rt.run_id, rt.branch_id):
        raise ValueError("Full Simulation review names another Run/Branch")
    _ensure_table(rt.store)
    if rt.store.db.execute("SELECT 1 FROM g2_tasks WHERE run_id=? AND branch_id=? AND status='pending'",
                           (rt.run_id, rt.pointer_id)).fetchone():
        raise ValueError("This Branch already has a pending Full Simulation; continue its original task")
    ctx = native_ctx(rt)
    if not ctx["saved"]:
        raise ValueError("Manual Save is required before Full Simulation review")
    clock = ctx["calendar"]
    current = NativeWeek.model_validate(ctx["week"]).ordinal(clock)
    if request.target_week is not None and request.target_week.ordinal(clock) < current:
        raise ValueError("Target precedes the current week")
    body = {
        "schema_version": "authoritative_full_simulation_preview.v2",
        "request": request.model_dump(mode="json"), "execution_calendar": clock.to_metadata(),
        "start_week": ctx["week"],
        "final_week": {"season_index": clock.season_count - 1, "week": clock.weeks_per_year},
        "target_week": request.target_week.model_dump(mode="json") if request.target_week else None,
        "target_semantics": "open_target_week" if request.target_week else "saved_final_run_closure",
        "expected_position_fingerprint": ctx["position_fingerprint"],
        "expected_revision_id": ctx["saved_head_revision_id"],
        "source_content_hash": ctx["revision"].content_hash,
        "initial_transition_blockers": ctx["blockers"],
        "manual_save_required_after_each_sporting_child": True,
        "season_transition_requires_separate_review": True,
    }
    return {**body, "preview_fingerprint": fingerprint(body)}


def _ensure_table(store):
    store.db.execute(_TABLE)


class G2FullSimulation:
    """One durable Full Simulation task of one Run/Branch runtime."""

    def __init__(self, rt, command, payload, status):
        self.rt, self.command, self.payload, self.status = rt, command, payload, status

    # ------------------------------------------------------------- persistence

    @classmethod
    def start(cls, rt, command_json):
        command = NativeFullSimulationCommand.model_validate(command_json)
        if command.schema_version != COMMAND_SCHEMA:
            raise ValueError("Unsupported Full Simulation command")
        plan = review(rt, {k: v for k, v in command.model_dump(mode="json").items()
                           if k in NativeFullSimulationPreview.model_fields})
        if (plan["preview_fingerprint"] != command.expected_preview_fingerprint
                or plan["expected_position_fingerprint"] != command.expected_position_fingerprint
                or plan["expected_revision_id"] != command.expected_revision_id
                or plan["start_week"] != command.expected_start_week.model_dump(mode="json")
                or plan["execution_calendar"] != command.execution_calendar):
            raise ValueError("Native Full Simulation review is stale")
        payload = {
            "schema_version": OPERATION_SCHEMA, "g2_task_schema": TASK_SCHEMA,
            "resume_command": command.model_dump(mode="json"), "review": plan,
            "run_id": command.run_id, "branch_id": command.branch_id,
            "start_week": plan["start_week"], "final_week": plan["final_week"],
            "effective_target_week": plan["target_week"] or plan["final_week"],
            "children": [], "pending_child": None, "control_events": [], "control_state": "running",
            "initial_saved_revision_id": command.expected_revision_id,
        }
        task = cls(rt, command, payload, "pending")
        task._write(create=True)
        return task

    @classmethod
    def load(cls, rt, command_id):
        _ensure_table(rt.store)
        row = rt.store.db.execute(
            "SELECT status, body, digest FROM g2_tasks WHERE run_id=? AND branch_id=? AND command_id=?",
            (rt.run_id, rt.pointer_id, command_id)).fetchone()
        if row is None:
            raise KeyError(command_id)
        status, body, digest = row
        if sha(body) != digest:
            raise G2IntegrityError("Full Simulation task record is corrupt")
        payload = json.loads(body)
        if payload.get("state_fingerprint") != fingerprint({k: v for k, v in payload.items() if k != "state_fingerprint"}):
            raise G2IntegrityError("Full Simulation task state fingerprint differs")
        command = NativeFullSimulationCommand.model_validate(payload["resume_command"])
        if (command.run_id, command.branch_id, command.command_id) != (rt.run_id, rt.branch_id, command_id):
            raise G2IntegrityError("Full Simulation task belongs to another Run/Branch")
        task = cls(rt, command, payload, status)
        task._validate_chain()
        return task

    def _validate_chain(self):
        previous = None
        for index, child in enumerate(self.payload["children"]):
            body = {k: v for k, v in child.items() if k != "fingerprint"}
            if child["index"] != index or child["previous"] != previous or child["fingerprint"] != fingerprint(body):
                raise G2IntegrityError("Native child audit chain is corrupt")
            request = validate_native_child(self.command, index, child["request"])
            if request.command.action == "season-transition":
                approval = child.get("operator_approval") or {}
                if (approval.get("review_fingerprint") != request.expected_preview_fingerprint
                        or approval.get("explicit_confirmation") is not True):
                    raise G2IntegrityError("Native Season Transition lost its explicit operator approval")
            previous = child["fingerprint"]
        if self.payload.get("pending_child") is not None:
            validate_native_child(self.command, len(self.payload["children"]), self.payload["pending_child"])

    def _write(self, *, create=False):
        self.payload["state_fingerprint"] = fingerprint(
            {k: v for k, v in self.payload.items() if k != "state_fingerprint"})
        body = json.dumps(self.payload, sort_keys=True, separators=(",", ":"))
        db = self.rt.store.db
        _ensure_table(self.rt.store)
        db.execute("BEGIN IMMEDIATE")
        try:
            if create:
                db.execute("INSERT INTO g2_tasks VALUES (?,?,?,?,?,?)", (
                    self.command.run_id, self.rt.pointer_id, self.command.command_id,
                    self.status, body, sha(body)))
            else:
                db.execute("UPDATE g2_tasks SET status=?, body=?, digest=? WHERE run_id=? AND branch_id=? AND command_id=?",
                           (self.status, body, sha(body), self.command.run_id, self.rt.pointer_id,
                            self.command.command_id))
            db.execute("COMMIT")
        except BaseException:
            db.execute("ROLLBACK")
            raise

    # ------------------------------------------------------------- control

    def control(self, action, control_command_id):
        body = {"action": action, "control_command_id": control_command_id}
        for event in self.payload["control_events"]:
            if event["control_command_id"] == control_command_id:
                if event != body:
                    raise ValueError("Native control retry differs")
                return {"control_state": self.payload["control_state"], "status": self.status}
        if self.status != "pending":
            raise ValueError("Terminal native parent cannot be controlled")
        self.payload["control_events"].append(body)
        self.payload["control_state"] = {"pause": "pause_requested", "resume": "running", "stop": "stopped"}[action]
        if action == "stop":
            return self._terminal(native_ctx(self.rt), "stopped")
        self._write()
        return {"control_state": self.payload["control_state"], "status": self.status}

    def season_review(self):
        if self.status != "pending" or self.payload.get("pending_child") is None:
            raise ValueError("There is no frozen native Season Transition awaiting review")
        request = CalendarTourCommit.model_validate(self.payload["pending_child"])
        if request.command.action != "season-transition":
            raise ValueError("This pending child is not a Season Transition")
        preview = self.rt.preview(request.command)[0]
        if preview["preview_fingerprint"] != request.expected_preview_fingerprint:
            raise ValueError("Native Season Transition inputs changed; its original reviewed child cannot execute")
        return {"review_fingerprint": preview["preview_fingerprint"], "preview": preview,
                "outgoing_season_closure": self.payload.get("pending_child_season_closure")}

    def approve_season_transition(self, approval):
        prior = self.payload.get("pending_child_approval")
        if prior:
            if prior != approval:
                raise ValueError("Native Season Transition already has another explicit approval")
            return prior
        if approval.get("review_fingerprint") != self.season_review()["review_fingerprint"]:
            raise ValueError("Native Season Transition review is stale")
        if approval.get("explicit_confirmation") is not True or not approval.get("operator_label") or not approval.get("audit_reason"):
            raise ValueError("Season Transition approval needs an explicit operator confirmation")
        self.payload["pending_child_approval"] = approval
        self._write()
        return approval

    # ------------------------------------------------------------- one step

    def step(self):
        """At most one ordinary child; returns the production progress body."""
        ctx = native_ctx(self.rt)
        row = SimpleNamespace(status=self.status)
        kind, value = NativeFullSimulationDriver._plan_step(None, row, self.payload, self.command, ctx)
        if kind == "progress":
            return value
        if kind == "pause":
            self.payload["control_state"] = "paused"
            self._write()
            return _progress(self.command, ctx, "operator_paused")
        if kind == "terminal":
            return self._terminal(ctx, value)
        if kind == "child":
            preview = self.rt.preview(value)[0]
            request = CalendarTourCommit(command=value, expected_preview_fingerprint=preview["preview_fingerprint"],
                                         explicit_confirmation=True)
            self.payload["pending_child"] = request.model_dump(mode="json")
            if value.action == "season-transition":
                self.payload["pending_child_season_closure"] = {
                    "source_revision_id": value.expected_saved_head,
                    "checkpoint_fingerprint": value.expected_checkpoint_fingerprint,
                    "g2_deviation": "K-16: production closure_facts not recomputed"}
            self._write()
            _fault("fullsim_after_pending")
            if value.action == "season-transition":
                return _progress(self.command, ctx, "native_season_transition_review_required",
                                 detail="Review and explicitly approve this exact Season Transition, then continue the same task.")
        request_json = self.payload["pending_child"]
        child_id = request_json["command"]["command_id"]
        receipt = next((r for r in self.rt.state.receipts if r.command_id == child_id), None)
        if receipt is None:
            if self.payload["control_state"] != "running":
                return _progress(self.command, ctx, "operator_paused")
            self.rt.execute(request_json)
            _fault("fullsim_after_child_execute")
            receipt = next((r for r in self.rt.state.receipts if r.command_id == child_id), None)
            if receipt is None:
                raise G2IntegrityError("Executed native child left no sporting receipt")
        if receipt.request != request_json:
            raise G2IntegrityError("Native pending child conflicts with its actual receipt")
        append_child(self.payload, request_json, receipt.result)
        self._write()
        ctx = native_ctx(self.rt)
        return _progress(self.command, ctx, "native_manual_save_required")

    def _terminal(self, ctx, status):
        if self.payload["pending_child"]:
            request = self.payload["pending_child"]
            receipt = next((r for r in ctx["state"].receipts if r.command_id == request["command"]["command_id"]), None)
            if receipt:
                if receipt.request != request:
                    raise G2IntegrityError("Native terminal pending child conflicts with actual receipt")
                append_child(self.payload, request, receipt.result)
        authenticate_children(self.payload, ctx)
        self.status = status
        summary = {"schema_version": "full_simulation_terminal_summary.v3", "status": status,
                   "run_id": self.command.run_id, "branch_id": self.command.branch_id,
                   "command_id": self.command.command_id, "start_week": self.payload["start_week"],
                   "end_week": ctx["week"], "effective_target_week": self.payload["effective_target_week"],
                   "initial_saved_revision_id": self.command.expected_revision_id,
                   "terminal_saved_revision_id": ctx["saved_head_revision_id"],
                   "persisted_child_command_count": len(self.payload["children"])}
        self.payload["terminal_summary"] = {**summary, "summary_fingerprint": fingerprint(summary)}
        self._write()
        return _progress(self.command, ctx, status)


def command_for(rt, *, command_id, seed, target_week=None, operator_label="Admin",
                audit_reason="Reviewed native Full Simulation"):
    """Review then build the exact Start command the operator confirms."""
    request = {"schema_version": COMMAND_SCHEMA, "command_id": command_id, "run_id": rt.run_id,
               "branch_id": rt.branch_id, "target_week": target_week, "seed": seed,
               "operator_label": operator_label, "audit_reason": audit_reason}
    plan = review(rt, request)
    return {**request, "execution_calendar": plan["execution_calendar"],
            "expected_start_week": plan["start_week"],
            "expected_position_fingerprint": plan["expected_position_fingerprint"],
            "expected_revision_id": plan["expected_revision_id"],
            "expected_preview_fingerprint": plan["preview_fingerprint"]}
