"""EXPERIMENT — DO NOT MERGE. Gen II-L in-process runtime over a ``G2Store``.

The runtime holds the strictly decoded sporting inputs of ONE branch HEAD and
executes real native ``next-slot`` / ``next-match`` commands through the
production domain path (``prepare_global_slot`` -> ``accept_slot`` ->
``apply_global_slot``). Only that sporting path is supported; every other
command is rejected as unsupported (recorded, never emulated).

Cost model of a warm step: the current sporting state is already decoded; a
step simulates the slot, serializes ONLY the new event(s), the Tour authority
(O(S)) and the checkpoint frame, advances a SHA-256 midstate of the checkpoint
fingerprint by the new events, and journals the command (O(request)). Save
inserts the increment and one header in one SQLite transaction and re-reads
exactly what it wrote. Nothing proportional to history length runs on a warm
step, except where the production domain itself still walks its in-memory
history (measured, not hidden).
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from types import SimpleNamespace

from beta_engine.experiment_gen2.ledger import (
    CP_KEY,
    GENESIS,
    HEADER_FORMAT,
    SENTINEL,
    TOUR_KEY,
    G2ConflictError,
    G2IntegrityError,
    G2Store,
    checkpoint_frame_split,
    checkpoint_state_text,
    compat_content_hash,
    draft_link_of,
    sha,
    u_text,
)

TOUR_SUMMARY = "Saved configured Tour, sporting state and Official ranking"


class G2Unsupported(ValueError):
    """The prototype deliberately does not implement this product path."""


def _fault(name):
    if os.environ.get("G2_FAULT") == name:
        raise RuntimeError(f"g2 fault injection: {name}")
    if os.environ.get("G2_CRASH") == name:
        os._exit(91)  # simulated process death (no cleanup, no rollback call)


class G2Runtime:
    def __init__(self, store: G2Store, run_id: str, branch_id: str):
        self.store, self.run_id, self.branch_id = store, run_id, branch_id
        self._scope = None
        self._semantic = True
        self.pending = []  # (request_json, [event texts])
        self.draft_link = GENESIS
        self.draft_version = 0
        self.recovery = None
        self.stats = {}

    # ------------------------------------------------------------- open / decode

    @classmethod
    def open(cls, store, run_id, branch_id, *, semantic=True, recover=True):
        self = cls(store, run_id, branch_id)
        self._semantic = semantic
        self._load_head(semantic=semantic)
        if recover:
            self.recovery = self._recover_draft()
        return self

    def close(self):
        if self._scope is not None:
            self._scope.__exit__(None, None, None)
            self._scope = None

    def _enter_scope(self):
        from beta_engine.domain.tournaments.calendar_global_slots import (
            global_replay_projection_scope,
        )

        self.close()
        # One private replay scope per runtime: it memoizes fingerprints of the
        # runtime's own frozen models and the domain's incremental midstates.
        self._scope = global_replay_projection_scope()
        self._scope.__enter__()

    def _load_head(self, *, semantic, head=None):
        self.lineage = self.store.verify_lineage(self.run_id, self.branch_id, head=head)
        rid, root, header = self.lineage.headers[0]
        self._decode(rid, root, header, self.lineage.blobs, self.lineage.head_events, semantic=semantic)
        self._data_version = self.store.data_version()

    def _decode(self, rid, root, header, blobs, events, *, semantic):
        from beta_engine.application.calendar_native_tour_context import (
            _verified_health_head,
        )
        from beta_engine.domain.calendar.run_calendar import RunCalendar
        from beta_engine.domain.run_packages import canonical_hash
        from beta_engine.domain.tournaments.calendar_tour import parse_tour_json
        from beta_engine.infrastructure.db.calendar_sporting_checkpoint import (
            parse_checkpoint_json,
        )
        from beta_engine.infrastructure.db.calendar_standalone_match_state import (
            _parse_saved_calendar_match_evidence,
        )
        from beta_engine.infrastructure.db.initial_world_state import (
            load_saved_initial_world,
        )
        from beta_engine.infrastructure.db.player_lifecycle_state import (
            load_saved_lifecycle,
        )
        from beta_engine.infrastructure.db.run_prospect_source_state import (
            load_saved_run_prospect_source,
        )

        cpref = header.get("checkpoint")
        if cpref is None or TOUR_KEY not in header["components"]["content"]:
            raise G2Unsupported("Gen II-L runtime requires a native global checkpoint and Tour authority")
        top = header["components"]["top"]
        payload = {k: json.loads(blobs[d]) for k, d in top.items() if k != "content"}
        payload["content"] = {k: json.loads(blobs[d]) for k, d in header["components"]["content"].items()}
        frame = blobs[cpref["frame"]]
        before, after = checkpoint_frame_split(frame)
        hasher = hashlib.sha256(before.encode())
        for i, body in enumerate(events):
            hasher.update(((("," if i else "") + body)).encode())
        final = hasher.copy()
        final.update(after.encode())
        if final.hexdigest() != cpref["fingerprint"]:
            raise G2IntegrityError("Checkpoint fingerprint differs from its authenticated events")
        state_text = checkpoint_state_text(frame, events)
        self._enter_scope()
        cp = parse_checkpoint_json(state_text)
        # Canonical round trip: the strictly decoded model must re-encode to the
        # exact authenticated bytes, else the incremental midstate is unsound.
        if cp.fingerprint != cpref["fingerprint"] or cp.schema_version != "calendar_sporting_checkpoint.v13":
            raise G2IntegrityError("Checkpoint text is not the canonical encoding of its model")
        if (cp.run_id, cp.branch_id) != (self.run_id, self.branch_id):
            raise G2IntegrityError("Checkpoint belongs to another Run/Branch")
        tour_component = payload["content"][TOUR_KEY]
        state = parse_tour_json(json.dumps(tour_component["state"]))
        if (
            canonical_hash(tour_component["state"]) != tour_component["fingerprint"]
            or state.fingerprint != tour_component["fingerprint"]
            or state.checkpoint_fingerprint != cpref["fingerprint"]
            or (state.run_id, state.branch_id) != (self.run_id, self.branch_id)
            or state.schema_version != "calendar_tour_authority.v5"
        ):
            raise G2IntegrityError("Tour authority does not bind this checkpoint/Run/Branch")
        evidence = _parse_saved_calendar_match_evidence(payload, run_id=self.run_id, branch_id=self.branch_id)
        world = load_saved_initial_world(payload, run_id=self.run_id, branch_id=self.branch_id)
        health = _verified_health_head(payload)
        lifecycle = load_saved_lifecycle(payload, run_id=self.run_id, branch_id=self.branch_id) or ()
        source = load_saved_run_prospect_source(payload, run_id=self.run_id)
        if semantic:
            from beta_engine.infrastructure.db.calendar_native_competition import (
                verify_competition_payload,
            )

            full = {**payload, "content": {**payload["content"], CP_KEY: {
                "fingerprint": cpref["fingerprint"], "state": json.loads(state_text)}}}
            # Complete sporting/Tour fold of this HEAD (the production verifier).
            verify_competition_payload(full, cp, evidence)
        self.head_id, self.head_root, self.header = rid, root, header
        self.payload = payload
        self.clock = RunCalendar.from_metadata(payload["run"]["run_calendar"])
        self.world, self.health, self.evidence, self.source = world, health, evidence, source
        self.lifecycle = {s.week.ordinal: s for s in lifecycle}
        self.cp = self.saved = cp
        self.state = self.signed = state
        self.frame, self._fp_after = frame, after
        self._fp_hasher = hasher
        self.events_len = len(events)
        self.ledger_link = cpref["ledger"]["link"]
        self.tour_text = u_text(tour_component)
        self.pending, self.draft_link = [], GENESIS

    def _ctx(self):
        rev = SimpleNamespace(
            saved_head_revision_id=self.head_id,
            saved_revision=SimpleNamespace(payload=self.payload),
            working_draft=SimpleNamespace(draft_version=self.draft_version),
        )
        return (self.clock, rev, self.world, self.health, self.cp, self.saved, self.evidence)

    def _native_inputs(self):
        life = self.lifecycle.get(self.cp.week.ordinal)
        if life is None or life.week != self.cp.week:
            raise G2IntegrityError("Saved lifecycle lacks the current checkpoint week")
        return life, self.source

    def _check_foreign_commit(self):
        if self.store.data_version() != self._data_version:
            # Another connection committed: no earlier proof survives.
            self.store.counters.full_reverifications += 1
            pending = list(self.pending)
            self._load_head(semantic=True)
            if pending:
                raise G2ConflictError("Store changed underneath unsaved work; reopen and recover")

    # ------------------------------------------------------------- commands

    def preview(self, command):
        from beta_engine.application.calendar_global_slot_service import (
            prepare_global_slot,
        )
        from beta_engine.application.native_full_simulation_closure import (
            saved_native_closure,
        )
        from beta_engine.domain.run_packages import canonical_hash

        cp, state = self.cp, self.state
        if command.action not in {"next-slot", "next-match"}:
            raise G2Unsupported(f"Gen II-L prototype does not implement {command.action}")
        if saved_native_closure(self.payload, branch_id=self.branch_id, calendar=self.clock):
            raise ValueError("This native Branch has a Saved final closure; explicitly extend the Run before new Tour work")
        if (
            self.head_id != command.expected_saved_head
            or cp.fingerprint != command.expected_checkpoint_fingerprint
            or state.fingerprint != command.expected_tour_fingerprint
        ):
            raise ValueError("Source HEAD or sporting/Tour input changed; Save and review again")
        reserved = {e.command_id for e in (*cp.week_events, *cp.continuations, *cp.closures)}
        reserved.update(e.command_id for e in cp.played_continuations)
        reserved.add(getattr(self.evidence, "knockout", self.evidence).command_id)
        if command.command_id in reserved:
            raise ValueError("Command ID collides with existing sporting history")
        slot, impact = prepare_global_slot(
            None, self._ctx(), state, command, signed=self.signed, native_inputs=self._native_inputs()
        )
        preview = {
            "schema_version": "calendar_tour_command_preview.v1",
            "run_id": self.run_id,
            "branch_id": self.branch_id,
            "command": command.model_dump(mode="json"),
            "week": cp.week.model_dump(mode="json"),
            "edition": None,
            "impact": impact,
        }
        preview["preview_fingerprint"] = canonical_hash(preview)
        return preview, slot

    def execute(self, request_json, *, journal=True):
        from beta_engine.application.calendar_global_slot_service import (
            apply_global_slot,
        )
        from beta_engine.application.calendar_tour_service import CalendarTourCommit
        from beta_engine.domain.run_packages import canonical_hash
        from beta_engine.domain.tournaments.calendar_global_slots import accept_slot
        from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt

        self._check_foreign_commit()
        request = CalendarTourCommit.model_validate(request_json)
        command = request.command
        for receipt in self.state.receipts:
            if receipt.command_id == command.command_id:
                if receipt.request != request.model_dump(mode="json"):
                    raise ValueError("Command ID already has a different payload or confirmation")
                return receipt.result
        preview, slot = self.preview(command)
        if preview["preview_fingerprint"] != request.expected_preview_fingerprint:
            raise ValueError("Confirmation is stale; review the current inputs again")
        match_id = preview["impact"]["selected_match_ids"][0] if command.action == "next-match" else None
        cp = self.cp
        successor, _completed = accept_slot(cp, slot, match_id=match_id)
        life, source = self._native_inputs()
        planned, result = apply_global_slot(
            None, self._ctx(), self.state, command, persist=False,
            native_inputs=(life, source, (slot, successor)),
        )
        tour = planned.model_copy(update={"receipts": planned.receipts + (
            CalendarTourReceipt(command_id=command.command_id, request=request.model_dump(mode="json"), result=result),
        )})
        # --- the increment: only new events, the frame and the Tour authority.
        old, new = cp.events, successor.events
        if len(new) < len(old) or any(a is not b for a, b in zip(old, new)):
            self.stats["prefix_identity_fallbacks"] = self.stats.get("prefix_identity_fallbacks", 0) + 1
            if tuple(new[: len(old)]) != tuple(old):
                raise G2Unsupported("Step rewrote earlier checkpoint events (not an append)")
        added = [u_text(e.model_dump(mode="json")) for e in new[len(old):]]
        frame = u_text({**successor.model_dump(mode="json", exclude={"events"}), "events": SENTINEL})
        if frame != self.frame:
            raise G2Unsupported("Step changed the checkpoint frame; prototype requires a stable frame")
        hasher = self._fp_hasher.copy()
        for count, body in enumerate(added, start=self.events_len):
            hasher.update(((("," if count else "") + body)).encode())
        final = hasher.copy()
        final.update(self._fp_after.encode())
        if final.hexdigest() != successor.fingerprint:
            raise G2IntegrityError("Incremental checkpoint fingerprint differs from the domain fingerprint")
        tour_body = tour.model_dump(mode="json")
        tour_fp = canonical_hash(tour_body)
        if tour_fp != tour.fingerprint:
            raise G2IntegrityError("Tour fingerprint differs from its canonical body")
        tour_text = u_text({"fingerprint": tour_fp, "state": tour_body})
        if journal:
            self._journal(request.model_dump(mode="json"), added, tour_text)
        self.cp, self.state = successor, tour
        self._fp_hasher, self.events_len = hasher, self.events_len + len(added)
        self.tour_text = tour_text
        self.pending.append((request.model_dump(mode="json"), added, tour_text))
        self.draft_version += 1
        return result

    def _journal(self, request, added, tour_text):
        body = u_text({"request": request, "events": [sha(e) for e in added], "tour": sha(tour_text)})
        seq = len(self.pending) + 1
        link = draft_link_of(self.run_id, self.branch_id, self.head_root, self.draft_link, seq, sha(body))
        db = self.store.db
        db.execute("BEGIN IMMEDIATE")
        try:
            if tuple(self.store.branch_head(self.run_id, self.branch_id)) != (self.head_id, self.head_root):
                raise G2ConflictError("Branch HEAD changed; reopen")
            db.execute("INSERT INTO g2_drafts VALUES (?,?,?,?,?,?,?)",
                       (self.run_id, self.branch_id, seq, self.head_root, self.draft_link, link, body.encode()))
            _fault("draft_before_commit")
            db.execute("COMMIT")
        except BaseException:
            db.execute("ROLLBACK")
            raise
        self._data_version = self.store.data_version()
        self.draft_link = link

    def _recover_draft(self):
        rows = self.store.db.execute(
            "SELECT seq, base_root, parent_link, link, body FROM g2_drafts WHERE run_id=? AND branch_id=? ORDER BY seq",
            (self.run_id, self.branch_id),
        ).fetchall()
        if not rows:
            return None
        parent, expected = GENESIS, []
        for seq, base_root, parent_link, link, body in rows:
            body = body.decode() if isinstance(body, bytes) else body
            if (seq != len(expected) + 1 or base_root != self.head_root or parent_link != parent
                    or draft_link_of(self.run_id, self.branch_id, base_root, parent, seq, sha(body)) != link):
                return {"status": "rejected", "reason": "draft journal does not authenticate against HEAD", "entries": len(rows)}
            expected.append(json.loads(body))
            parent = link
        # Replay every journaled command from the authenticated HEAD; accept the
        # draft only if each deterministic result reproduces the journaled digests.
        for seq, item in enumerate(expected, start=1):
            try:
                self.execute(item["request"], journal=False)
            except Exception as exc:  # noqa: BLE001 - recovery reports, never trusts
                self._load_head(semantic=self._semantic)
                return {"status": "rejected", "reason": f"replay failed: {exc}", "entries": len(rows)}
            _, added, tour_text = self.pending[-1]
            if [sha(e) for e in added] != item["events"] or sha(tour_text) != item["tour"]:
                self._load_head(semantic=self._semantic)
                return {"status": "rejected", "reason": f"replay of draft entry {seq} differs", "entries": len(rows)}
        self.draft_link = parent
        return {"status": "recovered", "entries": len(rows)}

    # ------------------------------------------------------------- save / restore

    def save(self, revision_id, *, kind="calendar_tour_authority"):
        if not self.pending:
            raise ValueError("Nothing to Save")
        self._check_foreign_commit()
        store, db = self.store, self.store.db
        tour_fp = self.state.fingerprint
        change_summary = {"kind": kind, "summary": TOUR_SUMMARY, "tour_fingerprint": tour_fp}
        added = [body for _, events, _ in self.pending for body in events]
        db.execute("BEGIN IMMEDIATE")
        try:
            if tuple(store.branch_head(self.run_id, self.branch_id)) != (self.head_id, self.head_root):
                raise G2ConflictError("Branch HEAD changed; reopen and review again")
            length = self.events_len - len(added)
            link = self.ledger_link
            if length:
                # Bind to the parent's ACTUAL stored bytes now, not a remembered hash.
                store.verify_entry(self.run_id, link, expected_seq=length)
            new_links = []
            for i, body in enumerate(added, start=length + 1):
                link = store.put_entry(self.run_id, link, i, body)
                new_links.append((link, i))
            _fault("save_after_entries")
            content = dict(self.header["components"]["content"])
            content[TOUR_KEY] = store.put_blob(self.run_id, self.tour_text)
            unchanged = [d for k, d in content.items() if k != TOUR_KEY] + [
                d for d in self.header["components"]["top"].values() if d is not None]
            present = db.execute(
                "SELECT count(*) FROM g2_blobs WHERE run_id=? AND digest IN (%s)" % ",".join("?" * len(unchanged)),
                (self.run_id, *unchanged)).fetchone()[0]
            if present != len(set(unchanged)):
                raise G2IntegrityError("An unchanged component row disappeared")
            header = {
                "format": HEADER_FORMAT, "run_id": self.run_id, "revision_id": revision_id,
                "branch_id": self.branch_id, "sequence": self.header["sequence"] + 1,
                "parent_revision_id": self.head_id, "parent_root": self.head_root, "kind": kind,
                "payload_schema_version": self.header["payload_schema_version"],
                "change_summary": change_summary,
                "components": {"top": dict(self.header["components"]["top"]), "content": content},
                "checkpoint": {"fingerprint": self.cp.fingerprint, "frame": self.header["checkpoint"]["frame"],
                               "ledger": {"length": self.events_len, "link": link}},
            }
            root = store.put_revision(header)
            _fault("save_after_revision")
            store.move_branch(self.run_id, self.branch_id, revision_id, root, expected=(self.head_id, self.head_root))
            db.execute("DELETE FROM g2_drafts WHERE run_id=? AND branch_id=?", (self.run_id, self.branch_id))
            # Re-read and authenticate exactly what this transaction wrote.
            store.read_header(self.run_id, revision_id, root)
            for new_link, seq in new_links:
                store.verify_entry(self.run_id, new_link, expected_seq=seq)
            store.fetch_blobs(self.run_id, [content[TOUR_KEY]], {})
            _fault("save_before_commit")
            db.execute("COMMIT")
        except BaseException:
            db.execute("ROLLBACK")
            raise
        self._data_version = store.data_version()
        self.lineage.headers.insert(0, (revision_id, root, header))
        self.lineage.blobs[content[TOUR_KEY]] = self.tour_text
        self.head_id, self.head_root, self.header = revision_id, root, header
        self.payload["content"][TOUR_KEY] = json.loads(self.tour_text)
        self.saved, self.signed = self.cp, self.state
        self.ledger_link = link
        self.pending, self.draft_link = [], GENESIS
        return {"revision_id": revision_id, "root": root, "sequence": header["sequence"],
                "change_summary": change_summary}

    def restore(self, target_revision_id, revision_id, *, previous_viewer_branch_id, restored_viewer_branch_id,
                semantic=True):
        from beta_engine.domain.run_revisions import (
            BRANCH_RESTORE_SAVED_REVISION_KIND,
            branch_restore_saved_revision_change_summary,
        )

        if self.pending:
            raise ValueError("Restore requires a clean Working Draft")
        self._check_foreign_commit()
        target = next((h for rid, _, h in self.lineage.headers if rid == target_revision_id), None)
        if target is None:
            raise ValueError("Restore target is not an authenticated ancestor of this Branch HEAD")
        store, db = self.store, self.store.db
        components, new_blobs = self._restore_components(target["components"], restored_viewer_branch_id)
        header = {
            "format": HEADER_FORMAT, "run_id": self.run_id, "revision_id": revision_id,
            "branch_id": self.branch_id, "sequence": self.header["sequence"] + 1,
            "parent_revision_id": self.head_id, "parent_root": self.head_root,
            "kind": BRANCH_RESTORE_SAVED_REVISION_KIND,
            "payload_schema_version": self.header["payload_schema_version"],
            "change_summary": branch_restore_saved_revision_change_summary(
                previous_head_revision_id=self.head_id, target_saved_revision_id=target_revision_id,
                previous_viewer_branch_id=previous_viewer_branch_id,
                restored_viewer_branch_id=restored_viewer_branch_id),
            "components": components, "checkpoint": target["checkpoint"],
        }
        db.execute("BEGIN IMMEDIATE")
        try:
            for text in new_blobs:
                store.put_blob(self.run_id, text)
            root = store.put_revision(header)
            store.move_branch(self.run_id, self.branch_id, revision_id, root, expected=(self.head_id, self.head_root))
            store.read_header(self.run_id, revision_id, root)
            db.execute("COMMIT")
        except BaseException:
            db.execute("ROLLBACK")
            raise
        # The restored state becomes the runtime only after a full decode (and
        # by default a complete sporting fold) of the target's actual bytes.
        self._load_head(semantic=semantic)
        return {"revision_id": revision_id, "root": root, "sequence": header["sequence"]}

    def _restore_components(self, target_components, restored_viewer_branch_id):
        """Production's Restore rewrite of ``run``/``branch`` (see ``restore_rules``)."""
        from beta_engine.experiment_gen2.restore_rules import (
            INITIAL_WORLD_KEY,
            SEASON_CLOSURE_KEY,
            restored_top,
        )

        top, content = target_components["top"], target_components["content"]
        population_ref = content.get(INITIAL_WORLD_KEY)
        wanted = [top["run"], top["branch"]] + ([population_ref] if population_ref else [])
        blobs = self.store.fetch_blobs(self.run_id, wanted, dict(self.lineage.blobs))
        population = (json.loads(blobs[population_ref]).get("state", {}).get("schema_version")
                      if population_ref else None)
        run, branch = restored_top(
            json.loads(blobs[top["run"]]), json.loads(blobs[top["branch"]]),
            self.payload["run"], self.payload["branch"],
            restored_viewer_branch_id=restored_viewer_branch_id,
            target_population_schema=population, has_season_closure=SEASON_CLOSURE_KEY in content)
        texts = [u_text(run), u_text(branch)]
        top = {**top, "run": sha(texts[0].encode()), "branch": sha(texts[1].encode())}
        return {**target_components, "top": top}, texts

    # ------------------------------------------------------------- projections

    def compat_content_hash(self):
        """Original production Saved content hash of HEAD (O(H), audit only)."""
        if self.pending:
            raise ValueError("HEAD has unsaved work")
        events = self.store.verify_chain(self.run_id, self.ledger_link, self.events_len, {}, collect=True)
        return compat_content_hash(self.header, self.lineage.blobs, events)

    def inspection(self, *, with_save_projection=True):
        """The production Tour inspection projection over this runtime's values."""
        from unittest import mock

        import beta_engine.application.calendar_tour_service as service_module

        state = self.state

        def lifecycle(_session, *, run_id, branch_id, week):
            found = self.lifecycle.get(week.ordinal)
            return found if found is not None and found.week == week else None

        service = service_module.CalendarTourService(None)
        with mock.patch.object(service_module, "get_lifecycle", lifecycle):
            result = service._inspection_from_context(
                None, self.run_id, self.branch_id, self._ctx(), state, self.signed, {}
            )
        if with_save_projection:
            started = time.perf_counter()
            result["save_projection_fingerprint"] = self.save_projection_fingerprint()
            self.stats["save_projection_seconds"] = round(time.perf_counter() - started, 4)
        return result

    def save_projection_fingerprint(self):
        """``canonical_hash`` of the complete working payload (UI continuity value).

        A flat hash whose prefix (the checkpoint fingerprint) changes on every
        step: inherently O(H) per call, streamed from authenticated ledger bytes.
        Payload-based conditions of the production helper are reproduced; its
        live-table conditions (prospect / staged ranking rows, Run metadata row)
        have no counterpart in this store and are taken as absent/equal.
        """
        from beta_engine.experiment_gen2.ledger import payload_pieces

        run, branch, content = self.payload["run"], self.payload["branch"], self.payload["content"]
        tour = json.loads(self.tour_text)["state"]
        ids = (run.get("run_id"), branch.get("branch_id"))
        if (
            branch.get("forked_from_branch_id") is not None
            or branch.get("forked_from_saved_revision_id") is not None
            or run.get("native_branch_closures")
            or content.get("run_prospect_source") is not None
            or any(t.get("public_event", {}).get("kind") == "season_transition_completed"
                   for t in tour.get("transitions", ()))
            or (self.cp.run_id, self.cp.branch_id) != ids
            or (tour.get("run_id"), tour.get("branch_id")) != ids
            or run.get("run_calendar") is None
            or tour.get("week", {}).get("calendar") != run.get("run_calendar")
        ):
            return None
        added = [e for _, events, _ in self.pending for e in events]
        events = self.store.verify_chain(
            self.run_id, self.ledger_link, self.events_len - len(added), {}, collect=True) + added
        tour_digest = sha(self.tour_text)
        header = {**self.header, "components": {**self.header["components"], "content": {
            **self.header["components"]["content"], TOUR_KEY: tour_digest}},
            "checkpoint": {**self.header["checkpoint"], "fingerprint": self.cp.fingerprint}}
        h = hashlib.sha256()
        for piece in payload_pieces(header, {**self.lineage.blobs, tour_digest: self.tour_text}, events, enc=str):
            h.update(piece.encode())
        return h.hexdigest()
