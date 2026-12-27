"""Persistence for immutable Run/Branch Qualification Wild Card authority."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from beta_engine.domain.tournaments.qualification_wild_card_authority import (
    QualificationWildCardAuthority,
    build_qualification_wild_cards,
)
from beta_engine.infrastructure.db.models import (
    RunBranchModel,
    RunContainerModel,
    TournamentDrawInputAuthorityModel,
    TournamentQualificationWildCardAuthorityModel,
)
from beta_engine.infrastructure.db.tournament_entry_field import (
    TournamentEntryFieldStore,
)
from beta_engine.infrastructure.db.tournament_wild_card_authority import (
    TournamentWildCardAuthorityStore,
)


class TournamentQualificationWildCardAuthorityConflict(ValueError):
    """A Qualification WC command or authority conflicts with persisted state."""


@dataclass(frozen=True, slots=True)
class QualificationWildCardCommitRequest:
    command_id: str
    slot_count: int
    original_player_ids: tuple[str | None, ...]
    reserve_player_ids: tuple[str, ...] = ()
    unavailable_nominee_ids: tuple[str, ...] = ()


def _fingerprint(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def serialize_q_wc_row(row: TournamentQualificationWildCardAuthorityModel) -> dict:
    return {
        "run_id": row.run_id,
        "branch_id": row.branch_id,
        "event_id": row.event_id,
        "command_id": row.command_id,
        "request_fingerprint": row.request_fingerprint,
        "authority_fingerprint": row.authority_fingerprint,
        "entry_field_fingerprint": row.entry_field_fingerprint,
        "field_sequence": row.field_sequence,
        "payload_json": row.payload_json,
    }


def validate_q_wc_rows_shape(rows) -> None:
    seen: set[str] = set()
    for row in rows:
        if row.event_id in seen:
            raise ValueError("Saved Qualification WC authority contains duplicate event")
        seen.add(row.event_id)
        authority = QualificationWildCardAuthority.model_validate_json(row.payload_json)
        if (
            authority.run_id,
            authority.branch_id,
            authority.event_id,
            authority.resolved_by_command_id,
            authority.entry_field_fingerprint,
            authority.field_sequence,
            authority.fingerprint,
        ) != (
            row.run_id,
            row.branch_id,
            row.event_id,
            row.command_id,
            row.entry_field_fingerprint,
            row.field_sequence,
            row.authority_fingerprint,
        ):
            raise ValueError("Saved Qualification WC authority row is corrupt")


def load_live_q_wc_rows(
    session: Session, *, run_id: str, branch_id: str, verify: bool = False
) -> list[TournamentQualificationWildCardAuthorityModel]:
    rows = list(
        session.scalars(
            select(TournamentQualificationWildCardAuthorityModel)
            .where(
                TournamentQualificationWildCardAuthorityModel.run_id == run_id,
                TournamentQualificationWildCardAuthorityModel.branch_id == branch_id,
            )
            .order_by(TournamentQualificationWildCardAuthorityModel.event_id)
        ).all()
    )
    if verify and rows:
        store = TournamentQualificationWildCardAuthorityStore(session)
        for event_id in sorted({row.event_id for row in rows}):
            store.get(run_id=run_id, branch_id=branch_id, event_id=event_id)
    return rows


def delete_live_q_wc_rows(session: Session, *, run_id: str, branch_id: str) -> None:
    from sqlalchemy import delete

    session.execute(
        delete(TournamentQualificationWildCardAuthorityModel).where(
            TournamentQualificationWildCardAuthorityModel.run_id == run_id,
            TournamentQualificationWildCardAuthorityModel.branch_id == branch_id,
        )
    )


def restore_q_wc_rows(
    session: Session, *, run_id: str, branch_id: str, values: list[dict]
) -> None:
    for value in values:
        session.add(TournamentQualificationWildCardAuthorityModel(**value))


def verify_restored_q_wc_rows(
    session: Session, *, run_id: str, branch_id: str, values: list[dict]
) -> None:
    if not values:
        return
    store = TournamentQualificationWildCardAuthorityStore(session)
    for event_id in sorted({value["event_id"] for value in values}):
        store.get(run_id=run_id, branch_id=branch_id, event_id=event_id)


class TournamentQualificationWildCardAuthorityStore:
    def __init__(self, session: Session):
        self.session = session

    def _scope(self, run_id: str, branch_id: str, *, writing: bool = False) -> None:
        run = self.session.get(RunContainerModel, run_id)
        branch = self.session.get(RunBranchModel, branch_id)
        if run is None or branch is None or branch.run_id != run_id:
            raise ValueError("Tournament Qualification WC Run/Branch scope does not exist")
        if writing and (run.read_only or branch.read_only or branch.status == "archived"):
            raise ValueError("Tournament Qualification WC scope is not writable")

    def get(
        self, *, run_id: str, branch_id: str, event_id: str
    ) -> QualificationWildCardAuthority | None:
        self._scope(run_id, branch_id)
        row = self.session.get(
            TournamentQualificationWildCardAuthorityModel,
            (run_id, branch_id, event_id),
        )
        return None if row is None else self._load(row)

    def _load(
        self, row: TournamentQualificationWildCardAuthorityModel
    ) -> QualificationWildCardAuthority:
        history = TournamentEntryFieldStore(self.session).history(
            run_id=row.run_id,
            branch_id=row.branch_id,
            event_id=row.event_id,
        )
        if not history:
            raise ValueError("Tournament Qualification WC authority references missing Entry Field")
        if len(history) != row.field_sequence:
            raise ValueError("Tournament Qualification WC authority no longer references terminal Entry Field")
        field = history[-1]
        main_wc = (
            TournamentWildCardAuthorityStore(self.session).get(
                run_id=row.run_id,
                branch_id=row.branch_id,
                event_id=row.event_id,
            )
            if field.capacity.wild_card_slots
            else None
        )
        authority = QualificationWildCardAuthority.model_validate_json(row.payload_json)
        validate_q_wc_rows_shape((row,))
        if field.fingerprint != row.entry_field_fingerprint:
            raise ValueError("Tournament Qualification WC authority Entry Field fingerprint is stale")
        authority.verify_sources(
            field=field,
            main_wild_cards=main_wc,
            field_sequence=row.field_sequence,
        )
        return authority

    def _load_commit_inputs(self, run_id: str, branch_id: str, event_id: str):
        history = TournamentEntryFieldStore(self.session).history(
            run_id=run_id, branch_id=branch_id, event_id=event_id
        )
        if not history:
            raise ValueError("Tournament Qualification WC requires a persisted Tournament Entry Field")
        field = history[-1]
        main_wc = (
            TournamentWildCardAuthorityStore(self.session).get(
                run_id=run_id, branch_id=branch_id, event_id=event_id
            )
            if field.capacity.wild_card_slots
            else None
        )
        return field, len(history), main_wc

    def _check_commit_conflicts(self, key: tuple[str, str, str], command_id: str, request_fp: str):
        run_id, branch_id, event_id = key
        retry = self.session.scalar(
            select(TournamentQualificationWildCardAuthorityModel).where(
                TournamentQualificationWildCardAuthorityModel.run_id == run_id,
                TournamentQualificationWildCardAuthorityModel.branch_id == branch_id,
                TournamentQualificationWildCardAuthorityModel.command_id == command_id,
            )
        )
        if retry is not None:
            if retry.event_id != event_id or retry.request_fingerprint != request_fp:
                raise TournamentQualificationWildCardAuthorityConflict(
                    "Tournament Qualification WC command ID already has a different request"
                )
            return self._load(retry)
        if self.session.get(TournamentDrawInputAuthorityModel, key) is not None:
            raise TournamentQualificationWildCardAuthorityConflict(
                "Qualification WC authority cannot be committed after Draw Input is frozen"
            )
        if self.session.get(TournamentQualificationWildCardAuthorityModel, key) is not None:
            raise TournamentQualificationWildCardAuthorityConflict(
                "Tournament event already has canonical Qualification WC authority"
            )
        return None

    def commit(
        self,
        *,
        run_id: str,
        branch_id: str,
        event_id: str,
        request: QualificationWildCardCommitRequest,
    ) -> QualificationWildCardAuthority:
        self._scope(run_id, branch_id, writing=True)
        command_id = request.command_id
        if not isinstance(command_id, str) or not command_id.strip() or len(command_id) > 128:
            raise ValueError("Tournament Qualification WC requires a valid command ID")
        field, field_sequence, main_wc = self._load_commit_inputs(run_id, branch_id, event_id)
        proposed = build_qualification_wild_cards(
            field=field,
            main_wild_cards=main_wc,
            field_sequence=field_sequence,
            command_id=command_id,
            slot_count=request.slot_count,
            original_player_ids=request.original_player_ids,
            reserve_player_ids=request.reserve_player_ids,
            unavailable_nominee_ids=request.unavailable_nominee_ids,
        )
        request_fp = _fingerprint(
            {
                "entry_field_fingerprint": field.fingerprint,
                "field_sequence": field_sequence,
                "main_wild_card_authority_fingerprint": proposed.main_wild_card_authority_fingerprint,
                "slot_count": request.slot_count,
                "original_player_ids": list(request.original_player_ids),
                "reserve_player_ids": list(request.reserve_player_ids),
                "unavailable_nominee_ids": list(request.unavailable_nominee_ids),
            }
        )
        existing = self._check_commit_conflicts((run_id, branch_id, event_id), command_id, request_fp)
        if existing is not None:
            return existing
        self.session.add(
            TournamentQualificationWildCardAuthorityModel(
                run_id=run_id,
                branch_id=branch_id,
                event_id=event_id,
                command_id=command_id,
                request_fingerprint=request_fp,
                authority_fingerprint=proposed.fingerprint,
                entry_field_fingerprint=field.fingerprint,
                field_sequence=field_sequence,
                payload_json=proposed.model_dump_json(),
            )
        )
        self.session.flush()
        return proposed
