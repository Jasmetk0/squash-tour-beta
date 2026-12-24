"""Bounded opt-in execution via the managed native Tour API, never a writer.

The clean Saved head is the resume point. An existing or uncertain Working
Draft is always handed back to the operator; it is never adopted by this tool.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import signal
import stat
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

if __package__:
    from .gen2_auto_saved_receipt import (
        publish_receipt,
        read_receipt,
        read_receipt_for_position,
    )
else:
    from gen2_auto_saved_receipt import (
        publish_receipt,
        read_receipt,
        read_receipt_for_position,
    )

SNAPSHOT = "X-Gen2-Managed-Snapshot"
TOKEN = re.compile(r"[0-9a-f]{64}")
IDENTIFIER = re.compile(r"[A-Za-z0-9_-]{1,128}")
ENTRY_SCHEMA = "native_qmain_auto_entry.v1"
PORTFOLIO_SCHEMA = "native_entry_portfolio_slot.v1"
PORTFOLIO_POLICY_SCHEMAS = ("native_entry_portfolio_slot.v2",)
ENTRY_STAGES = {"announce", "main", "qualification", "draw"}
# Expose known explanations as stable codes. Never echo arbitrary backend
# messages, exception strings, path names, player data, or response bodies.
HTTP_DETAIL = {
    "Refresh the current Saved/Draft position": "stale_managed_snapshot",
    "The verified career could not be opened": "verified_career_unavailable",
    "Working Draft recovery requires review before writing": "working_draft_recovery_requires_review",
    "The Working Draft changed; inspect it again": "stale_working_draft",
    "Source HEAD or sporting/Tour input changed; Save and review again": "stale_sporting_position",
    "Entry Portfolio needs the exact next clean Saved slot": "entry_slot_not_ready",
    "Entry Portfolio requires actual Saved public announcements": "entry_announcement_missing",
    "Portfolio Draw requires its actual Saved announcement": "entry_announcement_missing",
    "Automatic Entry requires the actual Saved public announcement": "entry_announcement_missing",
    "Portfolio Draw requires its exact Official ranking": "official_ranking_missing",
    "Automatic Entry requires the exact Main-close Official publication": "official_ranking_missing",
    "Automatic Entry needs the exact owned clean Saved week and stage": "entry_slot_not_ready",
}
BLOCK_CODES = {
    "configured_pair_saved_approval_required", "draft_promotion_required", "group_tie_resolution_required",
    "edition_not_terminal", "cross_week_qualification_incomplete", "native_auto_entry",
    "opening_entry_required", "saved_draw_required", "season_transition_requires_last_week",
    "season_transition_horizon_exhausted", "season_transition_required", "saved_health_baseline_missing",
    "health_healing_or_permanent_effect_authority_unsupported", "sporting_owner_drift",
    "intake_source_requires_native_calendar_materialization", "disciplinary_source_requires_native_activation_authority",
    "ranking_source_requires_edition_binding_or_correction",
}
SYNTHETIC_LIST = re.compile(r"synthetic-[a-z0-9-]{1,63}(?:,synthetic-[a-z0-9-]{1,63}){0,23}")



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
    expected_position: str | None = None
    expected_receipt_ordinal: int | None = None

    def __post_init__(self):
        if not IDENTIFIER.fullmatch(self.expected_head):
            raise ValueError("Invalid expected Saved revision")
        if self.expected_position is not None and not TOKEN.fullmatch(self.expected_position):
            raise ValueError("Invalid expected Saved position")
        if self.expected_receipt_ordinal is not None and (
            self.expected_position is None or type(self.expected_receipt_ordinal) is not int
            or self.expected_receipt_ordinal < 0
        ):
            raise ValueError("Invalid expected Saved receipt ordinal")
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
                try:
                    code = http_detail_code(json.loads(exc.read(4096)))
                except (ValueError, OSError, HTTPException):
                    code = None
                details = {"detail_code": code} if code is not None else {}
                raise Stop("http_rejected", operation=operation, status=exc.code, **details) from exc
        except (URLError, OSError, HTTPException, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise Stop("response_uncertain", operation=operation) from exc


def http_detail_code(body):
    detail = body.get("detail") if isinstance(body, dict) else None
    if isinstance(detail, dict):
        detail = detail.get("message")
    if not isinstance(detail, str):
        return None
    if detail.startswith("Unresolved player commitments: Editions "):
        return "unresolved_entry_commitments"
    return HTTP_DETAIL.get(detail)


def position(view):
    week = view["state"]["week"]
    calendar = week["calendar"]
    return (week["season_index"] * calendar["weeks_per_year"] + week["week"] - 1,
            week["week"] == calendar["weeks_per_year"],
            calendar["weeks_per_year"] * calendar["season_count"])


def stable_saved_position(view):
    """Fingerprint an inspected clean position; unlike managed CAS survives restart."""
    sporting = [view[key] for key in ("checkpoint_fingerprint", "tour_fingerprint")]
    if not all(TOKEN.fullmatch(value) for value in sporting):
        raise Stop("unexpected_response")
    identity = ["managed-auto-saved-position.v1", view["run_id"], view["branch_id"],
                view["saved_head_revision_id"], *sporting, view["state"]["week"]]
    return hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def safe_blockers(values):
    result = []
    for value in values:
        code, sep, context = value.partition(":")
        if code not in BLOCK_CODES:
            result.append("other_managed_review_required")
        elif sep and SYNTHETIC_LIST.fullmatch(context):
            result.append(value)
        else:
            result.append(code)
    return list(dict.fromkeys(result))


def parse_deadline(value):
    """Treat the operator's timestamp as an explicit instant, never local time."""
    try:
        deadline = datetime.fromisoformat(value)
        if deadline.utcoffset() is None:
            raise ValueError("Missing UTC offset")
        return deadline.astimezone(UTC)
    except (ValueError, OverflowError) as exc:
        raise argparse.ArgumentTypeError("Use an ISO timestamp with an explicit UTC offset") from exc


