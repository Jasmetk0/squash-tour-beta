"""Name-only native Run and versioned, manually authored exhibitions.

This mode shares the L5 store, revisions, branch pointer, draft chain and
content addressing. It does not create Tour or World authority as a side effect.
"""

import json
import os
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from pydantic import Field, StrictBool, StrictInt, model_validator

from beta_engine.application.manual_exhibition_player import authored_exhibition_player
from beta_engine.core import DeterministicRng
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.matches.match_engine import MatchEngine
from beta_engine.domain.matches.models import (
    MatchContext,
    MatchParticipantContext,
    MatchResult,
)
from beta_engine.domain.players.calendar_engine_player import calendar_engine_player
from beta_engine.domain.players.initial_pool import CustomInitialPoolPlayerCreate
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_containers import (
    INITIAL_BRANCH_DISPLAY_NAME,
    WORKING_RUN_STATUS,
    normalize_run_display_name,
)
from beta_engine.experiment_gen2 import manual_history as history
from beta_engine.experiment_gen2.l5store import (
    EMPTY_CREATION,
    EMPTY_SAVE,
    EMPTY_SCHEMA,
    HEADER_L5,
    L5Store,
)
from beta_engine.experiment_gen2.ledger import (
    GENESIS,
    G2ConflictError,
    G2IntegrityError,
    draft_link_of,
    sha,
    u_text,
)
from beta_engine.experiment_gen2.native_roster import (
    MAX_DRAFT_COMMANDS,
    ROSTER_ACTIONS,
    ROSTER_SCHEMA,
    ManualRosterState,
    match_summary,
    play_roster_match,
    reference,
)

CONTENT_KEY = "manual_standalone"
MATCH_ID = "manual-exhibition-1"
# Inert shell time frame, fixed by this origin schema. Do not reinterpret old
# names/revisions using a future creation default; it is not a sporting Calendar.
V1_TIME_FRAME = RunCalendar(61, 37, 2000, 50, schema_version="run_calendar.v1")


class ManualMatch(FrozenInput):
    schema_version: Literal["gen2.manual_exhibition.v1"] = "gen2.manual_exhibition.v1"
    match_id: Literal["manual-exhibition-1"] = MATCH_ID
    command_id: str
    seed: StrictInt
    input_context: MatchContext
    input_anchor: str
    result: MatchResult


class ManualState(FrozenInput):
    players: tuple[CustomInitialPoolPlayerCreate, ...] = ()
    match: ManualMatch | None = None

    @model_validator(mode="after")
    def check_shape(self):
        ids = tuple(p.player_id for p in self.players)
        if len(ids) > 2 or any(not pid for pid in ids) or len(set(ids)) != len(ids):
            raise ValueError("Manual exhibition requires up to two distinct authored player IDs")
        if self.match is not None:
            context = self.match.input_context
            participants = {context.player_a.player.player_id, context.player_b.player.player_id}
            if len(ids) != 2 or participants != set(ids):
                raise ValueError("Manual exhibition differs from its owned player roster")
        return self


class ManualPosition(FrozenInput):
    expected_saved_head: str = Field(min_length=1, max_length=128)
    expected_draft_version: StrictInt = Field(ge=0, le=MAX_DRAFT_COMMANDS)
    expected_draft_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


class ManualCommand(ManualPosition):
    action: Literal["add-player", "simulate", "add-roster-player", "update-roster-player", "play-exhibition"]
    command_id: str = Field(min_length=1, max_length=100)
    data: dict


class ManualExecute(FrozenInput):
    command: ManualCommand
    preview_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    explicit_confirmation: StrictBool


class PlayerIntent(FrozenInput):
    player: CustomInitialPoolPlayerCreate


class MatchIntent(FrozenInput):
    player_a_id: str = Field(min_length=1, max_length=128)
    player_b_id: str = Field(min_length=1, max_length=128)
    seed: StrictInt = Field(ge=0, le=2**63 - 1)


