"""EXPERIMENT — DO NOT MERGE. Read the Official publications of one L5 Saved HEAD.

This path is separate from L5Runtime.ranking_at, which can read Working state.
The caller pins a revision it has already opened. We authenticate only the
requested paths, never replace full replay or repair/sign historical data.
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterable
from dataclasses import dataclass

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.calendar_official import CalendarOfficialRankingSnapshot
from beta_engine.domain.tournaments.calendar_tour import CalendarTourTransition
from beta_engine.domain.tournaments.ranking_snapshot_authority import TournamentRankingSnapshotAuthority
from beta_engine.experiment_gen2 import k27, season_archive
from beta_engine.experiment_gen2.l2 import TOUR_KEY
from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store, digest_text
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text
from beta_engine.experiment_gen2.runtime_l5 import CLOSING_POLICY, FP_DOMAIN, L5Runtime, acc_fold


class _Sequence:
    """Locate a digest by position without reading every closed payload.

    Page sizes may have changed between processes. Segments may cover more
    than one week, e.g. after the last open Edition no longer pins the window.
    The persisted starts, not a division by PAGE, determine both searches.
    Only metadata is memoized, within this one SQLite read transaction.
    """

    def __init__(self, reader, name, summary, manifest):
        self.reader = reader
        self.seq = ClosedSeq(name, **summary["closed"][name])
        self.part = part = manifest["seqs"][name]
        self.pages = {}
        self.segments = {}
        if (
            type(self.seq.base) is not int or self.seq.base < 0
            or self.seq.base != part["base"] or self.seq.root != part["closed_root"]
            or part["count"] != self.seq.base + len(part["window"])
            or acc_fold(part["closed_acc"], part["window"]) != part["acc"]
        ):
            raise G2IntegrityError(f"{name} window and Saved summary disagree")

    def _page(self, index):
        if index == len(self.seq.pages):
            return self.seq.tail
        if index not in self.pages:
            page = self.reader.get_json(self.seq.pages[index])
            if (page.get("kind") != "g2.l5.page.v1" or page.get("seq") != self.seq.name
                    or not page.get("segments")):
                raise G2IntegrityError("Invalid closed ranking history page")
            self.pages[index] = page["segments"]
        return self.pages[index]

    def _segment(self, digest):
        if digest not in self.segments:
            segment = self.reader.get_json(digest)
            self.seq._check_segment(segment)
            start = segment["start"]
            if (type(start) is not int or start < 0 or not segment["elements"]
                    or start + len(segment["elements"]) > self.seq.base):
                raise G2IntegrityError("Invalid closed ranking history segment")
            self.segments[digest] = segment
        return self.segments[digest]

    def _start(self, digest):
        return self._segment(digest)["start"]

    def digest(self, index):
        if type(index) is not int or not 0 <= index < self.part["count"]:
            raise G2IntegrityError("Position outside the Saved sequence")
        if index >= self.seq.base:
            return self.part["window"][index - self.seq.base]
        count = len(self.seq.pages) + bool(self.seq.tail)
        page = bisect_right(range(count), index, key=lambda i: self._start(self._page(i)[0])) - 1
        if page < 0:
            raise G2IntegrityError("Missing closed ranking history page")
        segments = self._page(page)
        pos = bisect_right(segments, index, key=self._start) - 1
        if pos < 0:
            raise G2IntegrityError("Missing closed ranking history segment")
        segment = self._segment(segments[pos])
        offset = index - segment["start"]
        if not 0 <= offset < len(segment["elements"]):
            raise G2IntegrityError("Gap in closed ranking history")
        return segment["elements"][offset]


@dataclass(frozen=True)
class SavedRankingSource:
    """Optimistic identity of the Saved branch, including its sporting owner."""

    run_id: str
    pointer_id: str
    branch_id: str
    revision_id: str
    root: str

    @classmethod
    def capture(cls, rt: L5Runtime) -> SavedRankingSource:
        return cls(rt.run_id, rt.pointer_id, rt.branch_id, rt.head_id, rt.head_root)

    def read(self, store: L5Store, *ordinals: int) -> tuple[CalendarOfficialRankingSnapshot, ...]:
        """One consistent Saved view, in request order. No draft or future fallback."""
        if not ordinals or any(type(n) is not int or n < 0 for n in ordinals):
            raise ValueError("Expected one or more nonnegative Run week ordinals")
        if store.run_id != self.run_id:
            raise G2IntegrityError("Ranking store belongs to another Run")
        store.assert_same_file()
        reader = store.fresh_reader()
        try:
            reader.db.execute("BEGIN")
            if reader.branch_head(self.run_id, self.pointer_id) != (self.revision_id, self.root):
                raise G2ConflictError("Saved ranking HEAD moved. Reopen and review the new revision")
            header = reader.read_header(self.run_id, self.revision_id, self.root)
            if (header["branch_id"], header["sporting_branch_id"]) != (self.pointer_id, self.branch_id):
                raise G2IntegrityError("Ranking revision has a foreign Branch")
            history = _History(reader, header)
            if any(not history.first <= n <= history.last for n in ordinals):
                raise ValueError("No Saved Official publication for this Run week")
            result = {n: history.snapshot(n) for n in dict.fromkeys(ordinals)}
            reader.assert_same_file()
            return tuple(result[n] for n in ordinals)
        finally:
            reader.close()

    def for_entries(self, store: L5Store, deadlines: Iterable[tuple[str, RunWeekPosition]]
                    ) -> dict[str, CalendarOfficialRankingSnapshot]:
        """Resolve event IDs to their explicitly scheduled Official publications.

        Multiple events can share a date. An unavailable or foreign date
        rejects the whole batch. No closest-week or most-recent substitution.
        """
        by_event = {}
        for event_id, week in deadlines:
            if not isinstance(event_id, str) or not event_id.strip() or event_id in by_event:
                raise ValueError("Expected distinct nonempty event IDs")
            if not isinstance(week, RunWeekPosition):
                raise ValueError("Entry requires a specific in-Run publication week")
            by_event[event_id] = week
        rows = self.read(store, *(week.ordinal for week in by_event.values()))
        for week, snapshot in zip(by_event.values(), rows, strict=True):
            if snapshot.run_calendar != week.calendar.to_metadata():
                raise ValueError("Entry publication belongs to another calendar")
        return dict(zip(by_event, rows, strict=True))

    def verify_entry(self, store: L5Store, binding: TournamentRankingSnapshotAuthority,
                     *, event_id: str, ranking_week: RunWeekPosition) -> CalendarOfficialRankingSnapshot:
        """The caller supplies the event and effective publication from its locked entry process.

        Verifies only the Official publication. This does not authorize an
        announcement, application, field or draw, or infer the deadline.
        """
        if (not isinstance(ranking_week, RunWeekPosition)
                or binding.schema_version != "tournament_ranking_snapshot_authority.v2"
                or (binding.run_id, binding.branch_id, binding.event_id) != (self.run_id, self.branch_id, event_id)
                or binding.ranking_week != ranking_week):
            raise ValueError("Entry binding has the wrong event, Branch or publication week")
        snapshot = self.for_entries(store, [(event_id, ranking_week)])[event_id]
        if snapshot != binding.ranking_snapshot:
            raise ValueError("Entry ranking differs from its Saved Official publication")
        return snapshot


class _History:
    def __init__(self, reader, header):
        self.reader = reader
        self.owner = (header["run_id"], header["sporting_branch_id"])
        summary = reader.get_json(header["summary"])
        policy = k27.POLICY if "k27" in summary else CLOSING_POLICY
        if summary["kind"] != season_archive.summary_kind(summary) or summary["closing_policy"] != policy:
            raise G2IntegrityError("Unknown Saved history format")
        if summary["facts"].get("root_prefix_verified") is not True:
            raise G2IntegrityError("Ranking migration prefix was not verified")
        self.tour = tour = reader.get_json(header["components"][TOUR_KEY])
        frame = tour["frame"]
        if (tour["kind"] != FP_DOMAIN["tour"] or frame["schema_version"] != "calendar_tour_authority.v5"
                or (frame["run_id"], frame["branch_id"]) != self.owner
                or digest_text(u_text(L5Runtime._logical(tour))) != header["tour_fingerprint"]
                or frame["checkpoint_fingerprint"] != header["checkpoint_fingerprint"]):
            raise G2IntegrityError("Saved ranking history differs from the Tour revision")
        week = RunWeekPosition.model_validate_json(u_text(frame["week"]))
        self.clock = week.calendar
        self.first = summary["facts"]["initial_ranking_ordinal"]
        self.last = week.ordinal
        self.rankings = _Sequence(reader, "tour.rankings", summary, tour)
        self.transitions = _Sequence(reader, "tour.transitions", summary, tour)
        if (type(self.first) is not int or not 0 <= self.first <= self.last
                or self.rankings.part["count"] != self.last - self.first + 1
                or self.transitions.part["count"] != self.last - self.first
                or self.rankings.seq.base != self.transitions.seq.base):
            raise G2IntegrityError("Saved ranking dates do not cover the Tour")
        self.links = {}

    def _ranking(self, index):
        text = self.reader.get_blob(self.rankings.digest(index))
        row = CalendarOfficialRankingSnapshot.model_validate_json(text)
        clock = RunCalendar.from_metadata(row.run_calendar)
        if ((row.run_id, row.branch_id) != self.owner
                or (clock.weeks_per_year, clock.season_start_year_week, clock.start_year)
                != (self.clock.weeks_per_year, self.clock.season_start_year_week, self.clock.start_year)
                or clock.season_count > self.clock.season_count
                or clock.ordinal(row.week.season_index, row.week.week) != self.first + index):
            raise G2IntegrityError("Saved publication has a foreign owner, calendar or date")
        if index == 0 and (row.rows or row.previous_fingerprint is not None):
            raise G2IntegrityError("Invalid initial Official publication")
        return row

    def _transition(self, index):
        if index not in self.links:
            text = self.reader.get_blob(self.transitions.digest(index - 1))
            transition = CalendarTourTransition.model_validate_json(text)
            before, after = transition.completed_week, transition.target_week
            clock = after.calendar
            kind = "season_transition_completed" if after.week == 1 else "week_transition_completed"
            if (before.calendar != clock or before.ordinal + 1 != after.ordinal
                    or after.ordinal != self.first + index or transition.public_event.get("kind") != kind
                    or (clock.weeks_per_year, clock.season_start_year_week, clock.start_year)
                    != (self.clock.weeks_per_year, self.clock.season_start_year_week, self.clock.start_year)
                    or clock.season_count > self.clock.season_count):
                raise G2IntegrityError("Saved ranking has no matching Week or Season Transition")
            self.links[index] = (clock, transition.ranking_fingerprint)
        return self.links[index]

    def snapshot(self, ordinal):
        index = ordinal - self.first
        row = self._ranking(index)
        if index:
            clock, fingerprint = self._transition(index)
            # The preceding Transition commits to the previous publication.
            # Only the initial publication has no incoming Transition.
            previous = self._transition(index - 1)[1] if index > 1 else self._ranking(0).fingerprint
            if (row.run_calendar != clock.to_metadata() or row.fingerprint != fingerprint
                    or row.previous_fingerprint != previous):
                raise G2IntegrityError("Saved Official publication lineage mismatch")
        return row
