"""Parentless L5 ownership of the exact reviewed FAX v0.3 source.

This is a non-executable reference source, not a calendar installation or
public announcement. The ordinary and Finals schedules must remain reviewed
inputs until their native lifecycle owners exist.
"""
import json
from copy import deepcopy
from dataclasses import dataclass

from beta_engine.application.fax_reference_v03_entry_plan import (
    FAX_V03_DESIGN_FINGERPRINT, build_fax_v03_preseason_plan,
)
from beta_engine.application.fax_reference_v03_round_plan import build_fax_v03_round_plan
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.new_run_package_snapshot import snapshot_new_run_packages
from beta_engine.domain.run_packages import (
    CanonicalPackageDocument, PackageEntity, PackageType, package_entity_snapshot,
)

SCOPE = "native_fax_v03_reference_source"
KIND = "native_fax_v03_reference_source.v1"
PUBLICATION_KIND = "native_fax_v03_reference_source.v2"
ENTRY_KIND = "native_fax_v03_reference_source.v3"
AUTO_KIND = "native_fax_v03_reference_source.v4"
SECOND_KIND = "native_fax_v03_reference_source.v5"
PACKAGE_ID = "fax-reference-v03-native-source"
ENTITY_ID = "fax-reference-v03-design"
BLOCKER = "FAX v0.3 reference source only; native sporting lifecycle is not installed"


@dataclass(frozen=True, slots=True)
class NativeFaxV03Reference:
    document: CanonicalPackageDocument

    @property
    def publication_enabled(self):
        return self.document.entities[0].entity_kind in (PUBLICATION_KIND, ENTRY_KIND, AUTO_KIND, SECOND_KIND)

    @property
    def entry_enabled(self):
        return self.document.entities[0].entity_kind in (ENTRY_KIND, AUTO_KIND, SECOND_KIND)

    @property
    def automatic_entry_enabled(self):
        return self.document.entities[0].entity_kind in (AUTO_KIND, SECOND_KIND)

    @property
    def second_entry_enabled(self):
        return self.document.entities[0].entity_kind == SECOND_KIND

    @property
    def announcement(self):
        return RunWeekPosition.model_validate_json(json.dumps(
            self.document.entities[0].payload["publication_plan"]["planned_announcement"]
        ))

    def evidence(self):
        entity, = self.document.entities
        payload = entity.payload
        return {
            "schema_version": entity.entity_kind,
            "package_id": self.document.package_id,
            "source_fingerprint": self.document.source_fingerprint,
            "design_fingerprint": FAX_V03_DESIGN_FINGERPRINT,
            "target_season_index": payload["target_season_index"],
            "planned_edition_ids": payload["publication_plan"]["planned_edition_ids"],
            "potential_match_count": payload["potential_match_count"],
            "sporting_execution_ready": False,
            **({"preseason_publication_only": True} if self.publication_enabled and not self.entry_enabled else {}),
            **({"preseason_first_main_only": True} if self.entry_enabled and not self.second_entry_enabled else {}),
            **({"preseason_through_second_main": True} if self.second_entry_enabled else {}),
            **({"automatic_entry_policy": payload["automatic_entry_policy"]["schema_version"]}
               if self.automatic_entry_enabled else {}),
        }


def _automatic_policy(design):
    from beta_engine.domain.entries.models import EntryTuningConfig
    from beta_engine.domain.players.turn_pro_perception import default_self_perception_policy

    # Provisional acceptance calibration, not a decided historical prestige
    # table: express the relative public champion award. Do not infer field
    # strength or a host from that award.
    points = {}
    for row in design["editions"]:
        score = design["main_ranking_points"][row["main_points_profile"]]["champion"]
        prior = points.setdefault(row["category_code"], score)
        if prior != score:
            raise ValueError("Automatic pilot requires consistent category champion awards")
    max_points = max(points.values())
    tuning = EntryTuningConfig(
        category_prestige={key: value / max_points for key, value in sorted(points.items())},
    )
    return {
        "schema_version": "fax_v03_unlocated_entry_policy.v1",
        "location": "not_configured",
        "calibration": "provisional_champion_points_relative_prestige",
        "rng": "native_bootstrap_seed_week_edition_slot",
        "tuning": tuning.model_dump(mode="json"),
        "perception": default_self_perception_policy().model_dump(mode="json"),
    }