def _dump(model):
    return model.model_dump(mode="json")


def _digest(obj):
    return sha(u_text(obj))


def _opening(name):
    name = normalize_run_display_name(name)
    identity = _digest({"schema_version": EMPTY_SCHEMA, "display_name": name})[:32]
    return {
        "schema_version": EMPTY_SCHEMA,
        "run_id": f"run-{identity}",
        "branch_id": f"branch-{identity}",
        "revision_id": f"saved-revision-{identity}",
        "display_name": name,
        "branch_display_name": INITIAL_BRANCH_DISPLAY_NAME,
        "viewer_branch_id": f"branch-{identity}",
        "run_status": WORKING_RUN_STATUS,
        "time_frame": V1_TIME_FRAME.to_metadata(),
    }


def _state_summary(state):
    return {"state": _digest(_dump(state)), "mode": (
        ROSTER_SCHEMA if isinstance(state, ManualRosterState) else EMPTY_SCHEMA
    )}


def _revision(origin, sequence, state, steps, parent, *, branch_id=None):
    creation = parent is None
    kind = EMPTY_CREATION if creation else EMPTY_SAVE
    state_root, origin_root = _digest(_dump(state)), _digest(origin)
    parent_id, parent_root = parent if parent is not None else (None, None)
    revision_id = origin["revision_id"] if creation else (
        "saved-revision-" + _digest({"parent_root": parent_root, "state": state_root, "steps": steps})[:32]
    )
    return {
        "format": HEADER_L5, "payload_schema_version": EMPTY_SCHEMA,
        "run_id": origin["run_id"], "branch_id": branch_id or origin["branch_id"],
        "sporting_branch_id": origin["branch_id"],
        "revision_id": revision_id, "sequence": sequence,
        "parent_revision_id": parent_id, "parent_root": parent_root,
        "kind": kind, "top": {"native_manual_origin": origin_root},
        "components": {} if creation else {CONTENT_KEY: state_root},
        "summary": _digest(_state_summary(state)),
        "steps": steps,
        "change_summary": {"kind": kind, **({"native_manual_origin": origin} if creation else {})},
        # An empty/exhibition-only Run is neither a Tour nor its checkpoint.
        "tour_fingerprint": None, "checkpoint_fingerprint": None,
    }


@contextmanager
def _transaction(store):
    store.assert_same_file()
    store.db.execute("BEGIN IMMEDIATE")
    try:
        yield
        store.assert_same_file()
        store.db.execute("COMMIT")
    except BaseException:
        # SQLITE_FULL and certain I/O faults can roll back automatically.
        # Preserve the original storage fault for the HTTP recovery contract.
        if store.db.in_transaction:
            store.db.execute("ROLLBACK")
        raise


def _write(store, origin, state, requests, parent, sequence, records=None, *, branch_id=None):
    if isinstance(state, ManualRosterState):
        # The roster state signs one digest per exhibition. Write only records
        # not reachable before this Save; historical results are not duplicated.
        for item, record in (records or {}).items():
            if store.put_blob(u_text(_dump(record))) != item:
                raise G2IntegrityError("Manual exhibition does not match its stored reference")
    steps = [store.put_blob(u_text(_dump(request))) for request in requests]
    header = _revision(origin, sequence, state, steps, parent, branch_id=branch_id)
    store.put_blob(u_text(origin))
    if parent is not None:
        store.put_blob(u_text(_dump(state)))
    store.put_blob(u_text(_state_summary(state)))
    root = store.put_revision(header)
    store.move_branch(origin["run_id"], header["branch_id"], header["revision_id"], root, expected=parent)
    return header["revision_id"], root


