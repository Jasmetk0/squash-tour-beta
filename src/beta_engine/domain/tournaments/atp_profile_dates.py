"""ATP source dates shared by group and knockout profiles."""
from datetime import date


def atp_profile_season_year(start: date, end: date) -> int:
    """A December opener belongs to the ATP season in which it finishes."""
    if start.year != end.year:
        # Only admit rollover windows supported by the Earth week mapper.
        days = (end - start).days + 1
        if not 5 <= days <= 14 or end.isocalendar().year != end.year:
            raise ValueError("Invalid ATP profile season rollover")
    return end.year