class Control:
    """Cooperative stop: never interrupt an in-flight signed write."""

    MAX_MARKER_BYTES = 16

    def __init__(self, path=None, *, deadline=None, now=lambda: datetime.now(UTC)):
        self.path = path
        self.requested = None
        self.deadline = deadline
        self.now = now

    def signal(self, signum, _frame):
        if signum == signal.SIGTERM:
            self.requested = "stop"
        elif self.requested is None:
            self.requested = "pause"

    def __call__(self):
        if self.requested == "stop":
            return "stop"
        if self.deadline is not None and self.now() >= self.deadline:
            return "deadline"
        if self.path is None:
            return self.requested
        try:
            descriptor = os.open(self.path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0))
            with os.fdopen(descriptor, "rb") as stream:
                if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                    raise Stop("control_file_invalid")
                # A bounded read must detect overflow, not accept a prefix
                # as the whole file (even a whitespace-only prefix).
                raw = stream.read(self.MAX_MARKER_BYTES + 1)
                if len(raw) > self.MAX_MARKER_BYTES:
                    raise Stop("control_file_invalid")
                value = raw.strip()
        except FileNotFoundError:
            return self.requested
        except OSError as exc:
            raise Stop("control_file_unavailable") from exc
        if value == b"stop":
            return "stop"
        if value == b"pause":
            return "pause"
        if value:
            raise Stop("control_file_invalid")
        return self.requested


def check_control(control):
    requested = control()
    if requested == "stop":
        raise Stop("stopped")
    if requested == "deadline":
        raise Stop("deadline_reached")
    if requested == "pause":
        raise Stop("paused")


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
        schema = supplied.get("schema_version")
        if schema != PORTFOLIO_SCHEMA and (schema not in PORTFOLIO_POLICY_SCHEMAS or stage != "decide"):
            raise Stop("unknown_entry_stage")
        data = {"schema_version": schema, "stage": stage, "ordinal": slot, "edition_id": target}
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
        raise Stop("review_required", blockers=safe_blockers(unexpected))
    if pending:
        return package_entry(pending, ordinal)
    if slot := view.get("next_slot"):
        if slot["conflicts"] or slot["blockers"] or slot.get("remaining", 0) <= 0:
            raise Stop("slot_blocked", slot=slot["number"], blockers=safe_blockers(slot["blockers"]),
                       conflicts=bool(slot["conflicts"]))
        return "next-slot", None, {}, None
    if blockers:
        terminal = "edition_not_terminal:"
        if any(not item.startswith(terminal) for item in blockers):
            raise Stop("review_required", blockers=safe_blockers(blockers))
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


def past_underfilled_editions(tour, view):
    """The career view only counts Editions of earlier weeks, so read their Saved outcomes."""
    found, cursor = [], ""
    while view.get("entry_portfolio", {}).get("past_editions") and cursor is not None:
        page, _ = tour.request(f"/entry-lists?expected_revision_id={view['saved_head_revision_id']}&limit=50{cursor}")
        found += [row["edition_id"] for row in page["editions"] if row["draw_outcome"] == "insufficient_applications"]
        last = page["next_before_edition_id"]
        cursor = f"&before_edition_id={last}" if last is not None else None
    return found


