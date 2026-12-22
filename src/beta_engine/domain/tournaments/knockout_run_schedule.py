"""Explicit cross-week knockout chronology on a Run-owned calendar.

This plans rounds and canonical match identities, never players, outcomes,
Entry eligibility or civil-day/rest calibration. Legacy same-week schemas stay.
"""
import json
from typing import Literal

from pydantic import Field, model_validator

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.canonical_knockout_topology import project_canonical_draw_nodes


class KnockoutRoundPosition(FrozenInput):
    week: RunWeekPosition
    slot: int = Field(ge=1, strict=True)

    @property
    def chronological_key(self):
        return self.week.ordinal, self.slot


class KnockoutRunSchedule(FrozenInput):
    schema_version: Literal['knockout_run_round_schedule.v1'] = 'knockout_run_round_schedule.v1'
    calendar: RunCalendar
    qualification: tuple[KnockoutRoundPosition, ...] = ()
    main: tuple[KnockoutRoundPosition, ...] = Field(min_length=1)

    @classmethod
    def on_one_week(cls, *, week, qualification, main):
        """Read an old explicit same-week schedule without changing its bytes."""
        return cls(calendar=week.calendar,
                   qualification=tuple(KnockoutRoundPosition(week=week,slot=s) for s in qualification),
                   main=tuple(KnockoutRoundPosition(week=week,slot=s) for s in main))

    @model_validator(mode='after')
    def validate_chronology(self):
        rounds = (*self.qualification, *self.main)
        if any(r.week.calendar != self.calendar for r in rounds):
            raise ValueError('Every knockout round must use the exact Run calendar')
        if len({r.week.season_index for r in rounds}) != 1:
            raise ValueError('A knockout tournament cannot cross the Run season boundary')
        keys = tuple(r.chronological_key for r in rounds)
        if keys != tuple(sorted(set(keys))):
            raise ValueError('Q/Main rounds must be unique and strictly chronological')
        return self

    def validate_capacities(self, *, main_capacity: int, qualification_capacities: tuple[int, ...]):
        def rounds(capacity):
            if type(capacity) is not int or capacity < 2 or capacity > 128 or capacity & (capacity-1):
                raise ValueError('Round schedule requires a power-of-two bracket capacity in 2..128')
            return capacity.bit_length()-1
        if len(self.main) != rounds(main_capacity):
            raise ValueError('Schedule must cover every physical Main round')
        if qualification_capacities:
            if any(len(self.qualification) != rounds(c) for c in qualification_capacities):
                raise ValueError('Schedule must cover every physical Qualification round')
        elif self.qualification:
            raise ValueError('Qualification rounds require Qualification brackets')

    def validate_runtime_calendar(self, calendar: RunCalendar):
        """Keep this frozen schedule; only the consuming Run horizon may grow."""
        if calendar == self.calendar:
            return
        try:
            extended = self.calendar.extend_to(calendar.season_count)
        except ValueError as error:
            raise ValueError('Knockout runtime calendar may only extend the frozen source horizon') from error
        if calendar != extended:
            raise ValueError('Knockout runtime calendar may only extend the frozen source horizon')

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode='json'))


def _scheduled_nodes(*, draw, schedule: KnockoutRunSchedule):
    """Common verified executable nodes and the original typed round positions."""
    schedule.validate_capacities(
        main_capacity=draw.main.bracket_size,
        qualification_capacities=tuple(b.bracket_size for b in draw.qualification_brackets),
    )
    topology = project_canonical_draw_nodes(draw=draw)
    executable = {p.group_id for p in topology.plans}
    nodes = []
    for bracket in (*draw.qualification_brackets, draw.main):
        rounds = schedule.qualification if bracket.draw_type == 'qualification' else schedule.main
        for node in bracket.nodes:
            if node.node_id in executable:
                nodes.append((node.node_id, bracket.draw_type, node.round_number,
                              rounds[node.round_number-1]))
    return topology, nodes


def knockout_run_match_positions(*, draw, schedule: KnockoutRunSchedule):
    """Private runtime view: exactly the positions of executable canonical nodes.

    All capacity, canonical topology and BYE checks are shared with the public
    schedule. Validate a fresh JSON-decoded copy of each used round, just as
    the old consumer did per node. The round, its week and RunCalendar are
    frozen scalar records; siblings in one round share only this detached
    immutable value, never the source object. No proof survives this call.
    """
    _, nodes = _scheduled_nodes(draw=draw, schedule=schedule)
    # The public wire view sorts by these same explicit calendar fields.
    nodes.sort(key=lambda row: (row[3].week.season_index, row[3].week.week,
                               row[3].slot, row[0]))
    rounds = {}
    positions = {}
    for match_id, _, _, position in nodes:
        key = id(position)
        if key not in rounds:
            # Preserve strict JSON round-trip validation, even for model_copy
            # or model_construct inputs that bypassed the original validators.
            rounds[key] = KnockoutRoundPosition.model_validate_json(
                json.dumps(position.model_dump(mode='json'))
            )
        positions[match_id] = rounds[key]
    return positions


def plan_knockout_run_matches(*, draw, schedule: KnockoutRunSchedule):
    """Use canonical feeder identities; exclude BYEs from executable matches."""
    topology, nodes = _scheduled_nodes(draw=draw, schedule=schedule)
    rows = [
        {'match_id': mid, 'draw_type': phase, 'round_number': number,
         'position': position.model_dump(mode='json')}
        for mid, phase, number, position in nodes
    ]
    rows.sort(key=lambda r: (r['position']['week']['season_index'], r['position']['week']['week'],
                             r['position']['slot'], r['match_id']))
    payload = {'schema_version': 'knockout_run_match_schedule.v1',
               'draw_fingerprint': draw.fingerprint, 'schedule_fingerprint': schedule.fingerprint,
               'matches': rows, 'bye_match_ids': list(topology.bye_match_ids),
               'sporting_execution_ready': False}
    return {**payload, 'fingerprint': canonical_hash(payload)}
