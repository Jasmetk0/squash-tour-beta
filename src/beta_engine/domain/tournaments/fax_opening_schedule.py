"""Round-slot policy for the reviewed FAX opening draws."""

from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalRoundSchedule,
)


def opening_schedule(source):
    rounds = source.draw.qualification_brackets[0].bracket_size.bit_length() - 1
    return NativeCanonicalRoundSchedule(
        qualification=tuple(range(1, rounds + 1)), main=(4, 5, 6, 7, 8)
    )