def create_empty(target: Path, *, name: str, confirmation: str | None = None):
    from beta_engine.experiment_gen2.native_creation import _require_unused_destination

    target = target.absolute()
    _require_unused_destination(target)
    origin = _opening(name)
    review = _digest(origin)
    if confirmation is None:
        return {**origin, "preview_fingerprint": review, "preview_only": True}
    if confirmation != review:
        raise ValueError("Creation inputs changed. Review the current opening again.")
    with TemporaryDirectory(dir=target.parent, prefix=".gen2-empty-") as folder:
        source = Path(folder) / "new.sqlite"
        with closing(L5Store(source, create=True, run_id=origin["run_id"])) as store:
            with _transaction(store):
                head, root = _write(store, origin, ManualState(), (), None, 1)
            report = audit_manual(store, origin["run_id"], origin["branch_id"])
            if (report["head"], report["root"], report["steps"]) != (head, root, 0):
                raise G2IntegrityError("Empty creation produced an unexpected Saved head")
            if store.db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise G2IntegrityError("Invalid SQLite file")
        _require_unused_destination(target)
        os.link(source, target)
    return {**origin, "root": root, "preview_fingerprint": review, "preview_only": False}


def _position(position, head, version, state):
    if (position.expected_saved_head, position.expected_draft_version, position.expected_draft_fingerprint) != (
        head, version, _digest(_dump(state)),
    ):
        raise G2ConflictError("Saved HEAD or Working Draft changed; review again")


def _manual_player(player, roster, seed):
    if player.created_for_season != "2000/2001":
        raise ValueError("Manual exhibition starts in the default empty Run time frame")
    # Use the shared pure authoring projection, never a stock repository.
    return authored_exhibition_player(
        player, workspace_fingerprint=_digest([_dump(p) for p in roster]), seed=seed,
    )


def _apply_v1(origin, saved_head, draft, signed, command):
    if draft.match is not None:
        raise ValueError("This bounded Run already has a standalone match")
    if command.action == "add-player":
        player = PlayerIntent.model_validate(command.data).player
        if not player.player_id or len(player.player_id) > 128:
            raise ValueError("An authored player requires a nonempty stable player ID")
        if len(draft.players) >= 2 or player.player_id in {p.player_id for p in draft.players}:
            raise ValueError("Only two distinct authored players can be added")
        roster = (*draft.players, player)
        _manual_player(player, roster, 0)  # fail invalid age and sporting input before writing
        return ManualState(players=roster)

    intent = MatchIntent.model_validate(command.data)
    ids = {intent.player_a_id, intent.player_b_id}
    if len(ids) != 2 or len(signed.players) != 2 or {p.player_id for p in signed.players} != ids:
        raise ValueError("Standalone match requires two distinct owned players in the reviewed Saved roster")
    if draft != signed:
        raise ValueError("Save the reviewed roster before simulating")
    players = {p.player_id: calendar_engine_player(_manual_player(p, signed.players, intent.seed))
               for p in signed.players}
    context = MatchContext(
        match_id=MATCH_ID, player_a=MatchParticipantContext(player=players[intent.player_a_id]),
        player_b=MatchParticipantContext(player=players[intent.player_b_id]),
        best_of=5, games_to=11, win_by=2,
    )
    anchor = _digest({
        "schema_version": "gen2.manual_match_anchor.v1",
        "run_id": origin["run_id"], "branch_id": origin["branch_id"], "saved_head": saved_head,
        "roster": _digest(_dump(signed)), "match_context": _dump(context), "seed": intent.seed,
    })
    result = MatchEngine(DeterministicRng(intent.seed)).simulate(context, log_anchor_hash=anchor)
    return ManualState(players=signed.players, match=ManualMatch(
        command_id=command.command_id, seed=intent.seed,
        input_context=context, input_anchor=anchor, result=result,
    ))


