"""Pure Official Ranking calculation; publication belongs to Week Transition.

Inputs are authoritative, historically resolved records for one Run/Branch.
This module never reads active-player point totals or mutates stored history.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_serializer, model_validator

_HEX64_RE = re.compile(r"[0-9a-f]{64}")
_ROW_FIELDS_SET = frozenset(
    {"rank", "player_id", "points", "counted_results", "disciplinary_zeros"}
)
_SNAPSHOT_FIELDS_SET = frozenset(
    {
        "run_id",
        "branch_id",
        "week",
        "policy",
        "previous_fingerprint",
        "input_fingerprint",
        "rows",
    }
)


@dataclass(frozen=True)
class _RowCheckScope:
    run_id: str
    branch_id: str
    week_ord: int
    best_n: int


class FrozenInput(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)


class RankingWeek(FrozenInput):
    season_index: int = Field(ge=0, le=49)
    week: int = Field(ge=1, le=61)

    @property
    def ordinal(self) -> int:
        return self.season_index * 61 + self.week - 1


class DisciplinaryZero(FrozenInput):
    zero_id: str = Field(min_length=1)
    run_id: str = Field(min_length=1)
    branch_id: str = Field(min_length=1)
    player_id: str = Field(min_length=1)
    source_fingerprint: str = Field(min_length=1)
    effective_week: RankingWeek
    duration_weeks: int = Field(ge=1)

    def active_at(self, week: RankingWeek) -> bool:
        return 0 <= week.ordinal - self.effective_week.ordinal < self.duration_weeks


class WithDisciplinaryZeros(FrozenInput):
    disciplinary_zeros: tuple[DisciplinaryZero, ...] = ()

    @model_serializer(mode="wrap")
    def serialize_zeros(self, handler):
        data = handler(self)
        if not self.disciplinary_zeros:
            data.pop("disciplinary_zeros", None)
        return data


class OfficialRankingPolicy(FrozenInput):
    policy_id: str = Field(min_length=1)
    best_n: int = Field(default=15, ge=1)
    tie_break_version: Literal["result_profile_age_previous_token.v1"] = (
        "result_profile_age_previous_token.v1"
    )


def propose_next_season_policy(
    *,
    policy_id: str,
    previous_effective: OfficialRankingPolicy,
    best_n_override: int | None = None,
) -> OfficialRankingPolicy:
    """Materialize the next season's initial proposal from its predecessor.

    This does not propagate later edits through already authored future plans.
    The caller supplies the actual previous season's historically effective policy.
    """
    return OfficialRankingPolicy(
        policy_id=policy_id,
        best_n=previous_effective.best_n
        if best_n_override is None
        else best_n_override,
        tie_break_version=previous_effective.tie_break_version,
    )


class OfficialRankingPlayer(FrozenInput):
    player_id: str = Field(min_length=1)
    tie_break_token: str = Field(min_length=1)
    tour_entry_week: RankingWeek
    retired: bool = False


class OfficialRankingResult(FrozenInput):
    """One final Q + main total per Edition/player, with frozen provenance.

    first_publication_week is the actual initial eligibility boundary, retained
    when a later correction replaces this record. The caller resolves corrections
    and Ranked status at the requested historical boundary before calculation.
    """

    edition_id: str = Field(min_length=1)
    player_id: str = Field(min_length=1)
    source_fingerprint: str = Field(min_length=1)
    completed_week: RankingWeek
    first_publication_week: RankingWeek | None = Field(
        default=None,
        exclude_if=lambda value: value is None,
    )
    closing_eligibility_ordinal: int | None = Field(
        default=None,
        ge=1,
        exclude_if=lambda value: value is None,
    )
    qualification_points: int = Field(default=0, ge=0)
    main_points: int = Field(default=0, ge=0)
    validity_weeks: int = Field(default=61, ge=1)
    ranked: bool = True
    terminal_status: Literal["completed", "abandoned"] = "completed"

    @model_validator(mode="after")
    def publication_follows_completion(self) -> OfficialRankingResult:
        if self.first_publication_week is not None:
            if self.closing_eligibility_ordinal is not None:
                raise ValueError(
                    "Ranking result cannot carry both Official and Closing-only eligibility"
                )
            if self.first_publication_week.ordinal <= self.completed_week.ordinal:
                raise ValueError("Official eligibility must follow the completed week")
            return self
        if (
            self.closing_eligibility_ordinal != self.completed_week.ordinal + 1
            or self.completed_week != RankingWeek(season_index=49, week=61)
        ):
            raise ValueError(
                "Closing-only eligibility is reserved for final Season Week 61"
            )
        return self

    @property
    def eligibility_ordinal(self) -> int:
        return (
            self.first_publication_week.ordinal
            if self.first_publication_week is not None
            else self.closing_eligibility_ordinal
        )

    @property
    def points(self) -> int:
        return self.qualification_points + self.main_points


class OfficialRankingRow(WithDisciplinaryZeros):
    rank: int = Field(ge=1)
    player_id: str = Field(min_length=1)
    points: int = Field(ge=0)
    counted_results: tuple[OfficialRankingResult, ...]

    @model_validator(mode="after")
    def validate_counted_results(self) -> OfficialRankingRow:
        if any(z.player_id != self.player_id for z in self.disciplinary_zeros):
            raise ValueError("Disciplinary zero belongs to another player")
        if self.disciplinary_zeros != tuple(sorted(self.disciplinary_zeros, key=lambda z: z.zero_id)) or len({z.zero_id for z in self.disciplinary_zeros}) != len(self.disciplinary_zeros):
            raise ValueError("Disciplinary zeros must have unique canonical identities")
        if any(r.player_id != self.player_id for r in self.counted_results):
            raise ValueError("Counted result belongs to another player")
        editions = [r.edition_id for r in self.counted_results]
        if len(set(editions)) != len(editions):
            raise ValueError("Duplicate counted Edition")
        if self.points != sum(r.points for r in self.counted_results):
            raise ValueError("Ranking total differs from counted results")
        return self


class OfficialRankingSnapshot(FrozenInput):
    schema_version: Literal["official_ranking_calculation.v1"] = (
        "official_ranking_calculation.v1"
    )
    run_id: str = Field(min_length=1)
    branch_id: str = Field(min_length=1)
    week: RankingWeek
    policy: OfficialRankingPolicy
    previous_fingerprint: str | None = Field(pattern=r"^[0-9a-f]{64}$")
    input_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    rows: tuple[OfficialRankingRow, ...]

    @model_validator(mode="after")
    def validate_snapshot_structure(self) -> OfficialRankingSnapshot:
        if tuple(row.rank for row in self.rows) != tuple(range(1, len(self.rows) + 1)):
            raise ValueError("Ranking positions must be contiguous and ordered")
        ids = [row.player_id for row in self.rows]
        if len(set(ids)) != len(ids):
            raise ValueError("Duplicate ranking player")
        if any(a.points < b.points for a, b in zip(self.rows, self.rows[1:])):
            raise ValueError("Ranking points must be descending")
        zero_ids = [z.zero_id for row in self.rows for z in row.disciplinary_zeros]
        if len(set(zero_ids)) != len(zero_ids):
            raise ValueError("Duplicate disciplinary zero identity across ranking rows")
        for row in self.rows:
            for zero in row.disciplinary_zeros:
                if (zero.run_id, zero.branch_id) != (self.run_id, self.branch_id) or not zero.active_at(self.week):
                    raise ValueError("Disciplinary zero has invalid scope or effective week")
            if len(row.counted_results) > max(0, self.policy.best_n - len(row.disciplinary_zeros)):
                raise ValueError("Counted results exceed Best N")
            if row.counted_results != tuple(
                sorted(
                    row.counted_results,
                    key=lambda r: (
                        -r.points,
                        -r.completed_week.ordinal,
                        r.edition_id,
                    ),
                )
            ):
                raise ValueError("Counted result profile is not canonical")
            for result in row.counted_results:
                if result.first_publication_week is None:
                    raise ValueError(
                        "Official Ranking cannot contain Closing-only tournament results"
                    )
                age = self.week.ordinal - result.first_publication_week.ordinal
                if not result.ranked or not 0 <= age < result.validity_weeks:
                    raise ValueError("Counted result is not eligible at snapshot week")
        return self

    @property
    def fingerprint(self) -> str:
        if _is_exact_model(self, OfficialRankingSnapshot) and _is_snapshot_serializable(self):
            return _sorted_fingerprint(_snapshot_dict(self))
        return _fingerprint(self.model_dump(mode="json"))


def _fingerprint(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _sorted_fingerprint(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, separators=(",", ":"), ensure_ascii=True).encode()
    ).hexdigest()


def _is_exact_model(obj: object, model_type: type) -> bool:
    return type(obj) is model_type and obj.__pydantic_extra__ is None


def _is_nonempty_str(value: object) -> bool:
    if type(value) is not str or not value:
        return False
    if value.isascii():
        return True
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _is_valid_week_fields(week: RankingWeek) -> bool:
    s = week.season_index
    w = week.week
    if type(s) is not int or type(w) is not int:
        return False
    return 0 <= s <= 49 if 1 <= w <= 61 else False


def _is_valid_week(week: object) -> bool:
    if type(week) is not RankingWeek:
        return False
    if week.__pydantic_extra__ is not None:
        return False
    return _is_valid_week_fields(week)


def _is_valid_policy(policy: object) -> bool:
    if type(policy) is not OfficialRankingPolicy:
        return False
    if policy.__pydantic_extra__ is not None:
        return False
    if not _is_nonempty_str(policy.policy_id):
        return False
    if type(policy.best_n) is not int or policy.best_n < 1:
        return False
    return policy.tie_break_version == "result_profile_age_previous_token.v1"


def _is_valid_zero(zero: object) -> bool:
    if type(zero) is not DisciplinaryZero:
        return False
    if zero.__pydantic_extra__ is not None:
        return False
    text_fields = (
        zero.zero_id,
        zero.run_id,
        zero.branch_id,
        zero.player_id,
        zero.source_fingerprint,
    )
    if not all(map(_is_nonempty_str, text_fields)):
        return False
    if not _is_valid_week(zero.effective_week):
        return False
    return type(zero.duration_weeks) is int and zero.duration_weeks >= 1


def _is_valid_player(player: object) -> bool:
    if type(player) is not OfficialRankingPlayer:
        return False
    if player.__pydantic_extra__ is not None:
        return False
    if not _is_nonempty_str(player.player_id):
        return False
    if not _is_nonempty_str(player.tie_break_token):
        return False
    return _is_valid_week(player.tour_entry_week) and type(player.retired) is bool


def _has_valid_eligibility(result: OfficialRankingResult) -> bool:
    pub = result.first_publication_week
    closing = result.closing_eligibility_ordinal
    completed = result.completed_week
    completed_ord = completed.season_index * 61 + completed.week - 1
    if pub is None:
        if type(closing) is not int or closing != completed_ord + 1:
            return False
        return (completed.season_index, completed.week) == (49, 61)
    if closing is not None or not _is_valid_week(pub):
        return False
    return pub.season_index * 61 + pub.week - 1 > completed_ord


def _is_valid_result_identity(result: OfficialRankingResult) -> bool:
    return (
        _is_nonempty_str(result.edition_id)
        and _is_nonempty_str(result.player_id)
        and _is_nonempty_str(result.source_fingerprint)
    )


def _is_valid_result_metrics(result: OfficialRankingResult) -> bool:
    qp = result.qualification_points
    mp = result.main_points
    vw = result.validity_weeks
    if (type(qp), type(mp), type(vw)) != (int, int, int):
        return False
    if min(qp, mp) < 0 or vw < 1:
        return False
    if type(result.ranked) is not bool:
        return False
    return result.terminal_status in ("completed", "abandoned")


def _is_valid_result(result: object) -> bool:
    if type(result) is not OfficialRankingResult:
        return False
    if result.__pydantic_extra__ is not None:
        return False
    if not _is_valid_result_identity(result):
        return False
    if not _is_valid_week(result.completed_week):
        return False
    if not _is_valid_result_metrics(result):
        return False
    return _has_valid_eligibility(result)


def _is_valid_hex64(value: object) -> bool:
    return type(value) is str and _HEX64_RE.fullmatch(value) is not None


def _is_valid_row_zeros(
    zeros: object, player_id: str, scope: _RowCheckScope
) -> bool:
    if type(zeros) is not tuple:
        return False
    prev_id: str | None = None
    for zero in zeros:
        if not _is_valid_zero(zero):
            return False
        if (zero.player_id, zero.run_id, zero.branch_id) != (
            player_id,
            scope.run_id,
            scope.branch_id,
        ):
            return False
        eff_ord = zero.effective_week.season_index * 61 + zero.effective_week.week - 1
        if not 0 <= scope.week_ord - eff_ord < zero.duration_weeks:
            return False
        if prev_id is not None and zero.zero_id <= prev_id:
            return False
        prev_id = zero.zero_id
    return True


def _is_valid_row_results(
    results: object, player_id: str, week_ord: int
) -> tuple[bool, int]:
    if type(results) is not tuple:
        return False, 0
    seen_editions: set[str] = set()
    prev_key: tuple[int, int, str] | None = None
    total = 0
    for res in results:
        if not _is_valid_result(res) or res.player_id != player_id:
            return False, 0
        if res.edition_id in seen_editions:
            return False, 0
        seen_editions.add(res.edition_id)
        pub = res.first_publication_week
        if pub is None or not res.ranked:
            return False, 0
        pub_ord = pub.season_index * 61 + pub.week - 1
        if not 0 <= week_ord - pub_ord < res.validity_weeks:
            return False, 0
        pts = res.qualification_points + res.main_points
        comp_ord = res.completed_week.season_index * 61 + res.completed_week.week - 1
        sort_key = (-pts, -comp_ord, res.edition_id)
        if prev_key is not None and sort_key < prev_key:
            return False, 0
        prev_key = sort_key
        total += pts
    return True, total


def _is_valid_row(row: object, scope: _RowCheckScope) -> bool:
    if not _is_exact_model(row, OfficialRankingRow):
        return False
    if type(row.rank) is not int or row.rank < 1:
        return False
    if not _is_nonempty_str(row.player_id):
        return False
    if type(row.points) is not int or row.points < 0:
        return False
    if not _is_valid_row_zeros(row.disciplinary_zeros, row.player_id, scope):
        return False
    cap = max(0, scope.best_n - len(row.disciplinary_zeros))
    if type(row.counted_results) is not tuple or len(row.counted_results) > cap:
        return False
    ok, total = _is_valid_row_results(row.counted_results, row.player_id, scope.week_ord)
    return ok and total == row.points


def _is_valid_snapshot(snapshot: object) -> bool:
    if not _is_exact_model(snapshot, OfficialRankingSnapshot):
        return False
    if snapshot.schema_version != "official_ranking_calculation.v1":
        return False
    if not _is_nonempty_str(snapshot.run_id) or not _is_nonempty_str(snapshot.branch_id):
        return False
    if not _is_valid_week(snapshot.week) or not _is_valid_policy(snapshot.policy):
        return False
    prev_fp = snapshot.previous_fingerprint
    if prev_fp is not None and not _is_valid_hex64(prev_fp):
        return False
    if not _is_valid_hex64(snapshot.input_fingerprint):
        return False
    if type(snapshot.rows) is not tuple:
        return False
    return _are_valid_snapshot_rows(snapshot)


def _are_valid_snapshot_rows(snapshot: OfficialRankingSnapshot) -> bool:
    week_ord = snapshot.week.season_index * 61 + snapshot.week.week - 1
    scope = _RowCheckScope(
        run_id=snapshot.run_id,
        branch_id=snapshot.branch_id,
        week_ord=week_ord,
        best_n=snapshot.policy.best_n,
    )
    seen_players: set[str] = set()
    seen_zeros: set[str] = set()
    prev_points: int | None = None
    for expected_rank, row in enumerate(snapshot.rows, start=1):
        if not _is_valid_row(row, scope) or row.rank != expected_rank:
            return False
        if row.player_id in seen_players:
            return False
        seen_players.add(row.player_id)
        if prev_points is not None and prev_points < row.points:
            return False
        prev_points = row.points
        for zero in row.disciplinary_zeros:
            if zero.zero_id in seen_zeros:
                return False
            seen_zeros.add(zero.zero_id)
    return True


def _validate_previous_snapshot(
    previous: OfficialRankingSnapshot,
) -> OfficialRankingSnapshot:
    # model_copy(update=...) can bypass Pydantic validation. Never propagate
    # a malformed previous row into tie-breaking or the history hash chain.
    if _is_valid_snapshot(previous):
        return previous
    return OfficialRankingSnapshot.model_validate_json(previous.model_dump_json())


def _validate_disciplinary_zero(zero: DisciplinaryZero) -> DisciplinaryZero:
    if _is_valid_zero(zero):
        return zero
    return DisciplinaryZero.model_validate_json(zero.model_dump_json())


def _week_dict(week: RankingWeek) -> dict[str, int]:
    return {"season_index": week.season_index, "week": week.week}


def _policy_dict(policy: OfficialRankingPolicy) -> dict[str, object]:
    return {
        "best_n": policy.best_n,
        "policy_id": policy.policy_id,
        "tie_break_version": policy.tie_break_version,
    }


def _zero_dict(zero: DisciplinaryZero) -> dict[str, object]:
    return {
        "branch_id": zero.branch_id,
        "duration_weeks": zero.duration_weeks,
        "effective_week": _week_dict(zero.effective_week),
        "player_id": zero.player_id,
        "run_id": zero.run_id,
        "source_fingerprint": zero.source_fingerprint,
        "zero_id": zero.zero_id,
    }


def _player_dict(player: OfficialRankingPlayer) -> dict[str, object]:
    return {
        "player_id": player.player_id,
        "retired": player.retired,
        "tie_break_token": player.tie_break_token,
        "tour_entry_week": _week_dict(player.tour_entry_week),
    }


def _result_dict(result: OfficialRankingResult) -> dict[str, object]:
    # Keys are in strict ASCII alphabetical order, omitting None optional fields.
    cw = result.completed_week
    pub = result.first_publication_week
    closing = result.closing_eligibility_ordinal
    if closing is None and pub is not None:
        return {
            "completed_week": {"season_index": cw.season_index, "week": cw.week},
            "edition_id": result.edition_id,
            "first_publication_week": {"season_index": pub.season_index, "week": pub.week},
            "main_points": result.main_points,
            "player_id": result.player_id,
            "qualification_points": result.qualification_points,
            "ranked": result.ranked,
            "source_fingerprint": result.source_fingerprint,
            "terminal_status": result.terminal_status,
            "validity_weeks": result.validity_weeks,
        }
    data: dict[str, object] = {}
    if closing is not None:
        data["closing_eligibility_ordinal"] = closing
    data["completed_week"] = {"season_index": cw.season_index, "week": cw.week}
    data["edition_id"] = result.edition_id
    if pub is not None:
        data["first_publication_week"] = {"season_index": pub.season_index, "week": pub.week}
    data["main_points"] = result.main_points
    data["player_id"] = result.player_id
    data["qualification_points"] = result.qualification_points
    data["ranked"] = result.ranked
    data["source_fingerprint"] = result.source_fingerprint
    data["terminal_status"] = result.terminal_status
    data["validity_weeks"] = result.validity_weeks
    return data


def _row_dict(row: OfficialRankingRow) -> dict[str, object]:
    # Keys are in strict ASCII alphabetical order, omitting empty disciplinary_zeros.
    data: dict[str, object] = {
        "counted_results": [_result_dict(res) for res in row.counted_results],
    }
    if row.disciplinary_zeros:
        data = {
            "counted_results": data["counted_results"],
            "disciplinary_zeros": [_zero_dict(z) for z in row.disciplinary_zeros],
        }
    data["player_id"] = row.player_id
    data["points"] = row.points
    data["rank"] = row.rank
    return data


def _is_snapshot_serializable(snapshot: OfficialRankingSnapshot) -> bool:
    if not _is_exact_model(snapshot.week, RankingWeek):
        return False
    if not _is_exact_model(snapshot.policy, OfficialRankingPolicy):
        return False
    for row in snapshot.rows:
        if not _is_exact_model(row, OfficialRankingRow):
            return False
        if not all(_is_exact_model(z, DisciplinaryZero) for z in row.disciplinary_zeros):
            return False
        if not all(_is_exact_model(r, OfficialRankingResult) for r in row.counted_results):
            return False
    return True


def _snapshot_dict(snapshot: OfficialRankingSnapshot) -> dict[str, object]:
    # Keys are in strict ASCII alphabetical order to match sort_keys=True.
    return {
        "branch_id": snapshot.branch_id,
        "input_fingerprint": snapshot.input_fingerprint,
        "policy": _policy_dict(snapshot.policy),
        "previous_fingerprint": snapshot.previous_fingerprint,
        "rows": [_row_dict(row) for row in snapshot.rows],
        "run_id": snapshot.run_id,
        "schema_version": snapshot.schema_version,
        "week": _week_dict(snapshot.week),
    }


def load_official_ranking_snapshot(
    payload: str,
    *,
    expected_fingerprint: str,
    run_id: str,
    branch_id: str,
    week: RankingWeek,
) -> OfficialRankingSnapshot:
    """Validate stored bytes against independently supplied identity and hash.

    Does not rerun ranking, resolve source provenance or authorize publication.
    The expected hash must come from trusted revision/storage metadata, not be
    recalculated from the same untrusted payload by the caller.
    """
    snapshot = OfficialRankingSnapshot.model_validate_json(payload)
    if (snapshot.run_id, snapshot.branch_id, snapshot.week) != (
        run_id,
        branch_id,
        week,
    ):
        raise ValueError("Stored ranking scope or week does not match request")
    if snapshot.fingerprint != expected_fingerprint:
        raise ValueError("Stored ranking fingerprint mismatch")
    return snapshot


def ranking_order_key(player, counted, previous_ranks, best_n):
    """Shared canonical ordering for calculation and historical explanations."""
    point_profile = tuple(-r.points for r in counted)
    point_profile += (0,) * (best_n - len(counted))
    age_profile = tuple(-r.completed_week.ordinal for r in counted)
    age_profile += (1,) * (best_n - len(counted))
    points = sum(r.points for r in counted)
    if points == 0:
        age_profile = ()
    return (
        -points, point_profile, age_profile,
        previous_ranks.get(player.player_id, float("inf")), player.tie_break_token,
    )


def _group_active_zeros(
    zeros: tuple[DisciplinaryZero, ...], week_ord: int
) -> dict[str, tuple[DisciplinaryZero, ...]]:
    grouped: dict[str, list[DisciplinaryZero]] = {}
    for zero in zeros:
        eff_ord = zero.effective_week.season_index * 61 + zero.effective_week.week - 1
        if 0 <= week_ord - eff_ord < zero.duration_weeks:
            grouped.setdefault(zero.player_id, []).append(zero)
    return {
        pid: tuple(sorted(items, key=lambda z: z.zero_id))
        for pid, items in grouped.items()
    }


def _fast_inputs_valid(
    run_id: str,
    branch_id: str,
    week: RankingWeek,
    policy: OfficialRankingPolicy,
) -> bool:
    if not _is_nonempty_str(run_id) or not _is_nonempty_str(branch_id):
        return False
    return _is_valid_week(week) and _is_valid_policy(policy)


def _compute_input_fingerprint(
    players: tuple[OfficialRankingPlayer, ...],
    results: tuple[OfficialRankingResult, ...],
    zeros: tuple[DisciplinaryZero, ...],
    all_exact: bool,
) -> str:
    sorted_players = sorted(players, key=lambda p: p.player_id)
    sorted_results = sorted(results, key=lambda r: (r.edition_id, r.player_id))
    if all_exact:
        payload: dict[str, object] = {}
        if zeros:
            payload["disciplinary_zeros"] = [
                _zero_dict(z) for z in sorted(zeros, key=lambda z: z.zero_id)
            ]
        payload["players"] = [_player_dict(p) for p in sorted_players]
        payload["results"] = [_result_dict(r) for r in sorted_results]
        return _sorted_fingerprint(payload)
    fallback: dict[str, object] = {
        "players": [p.model_dump(mode="json") for p in sorted_players],
        "results": [r.model_dump(mode="json") for r in sorted_results],
    }
    if zeros:
        fallback["disciplinary_zeros"] = [
            z.model_dump(mode="json") for z in sorted(zeros, key=lambda z: z.zero_id)
        ]
    return _fingerprint(fallback)


def _build_ranking_rows(
    candidates: list[tuple[tuple, str, int, tuple[OfficialRankingResult, ...]]],
    active_zeros: dict[str, tuple[DisciplinaryZero, ...]],
    use_fast_construct: bool,
) -> tuple[OfficialRankingRow, ...]:
    if use_fast_construct:
        return tuple(
            OfficialRankingRow.model_construct(
                _fields_set=set(_ROW_FIELDS_SET),
                rank=i,
                player_id=pid,
                points=points,
                counted_results=counted,
                disciplinary_zeros=active_zeros.get(pid, ()),
            )
            for i, (_, pid, points, counted) in enumerate(candidates, start=1)
        )
    return tuple(
        OfficialRankingRow(
            rank=i,
            player_id=pid,
            points=points,
            counted_results=counted,
            disciplinary_zeros=active_zeros.get(pid, ()),
        )
        for i, (_, pid, points, counted) in enumerate(candidates, start=1)
    )


def _result_sort_item(result: OfficialRankingResult) -> tuple[int, int, str, OfficialRankingResult]:
    pts = result.qualification_points + result.main_points
    comp_ord = result.completed_week.season_index * 61 + result.completed_week.week - 1
    return (-pts, -comp_ord, result.edition_id, result)


def _candidate_order_key(
    player: OfficialRankingPlayer,
    ranked_items: list[tuple[int, int, str, OfficialRankingResult]],
    previous_ranks: dict[str, int],
    best_n: int,
) -> tuple[int, tuple[int, ...], tuple[int, ...], float | int, str]:
    pad = best_n - len(ranked_items)
    point_profile = tuple(item[0] for item in ranked_items) + (0,) * pad
    points = -sum(item[0] for item in ranked_items)
    if points == 0:
        age_profile: tuple[int, ...] = ()
    else:
        age_profile = tuple(item[1] for item in ranked_items) + (1,) * pad
    return (
        -points,
        point_profile,
        age_profile,
        previous_ranks.get(player.player_id, float("inf")),
        player.tie_break_token,
    )


def _validate_ranking_inputs(
    players: tuple[OfficialRankingPlayer, ...],
    results: tuple[OfficialRankingResult, ...],
) -> set[str]:
    player_ids = [p.player_id for p in players]
    known_players = set(player_ids)
    if len(known_players) != len(player_ids):
        raise ValueError("Duplicate player identity")
    tokens = [p.tie_break_token for p in players]
    if len(set(tokens)) != len(tokens):
        raise ValueError("Ranking tie-break tokens must be unique")
    result_keys = [(r.edition_id, r.player_id) for r in results]
    if len(set(result_keys)) != len(result_keys):
        raise ValueError("One resolved result per Edition/player is required")
    if any(r.player_id not in known_players for r in results):
        raise ValueError("Result references an unknown player")
    if any(r.first_publication_week is None for r in results):
        raise ValueError(
            "Official Ranking cannot consume Closing-only tournament results"
        )
    return known_players


def _validate_scoped_zeros(
    disciplinary_zeros: tuple[DisciplinaryZero, ...],
    scope: tuple[str, str],
    known_players: set[str],
) -> tuple[DisciplinaryZero, ...]:
    zeros = tuple(_validate_disciplinary_zero(z) for z in disciplinary_zeros)
    if len({z.zero_id for z in zeros}) != len(zeros):
        raise ValueError("Duplicate disciplinary zero identity")
    for zero in zeros:
        if (zero.run_id, zero.branch_id) != scope or zero.player_id not in known_players:
            raise ValueError("Disciplinary zero has unknown player or mismatched scope")
    return zeros


def _index_eligible_results(
    players: tuple[OfficialRankingPlayer, ...],
    results: tuple[OfficialRankingResult, ...],
    week_ord: int,
) -> tuple[dict[str, list[tuple[int, int, str, OfficialRankingResult]]], bool]:
    by_player: dict[str, list[tuple[int, int, str, OfficialRankingResult]]] = {
        p.player_id: [] for p in players
    }
    results_exact = True
    for result in results:
        if not _is_valid_result(result):
            results_exact = False
        pub = result.first_publication_week
        pub_ord = pub.season_index * 61 + pub.week - 1
        age = week_ord - pub_ord
        if result.ranked and 0 <= age < result.validity_weeks:
            by_player[result.player_id].append(_result_sort_item(result))
    return by_player, results_exact


@dataclass(frozen=True)
class _CandidateContext:
    week_ord: int
    best_n: int
    previous_ranks: dict[str, int]
    active_zeros: dict[str, tuple[DisciplinaryZero, ...]]


def _rank_candidates(
    players: tuple[OfficialRankingPlayer, ...],
    by_player: dict[str, list[tuple[int, int, str, OfficialRankingResult]]],
    ctx: _CandidateContext,
) -> tuple[list[tuple[tuple, str, int, tuple[OfficialRankingResult, ...]]], bool]:
    candidates = []
    players_exact = True
    for player in players:
        if not _is_valid_player(player):
            players_exact = False
        entry_ord = player.tour_entry_week.season_index * 61 + player.tour_entry_week.week - 1
        # A new Tour entrant becomes classified only in the next week's snapshot.
        if player.retired or entry_ord >= ctx.week_ord:
            continue
        items = by_player[player.player_id]
        items.sort(key=lambda item: item[:3])
        cap = max(0, ctx.best_n - len(ctx.active_zeros.get(player.player_id, ())))
        kept = items[:cap]
        counted = tuple(item[3] for item in kept)
        points = -sum(item[0] for item in kept)
        key = _candidate_order_key(player, kept, ctx.previous_ranks, ctx.best_n)
        candidates.append((key, player.player_id, points, counted))
    candidates.sort(key=lambda item: item[0])
    return candidates, players_exact


def _assemble_snapshot(
    header: tuple[str, str, RankingWeek, OfficialRankingPolicy],
    fingerprints: tuple[str | None, str],
    rows: tuple[OfficialRankingRow, ...],
    use_fast: bool,
) -> OfficialRankingSnapshot:
    run_id, branch_id, week, policy = header
    prev_fp, input_fp = fingerprints
    if use_fast:
        return OfficialRankingSnapshot.model_construct(
            _fields_set=set(_SNAPSHOT_FIELDS_SET),
            schema_version="official_ranking_calculation.v1",
            run_id=run_id,
            branch_id=branch_id,
            week=week,
            policy=policy,
            previous_fingerprint=prev_fp,
            input_fingerprint=input_fp,
            rows=rows,
        )
    return OfficialRankingSnapshot(
        run_id=run_id,
        branch_id=branch_id,
        week=week,
        policy=policy,
        previous_fingerprint=prev_fp,
        input_fingerprint=input_fp,
        rows=rows,
    )


def _check_previous_scope(
    previous: OfficialRankingSnapshot | None,
    run_id: str,
    branch_id: str,
    week: RankingWeek,
) -> OfficialRankingSnapshot | None:
    if previous is None:
        return None
    previous = _validate_previous_snapshot(previous)
    matches_scope = (previous.run_id, previous.branch_id) == (run_id, branch_id)
    if not matches_scope or previous.week.ordinal + 1 != week.ordinal:
        raise ValueError(
            "Previous snapshot must be the preceding week in the same Run/Branch"
        )
    return previous


def calculate_official_ranking(
    *,
    run_id: str,
    branch_id: str,
    week: RankingWeek,
    policy: OfficialRankingPolicy,
    players: tuple[OfficialRankingPlayer, ...],
    results: tuple[OfficialRankingResult, ...],
    previous: OfficialRankingSnapshot | None = None,
    disciplinary_zeros: tuple[DisciplinaryZero, ...] = (),
) -> OfficialRankingSnapshot:
    """Calculate an immutable candidate; caller validates/commits the transition.

    Previous must be the immediately preceding week in the same scope. A missing
    previous is for explicit bootstrap only, not permission to skip publication.
    Tokens must already be persisted and unique; calculation draws no randomness.
    Resolved mandatory zeros are supported; point deductions and Season Closing Ranking are not.
    """
    previous = _check_previous_scope(previous, run_id, branch_id, week)
    known_players = _validate_ranking_inputs(players, results)
    zeros = _validate_scoped_zeros(disciplinary_zeros, (run_id, branch_id), known_players)
    week_ord = week.season_index * 61 + week.week - 1
    active_zeros = _group_active_zeros(zeros, week_ord)
    previous_ranks = (
        {row.player_id: row.rank for row in previous.rows} if previous else {}
    )
    by_player, results_exact = _index_eligible_results(players, results, week_ord)
    ctx = _CandidateContext(week_ord, policy.best_n, previous_ranks, active_zeros)
    candidates, players_exact = _rank_candidates(players, by_player, ctx)
    all_exact = results_exact and players_exact
    prev_fp = previous.fingerprint if previous else None
    input_fp = _compute_input_fingerprint(players, results, zeros, all_exact)
    use_fast = _fast_inputs_valid(run_id, branch_id, week, policy) and all_exact
    rows = _build_ranking_rows(candidates, active_zeros, use_fast)
    return _assemble_snapshot(
        (run_id, branch_id, week, policy), (prev_fp, input_fp), rows, use_fast
    )
