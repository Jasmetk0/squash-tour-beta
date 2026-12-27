"""Validated Tour wire contracts without the persistence service."""

from typing import Literal

from pydantic import Field

from beta_engine.domain.rankings.official import FrozenInput


class CalendarTourCommand(FrozenInput):
    action: Literal[
        "initialize",
        "create-edition",
        "adopt-saved-draw",
        "resolve-live-entry",
        "submit",
        "approve",
        "draw",
        "play",
        "next-slot",
        "next-match",
        "resolve-group-tie",
        "withdraw-group",
        "confirm-result",
        "policy",
        "transition",
        "season-transition",
    ]
    command_id: str = Field(min_length=1, max_length=100)
    expected_saved_head: str = Field(min_length=1)
    expected_checkpoint_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_tour_fingerprint: str | None = None
    edition_id: str | None = None
    seed: int = 1
    operator_label: str = Field(min_length=1, max_length=160)
    audit_reason: str = Field(min_length=1, max_length=1000)
    data: dict = Field(default_factory=dict)


class CalendarTourCommit(FrozenInput):
    command: CalendarTourCommand
    expected_preview_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    explicit_confirmation: Literal[True]

    def matches_request(self, stored: dict) -> bool:
        """Compare a validated retry with a stored JSON request, including numeric types."""
        from beta_engine.domain.canonical_records import canonical_bytes

        # Python considers True, 1 and 1.0 equal inside untyped command.data.
        # Canonical encoding keeps them distinct without depending on key order.
        return canonical_bytes(stored) == canonical_bytes(self.model_dump(mode="json"))
