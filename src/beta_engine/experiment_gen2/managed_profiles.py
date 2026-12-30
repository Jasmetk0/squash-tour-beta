"""Reviewed native creation options for the local managed Admin pilot.

Only code-owned input profiles are supported. Selecting one does not authorize
a third-party package, a path supplied by a caller or an external release.
"""

import json
import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass, replace
from functools import lru_cache
from itertools import pairwise
from pathlib import Path

from beta_engine.application.run_calendar_initial_pool_preview_service import (
    RunCalendarInitialPoolPreviewRequest,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument, canonical_hash
from beta_engine.experiment_gen2.l5store import (
    COMPACT_SNAPSHOT_BASE,
    EMPTY_CREATION,
    EMPTY_SCHEMA,
    FORMAT_L5,
    HEADER_L5,
    NATIVE_CREATION,
    NATIVE_SCHEMA,
    digest_text,
)
from beta_engine.experiment_gen2.ledger import u_text
from beta_engine.experiment_gen2.native_creation import (
    _edition_evidence,
    _read_edition_document,
    create,
)
from beta_engine.experiment_gen2.native_empty import create_empty

MANUAL = "manual-v1"
IMPORTED_NATIVE = "imported-native-v1"
IMPORTED_MANUAL = "imported-manual-v1"
TOUR = "synthetic-w52-w4-v1"
SECOND_DRAW = "synthetic-w52-two-round-q-v1"
PADDED_DRAW = "synthetic-w52-padded-qmain-v1"
CAMPAIGN = "synthetic-w52-reviewed-campaign-v1"
AUTO_ENTRY = "synthetic-w52-auto-entry-v1"
ENTRY_PORTFOLIO = "synthetic-w52-entry-portfolio-v1"
ORDINARY_TEMPLATE = "synthetic-w52-phase-entry-v1"
W52_CAMPAIGN = "synthetic-w52-atp-two-seasons-v1"
W52_CHRONOLOGICAL = "synthetic-w52-atp-two-seasons-chronological-v1"
W52_KEYS = (W52_CAMPAIGN, W52_CHRONOLOGICAL)
FAX_CLOCK = "synthetic-fax-clock-w61-v1"
FAX_REFERENCE = "fax-reference-v03-season-v1"
CAMPAIGN_SCOPE = "native_qmain_reviewed_campaign.v1"
PLAN_PREFIX = "synthetic-w52-plan-v1-"
EXTENDED_PLAN_PREFIX = "synthetic-w52-plan-v2-"
_PLAN_V1 = re.compile(PLAN_PREFIX + r"[sx][0-9]{2}-[sx][0-9]{2}")
_PLAN_V2 = re.compile(EXTENDED_PLAN_PREFIX + r"[sx][0-9]{2}(?:-[sx][0-9]{2}){2,7}")


def is_imported_key(key):
    """True when the catalogue entry is an imported self-contained L5 career."""
    return key in (IMPORTED_NATIVE, IMPORTED_MANUAL)


def is_tour_package_key(key):
    """True when the catalogue entry routes to calendar-tour rather than manual exhibition."""
    return key is not None and key != IMPORTED_MANUAL


def is_plan_key(key):
    """Recognize the managed recipe namespace, including malformed keys for errors."""
    return isinstance(key, str) and key.startswith((PLAN_PREFIX, EXTENDED_PLAN_PREFIX))


def _edition_label(edition):
    week = edition.payload["week"]
    if week["calendar"]["weeks_per_year"] == 52:
        return edition.payload["name"]
    return f"S{week['season_index'] + 1} W{week['week']:02d} · {edition.payload['name']}"


@dataclass(frozen=True, slots=True)
class ReviewedTourProfile:
    """Versioned, immutable admissions chosen from a server-owned allowlist."""

    key: str
    label: str
    edition_id: str
    clock: RunCalendar
    population: int
    seed: int
    qualification_slots: tuple[int, ...]
    main_slots: tuple[int, ...]
    geometry: tuple[int, int, int]  # main entrants, qualifying entrants, qualifiers
    point_table: tuple[tuple[str, int], ...]
    main_seed_count: int | None = None
    input_version: int = 2
    campaign_windows: tuple[tuple[int, bool], ...] = ()
    auto_entry: bool = False
    entry_portfolio: bool = False
    play_week: int = 4
    fax_reference: bool = False

    @property
    def campaign(self):
        return self.key == CAMPAIGN or bool(self.campaign_windows)

    @property
    def generation(self):
        return RunCalendarInitialPoolPreviewRequest(
            world_package_id="official_fax_world", seed=self.seed, target_pool_size=self.population,
        )

    def portfolio_order(self, entities):
        """A whole season reads by date; the small authored portfolio keeps its order."""
        if not self.fax_reference:
            return entities
        return sorted(entities, key=lambda edition: (
            edition.payload["week"]["season_index"], edition.payload["week"]["week"], edition.source_entity_id))

    def capability(self):
        if self.key in W52_KEYS:
            return _season_capability(self)
        if self.entry_portfolio:
            document = package(self)
            return {"id": self.key, "kind": "tour", "label": self.label, "edition_id": self.edition_id,
                    "auto_entry": True, "entry_portfolio": True,
                    "source_fingerprint": document.source_fingerprint,
                    "edition_portfolio": [{"edition_id": edition.source_entity_id, "label": _edition_label(edition)}
                                          for edition in self.portfolio_order(document.entities)]}
        if self.auto_entry:
            return {"id": self.key, "kind": "tour", "label": self.label, "edition_id": self.edition_id,
                    "auto_entry": True, "source_fingerprint": package(self).source_fingerprint}
        if self.campaign:
            document = package(self)
            graph = _read_edition_document(document.entities, self.clock, document.explicit_scope)
            return {"id": self.key, "kind": "tour", "label": self.label,
                    "source_fingerprint": document.source_fingerprint, "campaign": [
                        {"template": evidence["template"], "review_week": group.review_week.week,
                         "season_index": group.review_week.season_index,
                         "editions": [{"edition_id": source.edition_id, "label": source.name,
                                       "entry_count": source.shape.population,
                                       "qualification_week": (source.qualification_week if source.cross_week else source.week).week,
                                       "main_week": source.week.week,
                                       "adoption_schema": f"native_qmain_adoption.v{source.schema_version[-1]}"}
                                      for source in group.editions]}
                        for group, evidence in zip(graph.groups, _edition_evidence(document, graph)["groups"], strict=True)
                    ]}
        if self.input_version not in (2, 4):
            raise ValueError("Unreviewed managed native format")
        main, qualifying, winners = self.geometry
        return {"id": self.key, "kind": "tour", "label": self.label, "edition_id": self.edition_id,
                "entry_count": main + qualifying - winners, "adoption_schema": f"native_qmain_adoption.v{self.input_version}",
                "profile_schema": "managed_tour_profile.v1", "source_fingerprint": package(self).source_fingerprint}


COMMON_POINTS = (("champion", 100), ("finalist", 60), ("semifinal", 30),
                 ("qualification_winner", 7), ("qualification_final", 2))
REVIEWED = {
    TOUR: ReviewedTourProfile(
        TOUR, "Synthetic W52 qualification + main draw", "synthetic-neutral-w52", RunCalendar(52, 1, 2030, 2),
        16, 802, (1,), (2, 3, 4), (8, 4, 2), (*COMMON_POINTS, ("quarterfinal", 15)),
    ),
    SECOND_DRAW: ReviewedTourProfile(
        SECOND_DRAW, "Synthetic W52 two-round qualifying · 4-player main draw",
        "synthetic-neutral-w52-two-round-q", RunCalendar(52, 1, 2030, 2),
        16, 802, (1, 2), (3, 4), (4, 4, 1), (*COMMON_POINTS, ("qualification_semifinal", 1)), 1,
    ),
    PADDED_DRAW: ReviewedTourProfile(
        PADDED_DRAW, "Synthetic W52 · 13-player main draw and four qualifying sections",
        "synthetic-neutral-w52-padded", RunCalendar(52, 1, 2030, 2),
        40, 802, (1, 2), (3, 4, 5, 6), (13, 12, 4),
        (*COMMON_POINTS, ("qualification_semifinal", 1), ("quarterfinal", 15), ("round_of_16", 8)),
        main_seed_count=4, input_version=4,
    ),
    CAMPAIGN: ReviewedTourProfile(
        CAMPAIGN, "Synthetic W52 reviewed campaign · four Editions", "synthetic-reviewed-campaign",
        RunCalendar(52, 1, 2030, 2), 24, 802, (1, 2), (3, 4), (4, 4, 1),
        (*COMMON_POINTS, ("qualification_semifinal", 1)), 1,
    ),
}


REVIEWED[AUTO_ENTRY] = replace(
    REVIEWED[SECOND_DRAW], key=AUTO_ENTRY, label="Synthetic W52 automatic Entry · reviewed Edition",
    edition_id="synthetic-automatic-entry", population=72, auto_entry=True,
)


# Explicit owned synthetic option. Existing profiles and their order remain unchanged.
PORTFOLIO_PROFILE = replace(
    REVIEWED[AUTO_ENTRY], key=ENTRY_PORTFOLIO, label="Synthetic W52 automatic two-Edition Entry portfolio",
    edition_id="entry-portfolio", entry_portfolio=True,
)


# Exact-key managed acceptance only. Never accept a client package or path.
ORDINARY_PROFILE = ReviewedTourProfile(
    ORDINARY_TEMPLATE, "Synthetic W52 split dates", "synthetic-managed-phase",
    RunCalendar.earth_default(start_year=2030, season_count=2), 48, 802,
    (1, 2), (1, 2, 3), (6, 8, 2), (), main_seed_count=2, input_version=12,
    auto_entry=True, entry_portfolio=True, play_week=9,
)


# Exact-key operator witness only. Do not list it in the default Admin
# catalogue or confuse synthetic awards/entrants with reference FAX data.
FAX_CLOCK_PROFILE = replace(
    REVIEWED[SECOND_DRAW], key=FAX_CLOCK,
    label="Synthetic FAX clock · W61 qualification + main draw",
    edition_id="synthetic-fax-clock-w61-finale",
    clock=RunCalendar.fax_default(start_year=2030, season_count=2),
    play_week=61,
)


# The complete reviewed FAX v0.3 season: 1,040 players, 61 weeks and 76 Editions
# including the Finals. Season S1 is the preparation without tournaments.
FAX_REFERENCE_PROFILE = replace(
    REVIEWED[AUTO_ENTRY], key=FAX_REFERENCE,
    label="FAX reference season · 76 Editions, 1,040 players",
    edition_id="entry-portfolio", clock=RunCalendar.fax_default(start_year=2030, season_count=2),
    population=1040, seed=2030001, entry_portfolio=True, fax_reference=True,
)


@lru_cache(maxsize=1)
def _fax_reference_package():
    """Immutable reviewed input; building it for every request would cost 0.4 s."""
    from beta_engine.experiment_gen2.native_fax_v03_season import (
        build_fax_v03_portfolio_document,
        load_fax_v03_design,
    )

    return build_fax_v03_portfolio_document(
        load_fax_v03_design(), FAX_REFERENCE_PROFILE.clock, chronological_closure=True,
    )


@lru_cache(maxsize=1)
def _fax_reference_evidence():
    document = _fax_reference_package()
    graph = _read_edition_document(document.entities, FAX_REFERENCE_PROFILE.clock, document.explicit_scope)
    return _edition_evidence(document, graph)


def package(profile=None):
    if profile is None:
        profile = REVIEWED[TOUR]
    if profile.key in W52_KEYS:
        from beta_engine.experiment_gen2 import managed_w52_campaign

        return managed_w52_campaign.package(profile.clock, chronological=profile.key == W52_CHRONOLOGICAL)
    if profile.key == ORDINARY_TEMPLATE:
        from beta_engine.experiment_gen2 import managed_ordinary_template

        return managed_ordinary_template.package(profile)
    if profile.fax_reference:
        return _fax_reference_package()
    if profile.entry_portfolio:
        from beta_engine.experiment_gen2.native_entry_portfolio import reviewed_package

        return reviewed_package(profile.clock)
    if profile.auto_entry:
        from beta_engine.experiment_gen2.native_auto_entry import reviewed_package

        return reviewed_package(profile.clock)
    kind = f"native_qmain_edition.v{profile.input_version}"
    scope = "native_qmain_edition"
    calendar = profile.clock.to_metadata()
    edition_id = profile.edition_id
    main, qualifying, winners = profile.geometry
    geometry = {"main_entrants": main, "qualification_entrants": qualifying, "qualifier_spots": winners}
    if profile.main_seed_count is not None:
        geometry["main_seed_count"] = profile.main_seed_count
    if profile.campaign:
        entities = []
        for week, crosses in profile.campaign_windows or ((4, False), (8, True)):
            for member in ("a", "b"):
                cross = crosses and member == "b"
                version = 3 if cross else 2
                edition = f"synthetic-reviewed-w{week:02d}-{member}"
                source_kind = f"native_qmain_edition.v{version}"
                position = {"calendar": calendar, "season_index": 0}
                payload = {
                    "schema_version": source_kind, "edition_id": edition,
                    "name": f"Generated W{week} {member.upper()}",
                    "week": {**position, "week": week + int(cross)},
                    "announcement_week": {**position, "week": week - 1},
                    "seed": 891 + week + int(member == "b"),
                    "qualification_slots": [1, 2], "main_slots": [3, 4],
                    "geometry": geometry, "point_table": dict(profile.point_table),
                }
                if cross:
                    payload["qualification_week"] = {**position, "week": week}
                entities.append({"source_entity_id": edition, "entity_kind": source_kind,
                                 "entity_schema_version": version, "scope": CAMPAIGN_SCOPE, "payload": payload})
        return CanonicalPackageDocument.model_validate({
            "schema_version": 1, "package_type": "Category", "package_id": f"generated-{edition_id}",
            "source_version": 1, "provenance": {"purpose": "Authored local composition fixtures; no historical source data"},
            "explicit_scope": [CAMPAIGN_SCOPE], "entities": entities,
        })
    return CanonicalPackageDocument.model_validate({
        "schema_version": 1, "package_type": "Category",
        "package_id": f"generated-{edition_id}", "source_version": 1,
        "provenance": {"purpose": "Authored local composition fixtures; no historical source data"},
        "explicit_scope": [scope],
        "entities": [{
            "source_entity_id": edition_id, "entity_kind": kind,
            "entity_schema_version": profile.input_version, "scope": scope,
            "payload": {
                "schema_version": kind, "edition_id": edition_id, "name": f"Generated {edition_id}",
                "week": {"calendar": calendar, "season_index": 0, "week": profile.play_week},
                "announcement_week": {"calendar": calendar, "season_index": 0, "week": profile.play_week - 1},
                "seed": 891, "qualification_slots": list(profile.qualification_slots),
                "main_slots": list(profile.main_slots),
                "geometry": geometry, "point_table": dict(profile.point_table),
            },
        }],
    })


PROFILES = (
    {"id": MANUAL, "kind": "manual", "label": "Empty career"},
    *(profile.capability() for profile in REVIEWED.values()),
    PORTFOLIO_PROFILE.capability(),
)


@lru_cache(maxsize=1)
def _fax_reference_capability():
    return FAX_REFERENCE_PROFILE.capability()


SEASON_PROFILE = ReviewedTourProfile(
    W52_CAMPAIGN, "ATP Earth · W52 · 2 seasons (synthetic)", "entry-portfolio",
    RunCalendar.earth_default(start_year=2030, season_count=3), 592, 802,
    (1, 2, 3), (1, 2, 3, 4, 5, 6, 7), (128, 128, 16), (),
    main_seed_count=32, auto_entry=True, entry_portfolio=True, play_week=9,
)


CHRONOLOGICAL_PROFILE = replace(
    SEASON_PROFILE, key=W52_CHRONOLOGICAL, label="ATP Earth · W52 · 2 synthetic seasons (chronological)",
)


@lru_cache(maxsize=2)
def _season_identity(key):
    document = package(resolve_profile(key))
    graph = _read_edition_document(document.entities, SEASON_PROFILE.clock, document.explicit_scope)
    return canonical_hash(_edition_evidence(document, graph)), graph.fingerprint


def _reviewed_w52_generation(origin) -> bool:
    # Bind the whole initial pool request. The recorded weekly RNG belongs
    # to the individual Run and is verified by native Replay separately.
    return canonical_hash(origin["command"]["generation"]) == canonical_hash(
        SEASON_PROFILE.generation.model_dump(mode="json"),
    )


def _w52_status(runtime, origin, reviewed_generation):
    # validate_origin authenticates both creation and compact roots. Only
    # the original creation is a usable ancestor for the first Schedule.
    chain = runtime.store.authenticated_lineage(
        runtime.run_id, runtime.pointer_id, expected_head=(runtime.head_id, runtime.head_root),
    )
    root_id, _, root = chain[-1]
    ready = root["kind"] == NATIVE_CREATION and root_id == origin["revision_id"]
    if not ready:
        return "saved_ancestry_required"
    return "ready" if reviewed_generation else "unreviewed_generation"


def imported_w52_binding(runtime, *, labelled_w52=False):
    """Recover the reviewed controls from a verified opening, never from an archive label."""
    from beta_engine.experiment_gen2.managed_atp_templates import match_template
    from beta_engine.experiment_gen2.managed_w52_campaign import CHRONOLOGICAL_SOURCE, SOURCE

    origin = runtime.summary["facts"].get("native_creation", {})
    source = origin.get("edition_package")
    if not labelled_w52 and (template := match_template(runtime, origin)):
        generation = canonical_hash(origin["command"]["generation"])
        return {
            "schema_version": "managed_w52_template_binding.v1",
            "profile_id": template.profile,
            "source_fingerprint": source["source_fingerprint"],
            "status": _w52_status(runtime, origin, generation == template.generation),
        }
    if runtime.clock != SEASON_PROFILE.clock:
        return None
    # Older catalogues could retain this key from the archive label alone.
    # A foreign pool stays inspectable and transferable without ATP controls.
    if labelled_w52 and _reviewed_w52_generation(origin):
        return None
    fingerprint = source.get("source_fingerprint") if isinstance(source, dict) else None
    if fingerprint not in (SOURCE, CHRONOLOGICAL_SOURCE):
        return None
    key = W52_CAMPAIGN if fingerprint == SOURCE else W52_CHRONOLOGICAL
    if (origin.get("calendar") != SEASON_PROFILE.clock.to_metadata()
            or runtime.native_qmain is None
            or (canonical_hash(source), runtime.native_qmain.fingerprint) != _season_identity(key)):
        return None
    return {
        "schema_version": "managed_w52_binding.v1",
        "profile_id": key,
        "source_fingerprint": fingerprint,
        "status": _w52_status(runtime, origin, _reviewed_w52_generation(origin)),
    }


def _season_dates(spec):
    """Zero-based Run weeks for the pinned W52 review. No live Draw is created."""
    dates = spec.dates()
    return {
        "main_open": dates["main_open"].ordinal,
        "main_close": dates["main_close"].ordinal,
        "qualification_close": dates["qualification_close"].ordinal,
        "ranking": dates["ranking_publication_week"].ordinal,
        "draw": spec.draw_week.ordinal,
        "qualification": spec.first_play.ordinal,
        "main_start": spec.round_schedule.main[0].week.ordinal,
        "main_end": spec.round_schedule.main[-1].week.ordinal,
        "qualification_size": spec.shape.qualification_entrants,
        "qualifier_spots": spec.shape.qualifier_spots,
        "main_size": spec.shape.main_entrants,
    }


def _season_rules(spec):
    """Only frozen portfolio fields. No player list or decision from a future Draw."""
    return {
        "main_seeds": spec.shape.standard_main_seeds,
        "main_byes": spec.shape.main_capacity - spec.shape.main_entrants,
        "main_wc": spec.wild_card_slots,
        "qualification_wc": len(spec.initial_qualification_wild_cards.nominees)
        if spec.initial_qualification_wild_cards else 0,
        "decision_slots": spec.decision_slots_per_week,
        "champion_points": spec.point_table["champion"],
    }


def _season_capability(profile):
    document = package(profile)
    graph = _read_edition_document(document.entities, profile.clock, document.explicit_scope)
    members = []
    for spec in sorted(graph.editions, key=lambda e: e.first_play.ordinal):
        start = spec.first_play
        label = f"S{start.season_index+1} W{start.week:02d} · Main {spec.shape.main_entrants}"
        members.append({"edition_id": spec.edition_id, "label": label, "w52_review": _season_dates(spec),
                        "w52_rules": _season_rules(spec)})
    return {"id": profile.key, "kind": "tour", "label": profile.label, "edition_id": profile.edition_id,
            "auto_entry": True, "entry_portfolio": True, "source_fingerprint": document.source_fingerprint,
            "edition_portfolio": members}


def listed_profiles():
    """The creation catalogue. The FAX season is built on the first request, not on import."""
    return (*PROFILES, _fax_reference_capability())


def resolve_profile(key):
    """Resolve immutable catalogue keys, never a package path or custom rules."""
    if key == W52_CAMPAIGN:
        return SEASON_PROFILE
    if key == W52_CHRONOLOGICAL:
        return CHRONOLOGICAL_PROFILE
    if key == ORDINARY_TEMPLATE:
        return ORDINARY_PROFILE
    if key == ENTRY_PORTFOLIO:
        return PORTFOLIO_PROFILE
    if key == FAX_CLOCK:
        return FAX_CLOCK_PROFILE
    if key == FAX_REFERENCE:
        return FAX_REFERENCE_PROFILE
    static = REVIEWED.get(key) if isinstance(key, str) else None
    if static is not None:
        return static
    if isinstance(key, str) and _PLAN_V1.fullmatch(key):
        tokens = key.removeprefix(PLAN_PREFIX).split("-")
    elif isinstance(key, str) and _PLAN_V2.fullmatch(key):
        tokens = key.removeprefix(EXTENDED_PLAN_PREFIX).split("-")
    else:
        raise ValueError("This configured native profile is unavailable")
    windows = tuple((int(token[1:]), token[0] == "x") for token in tokens)
    if any(not 4 <= week <= 52 - cross for week, cross in windows):
        raise ValueError("Choose weeks 4–52; a next-week Main must stay inside the season")
    if any(a[0] >= b[0] for a, b in pairwise(windows)):
        raise ValueError("Review weeks must be in chronological order")
    weeks = [f"W{week:02d}" for week, _ in windows]
    description = f"{weeks[0]} and {weeks[1]}" if len(weeks) == 2 else ", ".join(weeks)
    profile = replace(
        REVIEWED[CAMPAIGN], key=key, edition_id=key, campaign_windows=windows,
        label=f"Reviewed W52 calendar · {description}",
    )
    document = package(profile)
    # Identical fixture recognition and spacing proof used during native replay.
    _read_edition_document(document.entities, profile.clock, document.explicit_scope)
    return profile


def opening(destination, name, key, *, confirmation=None):
    if is_imported_key(key):
        raise ValueError("Imported profile keys cannot be used for new career creation")
    if key is None:
        return create_empty(destination, name=name, confirmation=confirmation)
    profile = resolve_profile(key)
    return create(destination, name=name, clock=profile.clock, generation=profile.generation,
                  edition_package=package(profile), confirmation=confirmation)


def inspect_identity(path: Path, name: str, key: str | None, *, require_reviewed_generation=False):
    """Check the exact native root origin without writing to the candidate.

    This binds catalogue ownership, not authority to execute/show sporting
    data. Each child then opens its authenticated L5 runtime in the usual way.
    A new import checks the pool before retaining the reviewed ATP key.
    Legacy catalogue entries remain available for inspection and export.
    """
    from beta_engine.experiment_gen2.managed_registry import ManagedIdentity

    imported = is_imported_key(key)
    manual = key is None or key == IMPORTED_MANUAL
    schema, kind, field = (
        (EMPTY_SCHEMA, EMPTY_CREATION, "native_manual_origin") if manual
        else (NATIVE_SCHEMA, NATIVE_CREATION, "native_creation")
    )
    profile = resolve_profile(key) if (not manual and not imported) else None
    try:
        # Creation publishes a completely closed/checkpointed staging file.
        # Opening that verified private staging name normally would create WAL
        # sidecars and prevent sterile publication; live careers read WAL.
        staging = (
            (path.name == "opening.sqlite" and path.parent.name.startswith(".creating-"))
            or path.parent.name.startswith(".gen2-imp-")
        )
        uri = path.as_uri() + "?mode=ro" + ("&immutable=1" if staging else "")
        with closing(sqlite3.connect(uri, uri=True)) as db:
            meta = dict(db.execute("SELECT key,value FROM l5_meta"))
            roots = db.execute("SELECT revision_id,branch_id,root,header FROM l5_revisions WHERE sequence=1").fetchall()
            allowed_kinds = (kind, COMPACT_SNAPSHOT_BASE) if (imported and not manual) else (kind,)
            choices = []
            for revision_id, branch_id, root, raw in roots:
                text = raw.decode() if isinstance(raw, bytes) else raw
                header = json.loads(text)
                if header.get("kind") not in allowed_kinds or header.get("parent_revision_id") is not None:
                    continue
                choices.append((revision_id, branch_id, root, text, header))
            if meta.get("format") != FORMAT_L5 or len(choices) != 1:
                raise ValueError("Not a single managed native opening")
            revision_id, branch_id, root, text, header = choices[0]
            from beta_engine.experiment_gen2.portable.identity import (
                read_store_identity,
            )

            local_run_id, sporting_run_id, copy_prov = read_store_identity(meta)
            if copy_prov is not None and not imported:
                raise ValueError("Independent copy requires an imported catalogue profile")
            if header.get("kind") == COMPACT_SNAPSHOT_BASE:
                origin = header["change_summary"]["compact_snapshot_origin"][field]
                identity_ok = (
                    (header["run_id"], header["branch_id"], header["revision_id"]) == (sporting_run_id, branch_id, revision_id)
                    and header.get("sporting_branch_id") == origin["branch_id"]
                    and origin["run_id"] == sporting_run_id
                )
            else:
                origin = header["change_summary"][field]
                identity_ok = (
                    (header["run_id"], header["branch_id"], header["revision_id"]) == (sporting_run_id, branch_id, revision_id)
                    and (origin["run_id"], origin["branch_id"], origin["revision_id"]) == (sporting_run_id, branch_id, revision_id)
                )
            if (
                header.get("payload_schema_version") != schema
                or header.get("format") != HEADER_L5
                or digest_text(text) != root or u_text(header) != text
                or not identity_ok
                or (not imported and origin["display_name"] != name)
            ):
                raise ValueError("Catalogue does not match the native opening")
            if profile is not None:
                source = origin["edition_package"]
                expected_package = package(profile)
                if profile.fax_reference:
                    matches = source == _fax_reference_evidence()
                elif profile.campaign or profile.auto_entry:
                    graph = _read_edition_document(expected_package.entities, profile.clock, expected_package.explicit_scope)
                    matches = source == _edition_evidence(expected_package, graph)
                else:
                    matches = (source["edition_id"], source["package_id"], source["source_fingerprint"]) == (
                        profile.edition_id, expected_package.package_id, expected_package.source_fingerprint,
                    )
                if not matches:
                    raise ValueError("Catalogue does not match the reviewed synthetic package")
                if origin["calendar"] != profile.clock.to_metadata():
                    raise ValueError("Catalogue has a foreign synthetic calendar")
                if require_reviewed_generation and key in W52_KEYS and not _reviewed_w52_generation(origin):
                    raise ValueError("Unreviewed ATP W52 generation")
            if not db.execute("SELECT 1 FROM l5_branches WHERE branch_id=?", (branch_id,)).fetchone():
                raise ValueError("Opening branch is unavailable")
    except (sqlite3.DatabaseError, KeyError, TypeError) as exc:
        raise ValueError("Unverified managed native opening") from exc
    return ManagedIdentity(
        local_run_id,
        branch_id,
        digest_text(u_text(origin)),
        sporting_run_id=sporting_run_id,
    )