def _apply_roster(origin, saved_head, draft, signed, command):
    # The first explicit v2 action lifts only the previous v1 state into
    # a new revision. The original signed v1 result remains byte-for-byte.
    records = () if isinstance(draft, ManualRosterState) or draft.match is None else (draft.match,)
    state = draft if isinstance(draft, ManualRosterState) else ManualRosterState(
        players=draft.players, match_refs=tuple(reference(match) for match in records),
    )

    if command.action in {"add-roster-player", "update-roster-player"}:
        player = PlayerIntent.model_validate(command.data).player
        if not player.player_id or len(player.player_id) > 128:
            raise ValueError("An authored player requires a nonempty stable player ID")
        by_id = {entry.player_id: i for i, entry in enumerate(state.players)}
        index = by_id.get(player.player_id)
        if command.action == "add-roster-player":
            if index is not None:
                raise ValueError("This authored player ID already exists in the roster")
            roster = (*state.players, player)
        else:
            if index is None:
                raise ValueError("Only an existing authored player can be updated")
            if player == state.players[index]:
                raise ValueError("No authored player values changed")
            roster = (*state.players[:index], player, *state.players[index + 1:])
        _manual_player(player, (player,), 0)
        return ManualRosterState(players=roster, match_refs=state.match_refs), records

    if state.players != signed.players:
        raise ValueError("Save the reviewed roster before simulating")
    intent = MatchIntent.model_validate(command.data)
    match = play_roster_match(origin, saved_head, command.command_id, intent, signed, _manual_player)
    return ManualRosterState(players=state.players, match_refs=(*state.match_refs, reference(match))), (*records, match)


def _review(origin, head, root, version, state, signed, command, *, versioned=False):
    _position(command, head, version, state)
    if version >= MAX_DRAFT_COMMANDS:
        raise G2ConflictError("Save the Working Draft before reviewing more authored commands")
    if command.action in ROSTER_ACTIONS:
        proposed, records = _apply_roster(origin, head, state, signed, command)
        scope = ROSTER_SCHEMA
    else:
        if versioned or isinstance(state, ManualRosterState):
            raise G2ConflictError("This branch requires versioned exhibition commands")
        proposed, records = _apply_v1(origin, head, state, signed, command), ()
        scope = EMPTY_SCHEMA
    fingerprint = _digest({
        "scope": scope, "run_id": origin["run_id"], "branch_id": origin["branch_id"],
        "saved_head": head, "saved_root": root, "command": _dump(command),
        "proposed_state": _digest(_dump(proposed)),
    })
    return proposed, fingerprint, records


def _receipt(request, head, version, state):
    return {
        "action": request.command.action, "command_id": request.command.command_id,
        "saved_head_revision_id": head, "draft_version": version,
        "draft_fingerprint": _digest(_dump(state)), "preview_fingerprint": request.preview_fingerprint,
    }


def _replay_one(origin, head, root, signed, state, request, version, receipts, records, *, versioned=False):
    if not request.explicit_confirmation:
        raise G2IntegrityError("Manual command approval was not explicit")
    key = (origin["branch_id"], request.command.command_id)
    if key in receipts:
        raise G2IntegrityError("Committed or recovered command ID is not unique")
    proposed, proof, new_records = _review(
        origin, head, root, version, state, signed, request.command, versioned=versioned,
    )
    if request.preview_fingerprint != proof:
        raise G2IntegrityError("Reviewed manual command proof does not match replay")
    receipts[key] = (request, _receipt(request, head, version + 1, proposed))
    records.update((reference(match).digest, match) for match in new_records)
    return proposed


def _state_at(store, entry):
    component = entry[2]["components"].get(CONTENT_KEY)
    if component is None:
        return ManualState()  # only the already verified empty origin/Restore
    raw = store.get_blob(component)
    payload = json.loads(raw)
    schema = payload.get("schema_version")
    model = ManualRosterState if schema == ROSTER_SCHEMA else ManualState
    return model.model_validate_json(raw)


