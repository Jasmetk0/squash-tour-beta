"""Per-scenario Entry outcomes entailed by public application lists alone.

The shared cutoff admits Main-window applicants to the direct Main seats, then
ranks remaining Main and all Qualification applications for the Q seats. An
Official rank is observable; neither the actual order nor relative position
among NR applicants is assumed. These are not field authority or probabilities.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal

Window = Literal["main", "qualification"]
PublishedApplication = tuple[str, Window, Literal["confirmed", "provisional"]]
Admission = Literal["main", "qualification", "not_admitted"]


def _window(value):
    if value not in ("main", "qualification"):
        raise ValueError("Invalid public Entry window")
    return value


def _identity(value):
    if not isinstance(value, str) or not value:
        raise ValueError("Invalid public player identity")
    return value


@dataclass(frozen=True)
class PublicEntryCut:
    """Immutable public sufficient statistics; build once, query each applicant.

    The caller authenticates the public ranking/list/capacities for the
    scenario before projection. Only printed unique ranks, announced places,
    and applicant identity/window/status can cross this interface.
    """

    _direct_main_slots: int
    _qualification_slots: int
    _ranks: Mapping[str, int]
    _windows: Mapping[str, Window]
    _nr_main_count: int
    _nr_q_count: int
    _nr_main_slots: int
    _nr_q_slots: int
    _main_cut: int | None
    _q_cut: int | None

    @classmethod
    def build(
        cls, *, direct_main_slots: int, qualification_slots: int, official_ranks: Mapping[str, int],
        applications: Iterable[PublishedApplication],
    ) -> "PublicEntryCut":
        if any(type(size) is not int or size < 0 for size in (direct_main_slots, qualification_slots)):
            raise ValueError("Public Entry capacities must be non-negative integers")
        ranks = dict(official_ranks)
        for player, rank in ranks.items():
            _identity(player)
            if type(rank) is not int or rank < 1:
                raise ValueError("Official ranks must be positive integers")
        if len(set(ranks.values())) != len(ranks):
            raise ValueError("Official ranks must be unique")

        windows = {}
        nr_main_count = nr_q_count = 0
        main_ranks, q_ranks = [], []
        for player, window, status in applications:
            _identity(player)
            _window(window)
            if status not in ("confirmed", "provisional") or player in windows:
                raise ValueError("Public lists require one confirmed/provisional application per player")
            windows[player] = window
            rank = ranks.get(player)
            if window == "main":
                if rank is None:
                    nr_main_count += 1
                else:
                    main_ranks.append(rank)
            elif rank is None:
                nr_q_count += 1
            else:
                q_ranks.append(rank)

        main_ranks.sort()
        remaining_main = main_ranks[direct_main_slots:]
        q_ranks = sorted((*remaining_main, *q_ranks))
        main_cut = (main_ranks[direct_main_slots - 1]
                    if 0 < direct_main_slots <= len(main_ranks) else None)
        q_cut = (q_ranks[qualification_slots - 1] if 0 < qualification_slots <= len(q_ranks) else None)
        return cls(
            direct_main_slots, qualification_slots, MappingProxyType(ranks), MappingProxyType(windows),
            nr_main_count, nr_q_count, max(0, direct_main_slots - len(main_ranks)),
            max(0, qualification_slots - len(q_ranks)), main_cut, q_cut,
        )

    def outcome(self, player_id: str, window: Window) -> Admission | None:
        """Return a guaranteed outcome, or None if different orders yield different results."""
        _identity(player_id)
        proposed = _window(window)
        existing = player_id in self._windows
        actual = self._windows[player_id] if existing else proposed
        rank = self._ranks.get(player_id)
        if rank is not None:
            if (actual == "main" and self._direct_main_slots > 0
                    and (self._main_cut is None or rank <= self._main_cut)):
                return "main"
            # Main selection cannot move when a ranked applicant misses Main,
            # or when the applicant was already in Q's entry window.
            if self._qualification_slots > 0 and (self._q_cut is None or rank <= self._q_cut):
                return "qualification"
            return "not_admitted"

        nr_main = self._nr_main_count + (not existing and actual == "main")
        nr_q = self._nr_q_count + (not existing and actual == "qualification")
        if actual == "main" and self._nr_main_slots:
            # There is at least one ordering where this applicant takes Main.
            # If not enough seats for all Main NR, another ordering misses it.
            return "main" if nr_main <= self._nr_main_slots else None
        if not self._nr_q_slots:
            return "not_admitted"
        # Anyone in the NR Q pool can be first (or last). Which NR Main
        # players previously filled Main is irrelevant to its cardinality.
        q_pool = max(0, nr_main - self._nr_main_slots) + nr_q
        return "qualification" if q_pool <= self._nr_q_slots else None