def require_clean_saved_view(view):
    recovery = view.get("draft_recovery")
    if recovery is not None:
        if (not isinstance(recovery, dict) or recovery.get("schema_version") != "gen2_admin_draft_recovery.v1"
                or recovery.get("saved_head_revision_id") != view["saved_head_revision_id"]
                or type(recovery.get("entries")) is not int or recovery["entries"] < 1
                or recovery.get("status") not in {"verified_working_draft", "journal_requires_review"}):
            raise Stop("unexpected_response")
        if recovery["status"] == "journal_requires_review":
            raise Stop("working_draft_recovery_requires_review")
        if view["saved"] is not False:
            raise Stop("unexpected_response")
    if view["saved"] is not True:
        raise Stop("working_draft_requires_review")


def clean_progress_event(report):
    """Report only a confirmed clean position, never a draft or command token."""
    return {
        "schema_version": "managed-auto-progress.v1",
        "event": "clean_saved_position",
        **{key: report[key] for key in ("run_id", "branch_id", "saved_head", "saved_position", "ordinal")},
        "signed_steps": len(report["steps"]),
    }


def run(tour, policy, *, control=lambda: None, checkpoint=None, progress=None):
    report = {"run_id": tour.run_id, "branch_id": tour.branch_id, "saved_head": policy.expected_head,
              "steps": [], "ordinal": None, "saved_position": None, "target_ordinal": policy.target_ordinal,
              "seed": policy.seed}
    first = True
    in_flight = None
    saved_view = None
    past_underfilled = None
    try:
        view, snapshot = tour.request()
        while True:
            if (view["run_id"], view["branch_id"]) != (tour.run_id, tour.branch_id):
                raise Stop("response_identity_changed")
            if view["saved_head_revision_id"] != report["saved_head"]:
                raise Stop("saved_head_changed", observed_head=view["saved_head_revision_id"])
            require_clean_saved_view(view)
            ordinal, last_week, horizon = position(view)
            current_position = stable_saved_position(view)
            if first and (policy.expected_position not in (None, current_position)
                          or policy.expected_receipt_ordinal not in (None, ordinal)):
                raise Stop("saved_position_mismatch")
            first = False
            if saved_view is not None and any(view[key] != saved_view[key]
                    for key in ("checkpoint_fingerprint", "tour_fingerprint")):
                raise Stop("saved_position_changed", requires_inspection=True)
            in_flight = None
            report.update(ordinal=ordinal, saved_position=current_position)
            if checkpoint is not None:
                try:
                    checkpoint(report)
                except (OSError, ValueError):
                    raise Stop("clean_receipt_not_persisted") from None
            if progress is not None:
                try:
                    progress(clean_progress_event(report))
                except OSError:
                    # No authorization to continue an explicitly monitored
                    # run after losing its progress channel. This point is
                    # already a confirmed Saved position; no retry is needed.
                    raise Stop("progress_stream_unavailable") from None
            if policy.target_ordinal >= horizon:
                raise Stop("target_outside_calendar")
            if ordinal >= policy.target_ordinal:
                raise Stop("target_reached" if ordinal == policy.target_ordinal else "target_passed")
            if past_underfilled is None:
                # Later in this run no underfilled Edition can become past: it stops the run first.
                past_underfilled = past_underfilled_editions(tour, view)
            if underfilled := [*past_underfilled, *underfilled_editions(view)]:
                raise Stop("entry_underfilled", edition_ids=underfilled)
            check_control(control)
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
            check_control(control)
            commit = {"command": command, "expected_preview_fingerprint": preview["preview_fingerprint"],
                      "explicit_confirmation": True}
            in_flight = command["action"]
            execution, executed_position = tour.request("/execute", commit, snapshot=snapshot)
            draft, observed_position = tour.request()
            if (observed_position != executed_position or draft["saved"] is not False
                    or draft["draft_version"] != view["draft_version"] + 1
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
            report.update(saved_head=revision["revision_id"], saved_position=None, ordinal=None)
            saved_view = draft
            report["steps"].append({"action": command["action"], "command_id": command["command_id"],
                                    "revision_id": report["saved_head"]})
            view, snapshot = tour.request()
            if snapshot != saved_position:
                raise Stop("saved_position_changed")
            # Both reviewed profiles publish underfill again from signed state.
            if (execution.get("entry", {}).get("outcome") == "insufficient_applications"
                    and not underfilled_editions(view)):
                raise Stop("saved_entry_outcome_missing")
    except Stop as stop:
        if in_flight is not None:
            report.update(saved_position=None, requires_inspection=True, attempted_action=in_flight)
        return {**report, "reason": stop.reason, **stop.details}
    except (AttributeError, KeyError, TypeError, ValueError):
        if in_flight is not None:
            report.update(saved_position=None, requires_inspection=True, attempted_action=in_flight)
        return {**report, "reason": "unexpected_response"}


def verified_persisted_receipt(tour, directory, seed):
    """Match the actual live clean position, never a file's date or alleged priority."""
    view, _ = tour.request()
    if (view["run_id"], view["branch_id"]) != (tour.run_id, tour.branch_id):
        raise Stop("response_identity_changed")
    require_clean_saved_view(view)
    fingerprint = stable_saved_position(view)
    receipt = read_receipt_for_position(directory, fingerprint)
    if (receipt["run_id"], receipt["branch_id"], receipt["seed"], receipt["saved_head"], receipt["ordinal"]) != (
        tour.run_id, tour.branch_id, seed, view["saved_head_revision_id"], position(view)[0],
    ):
        raise Stop("saved_position_mismatch")
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin")
    parser.add_argument("run_id")
    parser.add_argument("branch_id")
    starting = parser.add_mutually_exclusive_group(required=True)
    starting.add_argument("--expected-head")
    starting.add_argument("--resume-checkpoint", type=Path, help="Revalidate this previously verified clean Saved receipt")
    starting.add_argument("--resume-persisted", action="store_true", help="Find a persisted receipt at the exact live clean position")
    parser.add_argument("--expected-position", help="Exact stable Saved position from the previous report")
    parser.add_argument("--checkpoint-dir", type=Path, help="Existing private directory for durable clean Saved receipts")
    parser.add_argument("--control-file", type=Path, help="Optional file (up to 16 bytes) containing pause or stop")
    parser.add_argument("--progress-jsonl", action="store_true",
                        help="Stream verified clean positions as JSON Lines to local stderr")
    parser.add_argument("--stop-at", type=parse_deadline, help="ISO timestamp with UTC offset; finish only an in-flight write")
    parser.add_argument("--target-ordinal", required=True, type=int, help="Zero-based Run week; stop before its actions")
    parser.add_argument("--max-steps", required=True, type=int, help="Maximum signed writes (Save after each command)")
    parser.add_argument("--seed", required=True, type=int)
    parser.add_argument("--execute-reviewed", action="store_true")
    parser.add_argument("--confirm-results", action="store_true")
    args = parser.parse_args()
    try:
        tour = ManagedTour(args.origin, args.run_id, args.branch_id)
    except ValueError as exc:
        parser.error(str(exc))
    expected_head, expected_position = args.expected_head, args.expected_position
    expected_receipt_ordinal = None
    if args.resume_persisted:
        if args.checkpoint_dir is None or expected_position is not None:
            parser.error("--resume-persisted requires --checkpoint-dir and no explicit --expected-position")
        try:
            active = verified_persisted_receipt(tour, args.checkpoint_dir, args.seed)
        except Stop as stop:
            print(json.dumps({"reason": stop.reason, **stop.details, "steps": [], "saved_position": None}))
            return 2
        except (OSError, KeyError, TypeError, ValueError):
            print(json.dumps({"reason": "live_saved_receipt_unavailable", "steps": [], "saved_position": None}))
            return 2
        expected_head, expected_position = active["saved_head"], active["saved_position"]
    if args.resume_checkpoint is not None:
        if expected_position is not None:
            parser.error("--resume-checkpoint already supplies an expected position")
        try:
            receipt = read_receipt(args.resume_checkpoint)
        except (OSError, ValueError):
            parser.error("Cannot load the exact private clean Saved receipt")
        if (receipt["run_id"], receipt["branch_id"], receipt["seed"]) != (args.run_id, args.branch_id, args.seed):
            parser.error("Receipt does not match the explicit Run, Branch and seed")
        expected_head, expected_position = receipt["saved_head"], receipt["saved_position"]
        expected_receipt_ordinal = receipt["ordinal"]
    checkpoint = None if args.checkpoint_dir is None else lambda value: publish_receipt(args.checkpoint_dir, value)
    def print_progress(value):
        print(json.dumps(value, separators=(",", ":"), sort_keys=True), file=sys.stderr, flush=True)

    progress = print_progress if args.progress_jsonl else None
    control = Control(args.control_file, deadline=args.stop_at)
    old_int = signal.signal(signal.SIGINT, control.signal)
    old_term = signal.signal(signal.SIGTERM, control.signal)
    try:
        result = run(tour, Policy(
            expected_head, args.target_ordinal, args.max_steps, args.seed,
            args.execute_reviewed, args.confirm_results, expected_position,
            expected_receipt_ordinal=expected_receipt_ordinal), control=control,
            checkpoint=checkpoint, progress=progress)
    except ValueError as exc:
        parser.error(str(exc))
    finally:
        signal.signal(signal.SIGINT, old_int)
        signal.signal(signal.SIGTERM, old_term)
    print(json.dumps(result, indent=2))
    return 0 if result["reason"] in {"target_reached", "step_budget", "paused", "stopped", "deadline_reached"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