def _read_saved(store, run_id, branch_id):
    store.assert_same_file()
    epoch = store.db.execute("PRAGMA data_version").fetchone()
    bound = store.branch_head(run_id, branch_id)
    newest = store.authenticated_lineage(run_id, branch_id, expected_head=bound)
    chain = list(reversed(newest))
    initial = chain[0][2]
    top = initial.get("top")
    if initial["kind"] != EMPTY_CREATION or not isinstance(top, dict) or set(top) != {"native_manual_origin"}:
        raise G2IntegrityError("Native manual opening requires its parentless L5 root")
    origin = store.get_json(top["native_manual_origin"])
    if not isinstance(origin, dict) or not isinstance(origin.get("display_name"), str):
        raise G2IntegrityError("Native manual opening lacks its authored Run name")
    if origin != _opening(origin["display_name"]) or (origin["run_id"], origin["branch_id"]) != (
        run_id, initial["branch_id"],
    ):
        raise G2IntegrityError("Native manual opening has a foreign identity")
    signed = ManualState()
    receipts, records, known = {}, {}, {}
    parent, visible = None, None
    versioned = False
    for row in chain:
        head, root, header = row
        if header["kind"] == history.FORK:
            history.verify_fork(store, run_id, origin["branch_id"], row, known[visible[0]])
            parent, versioned = row, True
            continue
        if header["kind"] == history.RESTORE:
            change = header["change_summary"]
            target_id = change.get("target_saved_revision_id") if isinstance(change, dict) else None
            target = known.get(target_id) if isinstance(target_id, str) else None
            if target is None:
                raise G2IntegrityError("Manual Restore target is outside the earlier Saved lineage")
            history.validate_restore(store, run_id, row, parent, target, visible, origin["viewer_branch_id"])
            signed = _state_at(store, target)
            known[head], parent, visible, versioned = row, row, row[:2], True
            continue
        steps = header["steps"]
        if not isinstance(steps, list) or len(steps) > MAX_DRAFT_COMMANDS or (parent is None) != (steps == []):
            raise G2IntegrityError("Native manual revision has an invalid command batch")
        proposed, new_records = signed, {}
        for version, digest in enumerate(steps):
            raw = store.get_blob(digest)
            request = ManualExecute.model_validate_json(raw)
            if raw != u_text(_dump(request)):
                raise G2IntegrityError("Native manual request is not canonical")
            scope = {**origin, "branch_id": header["branch_id"]}
            proposed = _replay_one(scope, visible[0], parent[1], signed, proposed, request, version,
                                   receipts, new_records, versioned=versioned)
        if not isinstance(proposed, ManualRosterState) and len(steps) > 3:
            raise G2IntegrityError("Native manual v1 revision has an invalid command batch")
        expected = _revision(origin, header["sequence"], proposed, steps, parent[:2] if parent else None,
                             branch_id=header["branch_id"])
        if header != expected or root != _digest(expected):
            raise G2IntegrityError("Native manual revision differs from independent replay")
        summary = store.get_json(header["summary"])
        if summary != _state_summary(proposed):
            raise G2IntegrityError("Native manual summary differs from independent replay")
        if parent is not None and store.get_blob(header["components"][CONTENT_KEY]) != u_text(_dump(proposed)):
            raise G2IntegrityError("Native manual state differs from independent replay")
        for digest, match in new_records.items():
            if store.get_blob(digest) != u_text(_dump(match)):
                raise G2IntegrityError("Native manual exhibition differs from independent replay")
        records.update(new_records)
        known[head], signed, parent, visible = row, proposed, row, row[:2]
    store.assert_same_file()
    if (store.branch_head(run_id, branch_id) != bound
            or store.db.execute("PRAGMA data_version").fetchone() != epoch):
        raise G2ConflictError("Saved HEAD changed during independent replay")
    return origin, signed, receipts, records, newest, visible, versioned


def audit_manual(store, run_id, branch_id):
    _, _, receipts, _, chain, _, _ = _read_saved(store, run_id, branch_id)
    # The internal audit/portability contract pins the physical L5 pointer,
    # including a Fork binding; the user-facing history hides that envelope.
    head, root = chain[0][:2]
    return {"head": head, "root": root, "started_at": chain[-1][0], "steps": len(receipts),
            "revisions": len(chain) - 1, "anchor": "not-used"}


