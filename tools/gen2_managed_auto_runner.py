"""Bounded opt-in execution via the managed native Tour API, never a writer.

The clean Saved head is the resume point. An existing or uncertain Working
Draft is always handed back to the operator; it is never adopted by this tool.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from dataclasses import dataclass
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

SNAPSHOT = "X-Gen2-Managed-Snapshot"
TOKEN = re.compile(r"[0-9a-f]{64}")
IDENTIFIER = re.compile(r"[A-Za-z0-9_-]{1,128}")
ENTRY_SCHEMA = "native_qmain_auto_entry.v1"
PORTFOLIO_SCHEMA = "native_entry_portfolio_slot.v1"
ENTRY_STAGES = {"announce", "main", "qualification", "draw"}


class Stop(Exception):
    def __init__(self, reason, **details):
        self.reason = reason
        self.details = details


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


@dataclass(frozen=True)
class Policy:
    expected_head: str
    target_ordinal: int
    max_steps: int
    seed: int
    execute_reviewed: bool = False
    confirm_results: bool = False

    def __post_init__(self):
        if not IDENTIFIER.fullmatch(self.expected_head):
            raise ValueError("Invalid expected Saved revision")
        if not 0 <= self.target_ordinal or not 1 <= self.max_steps <= 1000:
            raise ValueError("Use a nonnegative target ordinal and 1–1000 steps")
        if not 0 <= self.seed <= 2**53 - 1:
            raise ValueError("Invalid seed")
        if self.confirm_results and not self.execute_reviewed:
            raise ValueError("Result confirmation requires execution authorization")


class ManagedTour:
    def __init__(self, origin, run_id, branch_id):
        url = urlsplit(origin)
        if (url.scheme != "http" or url.hostname not in {"127.0.0.1", "::1"}
                or url.port is None or url.username is not None or url.password is not None
                or url.path not in ("", "/") or url.query or url.fragment):
            raise ValueError("Use an explicit HTTP loopback origin with a port")
        if not IDENTIFIER.fullmatch(run_id) or not IDENTIFIER.fullmatch(branch_id):
            raise ValueError("Invalid Run or Branch ID")
        self.origin = f"http://{url.netloc}"
        self.run_id, self.branch_id = run_id, branch_id
        self.url = f"{self.origin}/admin/gen2/runs/{run_id}/branches/{branch_id}/calendar-tour"
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def request(self, operation="", payload=None, *, snapshot=None):
        headers = {"Accept": "application/json"}
        data = None
        if payload is not None:
            data = json.dumps(payload).encode()
            headers.update({"Content-Type": "application/json", "Origin": self.origin,
                            "X-Squash-Gen2-Intent": "managed-v1", SNAPSHOT: snapshot})
        try:
            with self.opener.open(Request(self.url + operation, data=data, headers=headers), timeout=120) as reply:
                if reply.status != (201 if operation in ("/execute", "/save") else 200):
                    raise Stop("unexpected_response", operation=operation)
                positions = reply.headers.get_all(SNAPSHOT) or []
                if len(positions) != 1 or not TOKEN.fullmatch(positions[0]):
                    raise Stop("missing_snapshot", operation=operation)
                value = json.load(reply)
                if not isinstance(value, dict):
                    raise Stop("unexpected_response", operation=operation)
                return value, positions[0]
        except HTTPError as exc:
            with exc:
                details = {}
                try:
                    body = json.loads(exc.read(4096))
                    detail = body.get("detail")
                    if isinstance(detail, dict):
                        detail = detail.get("message")
                    if isinstance(detail, str):
                        details["detail"] = detail[:320]
                except (AttributeError, ValueError, OSError, HTTPException):
                    pass
                raise Stop("http_rejected", operation=operation, status=exc.code, **details) from exc
        except (URLError, OSError, HTTPException, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise Stop("response_uncertain", operation=operation) from exc


def position(view):
    week = view["state"]["week"]
    calendar = week["calendar"]
    return (week["season_index"] * calendar["weeks_per_year"] + week["week"] - 1,
            week["week"] == calendar["weeks_per_year"],
            calendar["weeks_per_year"] * calendar["season_count"])


def package_entry(pending, ordinal):
    stage, edition_id, command_id = pending["stage"], pending["edition_id"], pending["command_id"]
    supplied = pending.get("data")
    if supplied is None:
        if stage not in ENTRY_STAGES or command_id != f"native-entry:{edition_id}:{stage}":
            raise Stop("unknown_entry_stage")
        data = {"schema_version": ENTRY_SCHEMA, "stage": stage, "edition_id": edition_id}
    else:
        slot = supplied.get("ordinal")
        if type(slot) is not int or slot < 1:
            raise Stop("unknown_entry_stage")
        if stage == "draw":
            if slot != 1 or not IDENTIFIER.fullmatch(edition_id):
                raise Stop("unknown_entry_stage")
            expected_id, target = f"native-portfolio:draw:{edition_id}", edition_id
        elif stage in ("schedule", "decide") and edition_id == "entry-portfolio":
            expected_id, target = f"native-portfolio:{stage}:{ordinal}:{slot}", None
        else:
            raise Stop("unknown_entry_stage")
        data = {"schema_version": PORTFOLIO_SCHEMA, "stage": stage, "ordinal": slot, "edition_id": target}
        if command_id != expected_id or supplied != data:
            raise Stop("unknown_entry_stage")
    return "resolve-live-entry", None, data, command_id


def select(view, *, ordinal, last_week, confirm_results):
    """Select only actions exposed by the current signed Run position."""
    blockers = view["season_transition_blockers" if last_week else "transition_blockers"]
    pending = view.get("pending_auto_entry")
    entry_blocker = f"native_auto_entry:{pending['stage']}" if pending else None
    unexpected = [item for item in blockers if item != entry_blocker
                  and not item.startswith(("edition_not_terminal:", "cross_week_qualification_incomplete:"))]
    if unexpected:
        raise Stop("review_required", blockers=unexpected)
    if pending:
        return package_entry(pending, ordinal)
    if slot := view.get("next_slot"):
        if slot["conflicts"] or slot["blockers"] or slot.get("remaining", 0) <= 0:
            raise Stop("slot_blocked", slot=slot["number"], blockers=slot["blockers"],
                       conflicts=bool(slot["conflicts"]))
        return "next-slot", None, {}, None
    if blockers:
        terminal = "edition_not_terminal:"
        if any(not item.startswith(terminal) for item in blockers):
            raise Stop("review_required", blockers=blockers)
        edition = min(item[len(terminal):] for item in blockers)
        if not confirm_results:
            raise Stop("result_confirmation_required", edition_id=edition)
        # Preview alone decides whether there is a completed result to confirm.
        return "confirm-result", edition, {}, None
    return ("season-transition" if last_week else "transition"), None, {}, None


def command_for(view, choice, seed, ordinal):
    action, edition_id, data, command_id = choice
    if command_id is None:
        # Saved revision identities are minted by Save. They belong in the
        # CAS below, not in the stable position-based runner identity.
        slot = view["next_slot"]["number"] if action == "next-slot" else None
        identity = ["managed-auto.v1", ordinal, action, edition_id, slot]
        command_id = "managed-auto:" + hashlib.sha256(json.dumps(identity, separators=(",", ":")).encode()).hexdigest()
    return {"action": action, "command_id": command_id, "edition_id": edition_id, "data": data, "seed": seed,
            "operator_label": "Managed native auto runner",
            "audit_reason": "Operator authorized bounded managed Tour execution",
            "expected_saved_head": view["saved_head_revision_id"],
            "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
            "expected_tour_fingerprint": view["tour_fingerprint"]}


def underfilled_editions(view):
    old = view.get("auto_entry_result", {})
    if old.get("outcome") == "insufficient_applications":
        return [old["edition_id"]]
    return [entry["edition_id"] for entry in view.get("entry_portfolio", {}).get("edition_lists", ())
            if entry["draw_outcome"] == "insufficient_applications"]


def run(tour, policy):
    report = {"run_id": tour.run_id, "branch_id": tour.branch_id, "saved_head": policy.expected_head,
              "steps": [], "ordinal": None}
    try:
        view, snapshot = tour.request()
        while True:
            if (view["run_id"], view["branch_id"]) != (tour.run_id, tour.branch_id):
                raise Stop("response_identity_changed")
            if view["saved_head_revision_id"] != report["saved_head"]:
                raise Stop("saved_head_changed", observed_head=view["saved_head_revision_id"])
            if view["saved"] is not True:
                raise Stop("working_draft_requires_review")
            ordinal, last_week, horizon = position(view)
            report["ordinal"] = ordinal
            if policy.target_ordinal >= horizon:
                raise Stop("target_outside_calendar")
            if ordinal >= policy.target_ordinal:
                raise Stop("target_reached" if ordinal == policy.target_ordinal else "target_passed")
            if underfilled := underfilled_editions(view):
                raise Stop("entry_underfilled", edition_ids=underfilled)
            if len(report["steps"]) >= policy.max_steps:
                raise Stop("step_budget")
            choice = select(view, ordinal=ordinal, last_week=last_week, confirm_results=policy.confirm_results)
            command = command_for(view, choice, policy.seed, ordinal)
            if not policy.execute_reviewed:
                raise Stop("execution_authorization_required", next_action=command["action"])
            preview, reviewed_position = tour.request("/preview", command, snapshot=snapshot)
            if (reviewed_position != snapshot
                    or preview["command"] != command
                    or (preview["run_id"], preview["branch_id"]) != (tour.run_id, tour.branch_id)
                    or not TOKEN.fullmatch(preview["preview_fingerprint"])):
                raise Stop("preview_position_changed")
            commit = {"command": command, "expected_preview_fingerprint": preview["preview_fingerprint"],
                      "explicit_confirmation": True}
            execution, executed_position = tour.request("/execute", commit, snapshot=snapshot)
            draft, observed_position = tour.request()
            if (observed_position != executed_position or draft["saved"] is not False
                    or draft["saved_head_revision_id"] != report["saved_head"]
                    or (draft["run_id"], draft["branch_id"]) != (tour.run_id, tour.branch_id)):
                raise Stop("working_draft_changed")
            saved, saved_position = tour.request("/save", {
                "expected_draft_version": draft["draft_version"],
                "expected_calendar_tour_fingerprint": draft["tour_fingerprint"],
            }, snapshot=observed_position)
            revision = saved["saved_revision"]
            if (revision["parent_revision_id"] != report["saved_head"]
                    or revision["content_hash_algorithm"] != "g2.l5"
                    or (revision["run_id"], revision["branch_id"]) != (tour.run_id, tour.branch_id)):
                raise Stop("save_receipt_changed")
            report["saved_head"] = revision["revision_id"]
            report["steps"].append({"action": command["action"], "command_id": command["command_id"],
                                    "revision_id": report["saved_head"]})
            view, snapshot = tour.request()
            if snapshot != saved_position:
                raise Stop("saved_position_changed")
            if execution.get("entry", {}).get("outcome") == "insufficient_applications":
                raise Stop("entry_underfilled", edition_ids=[execution["entry"]["edition_id"]])
    except Stop as stop:
        return {**report, "reason": stop.reason, **stop.details}
    except (AttributeError, KeyError, TypeError, ValueError):
        return {**report, "reason": "unexpected_response"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin")
    parser.add_argument("run_id")
    parser.add_argument("branch_id")
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--target-ordinal", required=True, type=int, help="Zero-based Run week; stop before its actions")
    parser.add_argument("--max-steps", required=True, type=int, help="Maximum signed writes (Save after each command)")
    parser.add_argument("--seed", required=True, type=int)
    parser.add_argument("--execute-reviewed", action="store_true")
    parser.add_argument("--confirm-results", action="store_true")
    args = parser.parse_args()
    try:
        result = run(ManagedTour(args.origin, args.run_id, args.branch_id), Policy(
            args.expected_head, args.target_ordinal, args.max_steps, args.seed,
            args.execute_reviewed, args.confirm_results))
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return 0 if result["reason"] in {"target_reached", "step_budget"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
