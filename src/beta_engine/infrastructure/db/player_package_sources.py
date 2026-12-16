"""Player-owned global sources and staging; deliberately separate from Run state.

Call initialize_player_package_source_schema once during application bootstrap.
Preview/read operations never create schema or write rows. Version and receipt
tables are append-only through the application service.
"""

from __future__ import annotations

from sqlalchemy import CheckConstraint, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class PlayerPackageSourceBase(DeclarativeBase):
    """Metadata for global Player authoring, outside any Run/Branch namespace."""


class PlayerPackageStageModel(PlayerPackageSourceBase):
    __tablename__ = "player_package_stages"
    __table_args__ = (
        CheckConstraint("revision >= 1", name="ck_player_package_stage_revision"),
    )
    stage_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)


class PlayerPackageStageRevisionModel(PlayerPackageSourceBase):
    __tablename__ = "player_package_stage_revisions"
    __table_args__ = (
        CheckConstraint("revision >= 1", name="ck_player_package_revision_number"),
    )
    stage_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    revision: Mapped[int] = mapped_column(Integer, primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)


class PlayerPackageSourceVersionModel(PlayerPackageSourceBase):
    __tablename__ = "player_package_source_versions"
    __table_args__ = (
        CheckConstraint("source_version >= 1", name="ck_player_source_version"),
    )
    package_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    source_version: Mapped[int] = mapped_column(Integer, primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    document_json: Mapped[str] = mapped_column(Text, nullable=False)


class PlayerPackagePublicationReceiptModel(PlayerPackageSourceBase):
    __tablename__ = "player_package_publication_receipts"
    command_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    request_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    result_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)


def initialize_player_package_source_schema(engine) -> None:
    """Create only this feature's additive tables at explicit startup."""
    PlayerPackageSourceBase.metadata.create_all(engine)