class ManualRuntime:
    """Single-loop Admin runtime, with the same L5 draft link and branch CAS."""

    def __init__(self, store, run_id, branch_id):
        self.store, self.run_id, self.branch_id = store, run_id, branch_id
        self.read_version = self._data_version()
        self.origin, self.signed, self.receipts, self.records, self.chain, self.visible, self.versioned = _read_saved(
            store, run_id, branch_id,
        )
        self.head = self.chain[0][:2]
        self.scope = {**self.origin, "branch_id": branch_id}
        self.state, self.requests, self.rows = self.signed, [], []
        self.draft_records = {}
        self._recover()
        self._check()

    def _data_version(self):
        return self.store.db.execute("PRAGMA data_version").fetchone()[0]

    def _journal(self):
        return self.store.db.execute(
            "SELECT seq, base_root, parent_link, link, body FROM l5_drafts WHERE branch_id=? ORDER BY seq",
            (self.branch_id,),
        ).fetchall()

    def _check(self):
        self.store.assert_same_file()
        if (self.store.branch_head(self.run_id, self.branch_id) != self.head or self._journal() != self.rows
                or self._data_version() != self.read_version):
            raise G2ConflictError("Saved HEAD or Working Draft changed; reopen")

    def _recover(self):
        for row in self._journal():
            seq, base, parent, link, raw = row
            previous = self.rows[-1][3] if self.rows else GENESIS
            if (seq != len(self.rows) + 1 or base != self.head[1] or parent != previous
                    or draft_link_of(self.run_id, self.branch_id, base, parent, seq, sha(raw)) != link):
                raise G2IntegrityError("Manual Working Draft does not authenticate against its Saved head")
            request = ManualExecute.model_validate_json(raw)
            if raw != u_text(_dump(request)).encode():
                raise G2IntegrityError("Manual Working Draft request is not canonical")
            self.state = _replay_one(self.scope, self.visible[0], self.head[1], self.signed, self.state, request,
                                     len(self.requests), self.receipts, self.draft_records, versioned=self.versioned)
            self.rows.append(row)
            self.requests.append(request)

    def _record(self, item):
        if item.digest in self.draft_records:
            return self.draft_records[item.digest]
        return self.records[item.digest]

    def _view_state(self, state):
        if not isinstance(state, ManualRosterState):
            return _dump(state)
        records = [self._record(item) for item in state.match_refs]
        return {
            "schema_version": ROSTER_SCHEMA, "players": [_dump(player) for player in state.players],
            "match": _dump(records[-1]) if records else None,
            "matches": [match_summary(record) for record in records],
        }

    def match_detail(self, match_id):
        self._check()
        for state, saved in ((self.signed, True), (self.state, False)):
            if isinstance(state, ManualRosterState):
                item = next((item for item in state.match_refs if item.match_id == match_id), None)
                record = self._record(item) if item else None
            else:
                record = state.match if state.match and state.match.match_id == match_id else None
            if record is not None:
                return {"run_id": self.run_id, "branch_id": self.branch_id, "match": _dump(record), "saved": saved}
        return None

    def view(self):
        self._check()
        return {
            "run_id": self.run_id, "branch_id": self.branch_id, "display_name": self.origin["display_name"],
            "saved_head_revision_id": self.visible[0], "saved_head_root": self.visible[1],
            **({"requires_versioned_actions": True} if self.versioned else {}),
            "draft_version": len(self.requests), "draft_fingerprint": _digest(_dump(self.state)),
            "saved": self._view_state(self.signed), "draft": self._view_state(self.state),
        }

    def preview(self, command):
        self._check()
        if (self.branch_id, command.command_id) in self.receipts:
            raise G2ConflictError("A command with this ID was previously executed")
        proposed, proof, _ = _review(self.scope, self.visible[0], self.head[1], len(self.requests),
                                     self.state, self.signed, command, versioned=self.versioned)
        return {"preview_fingerprint": proof, "proposed_draft_fingerprint": _digest(_dump(proposed))}

    def execute(self, request):
        self._check()
        if not request.explicit_confirmation:
            raise G2ConflictError("Manual command approval must be explicit")
        command = request.command
        key = (self.branch_id, command.command_id)
        prior = self.receipts.get(key)
        if prior is not None:
            if prior[0] != request:
                raise G2ConflictError("Command ID conflicts with an earlier review")
            return prior[1]
        proposed, proof, records = _review(self.scope, self.visible[0], self.head[1], len(self.requests),
                                           self.state, self.signed, command, versioned=self.versioned)
        if request.preview_fingerprint != proof:
            raise G2ConflictError("Manual command preview changed; review again")
        raw = u_text(_dump(request)).encode()
        seq, previous = len(self.rows) + 1, self.rows[-1][3] if self.rows else GENESIS
        link = draft_link_of(self.run_id, self.branch_id, self.head[1], previous, seq, sha(raw))
        row = (seq, self.head[1], previous, link, raw)
        with _transaction(self.store):
            self._check()
            self.store.db.execute("INSERT INTO l5_drafts VALUES (?,?,?,?,?,?)", (self.branch_id, *row))
        self.state = proposed
        self.draft_records.update((reference(match).digest, match) for match in records)
        self.rows.append(row)
        self.requests.append(request)
        result = _receipt(request, self.visible[0], len(self.requests), self.state)
        self.receipts[key] = (request, result)
        return result

    def save(self, request):
        _position(request, self.visible[0], len(self.requests), self.state)
        if not self.requests:
            raise G2ConflictError("There is no authored change to Save")
        with _transaction(self.store):
            self._check()
            head = _write(self.store, self.origin, self.state, self.requests, self.head,
                          self.chain[0][2]["sequence"] + 1, self.draft_records, branch_id=self.branch_id)
            header = self.store.read_header(self.run_id, *head)
            self.store.db.execute("DELETE FROM l5_drafts WHERE branch_id=?", (self.branch_id,))
        self.head, self.visible, self.signed = head, head, self.state
        self.chain.insert(0, (*head, header))
        self.records.update(self.draft_records)
        self.draft_records = {}
        self.requests, self.rows = [], []
        return self.view()


    def _history_row(self, target):
        return next((row for row in history.public_history(self.chain, self.branch_id)
                     if row["revision_id"] == target), None)

    def history(self, target=None):
        self._check()
        rows = history.public_history(self.chain, self.branch_id)
        if target is not None:
            selection = next((row for row in rows if row["revision_id"] == target), None)
            if selection is None:
                raise G2ConflictError("Target is outside the authenticated Saved lineage")
            return selection
        return {"run_id": self.run_id, "branch_id": self.branch_id, "saved_revisions": rows}

    def _target(self, target):
        selection = next((row for row in self.chain if row[0] == target and row[2]["kind"] != history.FORK), None)
        if selection is None:
            raise G2ConflictError("Target is outside the authenticated Saved lineage")
        return selection

    def _clean(self):
        self._check()
        if self.requests:
            raise G2ConflictError("Save the Working Draft before reviewing history changes")

    def restore_preview(self, target):
        self._clean()
        selected = self._target(target)
        if selected[:2] == self.visible:
            raise G2ConflictError("This is already the current Saved revision")
        proof = history.restore_proof(self.run_id, self.branch_id, self.head, selected[:2])
        return {"run_id": self.run_id, "branch_id": self.branch_id, "target_saved_revision": self._history_row(target),
                "source_saved_revision": {"revision_id": self.visible[0], "root": self.visible[1]},
                "review": {"expected_review_fingerprint": proof}, "can_restore": True}

    def _restore_result(self, row):
        rid, root, header = row
        change = header["change_summary"]
        return {"run_id": self.run_id, "branch_id": self.branch_id, "revision_id": rid, "root": root,
                "target_saved_revision_id": change["target_saved_revision_id"],
                "safety_checkpoint": self.store.get_json(change["safety_checkpoint_root"])}

    def restore_execute(self, target, body):
        self._check()
        if not body.explicit_confirmation:
            raise G2ConflictError("Restore requires explicit confirmation")
        revision = history.restore_id(self.run_id, self.branch_id, body.command_id)
        prior = next((row for row in self.chain if row[0] == revision), None)
        if prior is not None:
            change = prior[2]["change_summary"]
            if (prior[2]["kind"] != history.RESTORE or prior[2]["branch_id"] != self.branch_id
                    or (change["target_saved_revision_id"], change["review"]) != (target, body.expected_review_fingerprint)):
                raise G2ConflictError("Restore command ID conflicts with an earlier review")
            return self._restore_result(prior)
        current = self.restore_preview(target)
        if current["review"]["expected_review_fingerprint"] != body.expected_review_fingerprint:
            raise G2ConflictError("Restore review changed; inspect it again")
        selected = self._target(target)
        restored = _state_at(self.store, selected)
        header, checkpoint = history.restore_header(
            self.run_id, self.branch_id, self.chain[0], selected, self.visible, body.command_id,
            self.origin["viewer_branch_id"],
        )
        with _transaction(self.store):
            self._clean()
            self.store.put_blob(u_text(checkpoint))
            root = self.store.put_revision(header)
            self.store.move_branch(self.run_id, self.branch_id, revision, root, expected=self.head)
        self.state, self.signed, self.head, self.visible = restored, restored, (revision, root), (revision, root)
        row = (revision, root, header)
        self.chain.insert(0, row)
        self.versioned = True
        return self._restore_result(row)

    def _fork_review(self, command):
        self._clean()
        selected = self._target(command.target_revision_id)
        history.ensure_new_name(self.store, self.run_id, self.origin["branch_id"], command)
        header = history.fork_header(self.run_id, self.branch_id, self.head, selected, command)
        self._check()
        return selected, header

    def fork_preview(self, command):
        command = history.normalized(command)
        _, header = self._fork_review(command)
        receipt = header["change_summary"]["manual_fork_receipt"]
        return {"run_id": self.run_id, "branch_id": self.branch_id, "command": receipt["command"],
                "new_branch_id": header["branch_id"], "target_saved_revision": self._history_row(command.target_revision_id),
                "source_saved_revision": {"revision_id": self.visible[0], "root": self.visible[1]},
                "preview_fingerprint": receipt["review"]}

    def _fork_result(self, pointer, selected):
        return {"run_id": self.run_id, "branch_id": pointer, "revision_id": selected[0], "root": selected[1]}

    def fork_execute(self, body):
        self._check()
        if not body.explicit_confirmation:
            raise G2ConflictError("Fork requires explicit confirmation")
        command = history.normalized(body.command)
        pointer, revision = history.fork_ids(self.run_id, self.branch_id, command.command_id)
        selected = self._target(command.target_revision_id)
        if (prior_root := self.store.revision_root(revision)) is not None:
            header = self.store.read_header(self.run_id, revision, prior_root)
            receipt = history.verify_fork(self.store, self.run_id, self.origin["branch_id"],
                                          (revision, prior_root, header), selected)
            chain = history.manual_lineage(self.store, self.run_id, self.origin["branch_id"], pointer)
            if ((revision, prior_root, header) not in chain or receipt["command"] != _dump(command)
                    or receipt["review"] != body.expected_preview_fingerprint):
                raise G2ConflictError("Fork command ID conflicts with an earlier review")
            self._check()
            return self._fork_result(pointer, selected)
        with _transaction(self.store):
            selected, header = self._fork_review(command)
            if header["change_summary"]["manual_fork_receipt"]["review"] != body.expected_preview_fingerprint:
                raise G2ConflictError("Fork review changed; inspect it again")
            root = self.store.put_revision(header)
            self.store.move_branch(self.run_id, pointer, revision, root)
        return self._fork_result(pointer, selected)