def build_document(*, design, clock, target_season_index, publication_enabled=False, entry_enabled=False,
                   automatic_entry_enabled=False, second_entry_enabled=False):
    """Freeze the canonical design and its deterministic derived source plan."""
    design = deepcopy(design)
    if type(target_season_index) is not int:
        raise ValueError("Reference source needs an explicit integer target season")
    if type(publication_enabled) is not bool:
        raise ValueError("Reference publication must be explicitly enabled")
    if publication_enabled and target_season_index != 1:
        raise ValueError("Publication pilot requires the first real preceding season")
    if type(entry_enabled) is not bool or (entry_enabled and not publication_enabled):
        raise ValueError("First Main pilot needs explicit Entry and publication opt-in")
    if type(automatic_entry_enabled) is not bool or (automatic_entry_enabled and not entry_enabled):
        raise ValueError("Automatic Main requires explicit publication and Entry opt-in")
    if type(second_entry_enabled) is not bool or (second_entry_enabled and not automatic_entry_enabled):
        raise ValueError("Second Main requires explicit automatic Entry opt-in")
    kind = SECOND_KIND if second_entry_enabled else AUTO_KIND if automatic_entry_enabled else ENTRY_KIND if entry_enabled else PUBLICATION_KIND if publication_enabled else KIND
    preseason = build_fax_v03_preseason_plan(
        design=design, calendar=clock, target_season_index=target_season_index,
    )
    rounds = build_fax_v03_round_plan(
        design=design, calendar=clock, target_season_index=target_season_index,
    )
    return CanonicalPackageDocument(
        package_type=PackageType.CALENDAR, package_id=PACKAGE_ID,
        source_version=5 if second_entry_enabled else 4 if automatic_entry_enabled else 3 if entry_enabled else 2 if publication_enabled else 1,
        explicit_scope=(SCOPE,),
        provenance={"adapter": kind, "sporting_execution_ready": False},
        entities=(PackageEntity(
            source_entity_id=ENTITY_ID, entity_kind=kind, scope=SCOPE,
            payload={
                "schema_version": kind,
                "calendar": clock.to_metadata(),
                "target_season_index": target_season_index,
                "design": design,
                "publication_plan": preseason.publication_preview(),
                "ordinary_rounds": [
                    {"event_id": row.event_id, "schedule": row.schedule.model_dump(mode="json")}
                    for row in rounds.ordinary
                ],
                "potential_match_count": rounds.potential_matches,
                **({"automatic_entry_policy": _automatic_policy(design)} if automatic_entry_enabled else {}),
            },
        ),),
    )


def validate_document(document, clock):
    if len(document.entities) != 1:
        raise ValueError("FAX v0.3 reference requires exactly one canonical source entity")
    payload = document.entities[0].payload
    try:
        rebuilt = build_document(
            design=payload["design"], clock=clock,
            target_season_index=payload["target_season_index"],
            publication_enabled=payload["schema_version"] in (PUBLICATION_KIND, ENTRY_KIND, AUTO_KIND, SECOND_KIND),
            entry_enabled=payload["schema_version"] in (ENTRY_KIND, AUTO_KIND, SECOND_KIND),
            automatic_entry_enabled=payload["schema_version"] in (AUTO_KIND, SECOND_KIND),
            second_entry_enabled=payload["schema_version"] == SECOND_KIND,
        )
    except (KeyError, TypeError) as error:
        raise ValueError("Malformed FAX v0.3 reference source") from error
    if document != rebuilt:
        raise ValueError("FAX v0.3 reference differs from the exact reviewed source")
    return NativeFaxV03Reference(rebuilt)


def read_owned_reference(version, entities, *, clock, run_id, branch_id):
    """Reconstruct the exact document from its independently owned Saved rows."""
    if len(entities) != 1:
        raise ValueError("FAX v0.3 reference requires exactly one owned entity")
    entity, = entities
    try:
        document = build_document(
            design=entity.payload["design"], clock=clock,
            target_season_index=entity.payload["target_season_index"],
            publication_enabled=entity.payload["schema_version"] in (PUBLICATION_KIND, ENTRY_KIND, AUTO_KIND, SECOND_KIND),
            entry_enabled=entity.payload["schema_version"] in (ENTRY_KIND, AUTO_KIND, SECOND_KIND),
            automatic_entry_enabled=entity.payload["schema_version"] in (AUTO_KIND, SECOND_KIND),
            second_entry_enabled=entity.payload["schema_version"] == SECOND_KIND,
        )
    except (KeyError, TypeError) as error:
        raise ValueError("Malformed owned FAX v0.3 reference") from error
    expected = snapshot_new_run_packages((document,), run_id, branch_id)
    if (
        version != expected.package_versions[0]
        or entity != package_entity_snapshot(
            document, document.entities[0], document.source_fingerprint, entity.run_local_id,
        )
    ):
        raise ValueError("Owned FAX v0.3 reference differs from the exact reviewed source")
    return NativeFaxV03Reference(document)
