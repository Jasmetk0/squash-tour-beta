"""EXPERIMENT — DO NOT MERGE. Author a new Run-owned calendar before migration."""

import argparse
import itertools
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from experiment_gen2_fax_draw import KEYS, Q_POINTS, SEASON
from experiment_gen2_season import _deterministic_ids, season_plan_edition

from beta_engine.application.pre_alpha_fax_acceptance_calendar_source import (
    PreAlphaFaxAcceptanceCalendarSource,
)
from beta_engine.application.run_package_service import RunPackageService
from beta_engine.application.run_working_draft_service import RunWorkingDraftService
from beta_engine.application.season_calendar_service import SeasonCalendarService
from beta_engine.application.season_category_points_service import (
    SeasonCategoryPointsService,
)
from beta_engine.application.tournament_templates_service import (
    TournamentTemplatesConfigService,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.run_packages import canonical_hash

from beta_engine.experiment_gen2.fax_windows import CHAIN, EVENT_WEEK, LEGACY, OVERLAP_WEEKS

CLOCK = RunCalendar(61, 37, 2000, 2)


def document(pair, *, chain=False, overlap=False):
    templates = TournamentTemplatesConfigService(
        config_path=Path("config/tournament_templates/mvp_templates.json")
    )
    with TemporaryDirectory() as folder:
        points = SeasonCategoryPointsService(templates, registry_path=Path(folder) / "points.json")
        baseline = {r.category: r.ranking_points_table for r in points.initialize(SEASON).categories}
        for category, values in Q_POINTS.items():
            assert not set(KEYS).intersection(baseline[category])
            points.update(SEASON, category, {**baseline[category], **dict(zip(KEYS, values, strict=True))})
        source = PreAlphaFaxAcceptanceCalendarSource(
            templates, SeasonCalendarService(template_service=templates, category_points_service=points)
        )
        original = source.build_document(SEASON)
    selected = {17, 26, 18, 27} if pair else {17, 27}
    ids = {f"FAX-ACCEPT-WT-{i:03d}" for i in selected}
    if chain and overlap:
        raise ValueError("Select exactly one FAX continuation")
    if chain or overlap:
        if not pair:
            raise ValueError("Chain requires the initial pair")
        ids = set(OVERLAP_WEEKS if overlap else EVENT_WEEK)
    entities = []
    for entity in original.entities:
        if entity.source_entity_id in ids:
            raw = entity.model_dump(mode="json")
            event = raw["payload"]
            notice = RunWeekPosition(calendar=CLOCK, season_index=0, week=event["season_week"] - 8)
            event["event_level_overrides"]["native_announcement_week"] = notice.model_dump(mode="json")
            entity = type(entity).model_validate(raw)
        entities.append(entity)
    return original.model_copy(
        update={
            "entities": tuple(entities),
            "provenance": {
                "adapter": CHAIN if chain or overlap else LEGACY,
                "original": original.source_fingerprint,
                "non_canonical_release_fixture": True,
                "selected": sorted(ids),
            },
        }
    )


def bootstrap(path, population, pair, *, chain=False, overlap=False):
    from tests.api.test_calendar_tour_flow import (
        command,
        execute,
        inspect,
        save_tour,
        setup,
    )
    from tests.api.test_saved_revision_history_api import ApiServer

    if path.exists():
        raise FileExistsError(path)
    _deterministic_ids("experiment-gen2-fax-entry")
    scope = {"run_id": "run", "branch_id": "branch"}
    doc = document(pair, chain=chain, overlap=overlap)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        repo, _ = setup(server, CLOCK, population)
        service = RunPackageService(repo)
        preview = service.preview(**scope, document=doc)
        assert not preview.conflicts and not preview.invalid
        applied = service.confirm(
            **scope,
            document=doc,
            command_id="fax-calendar",
            expected_head_revision_id=preview.saved_head_revision_id,
            expected_draft_version=preview.draft_version,
            expected_state_fingerprint=preview.current_state_fingerprint,
            expected_preview_fingerprint=preview.preview_fingerprint,
        )
        ids = itertools.count()
        owner = RunWorkingDraftService(repository=repo, id_factory=lambda kind: f"fax-w2-{kind}-{next(ids)}")
        owner.save(**scope, expected_draft_version=applied.draft_version)
        for index in range(2):
            view = inspect(server)
            week = {**view["state"]["week"], "week": 4}
            data = season_plan_edition(week, index, seed=891)
            execute(server, command(view, "create-edition", name=f"prepare-{index}", data=data))
            save_tour(server)
        view = inspect(server)
        assert view["saved"] and view["state"]["week"]["week"] == 2
        assert all(not a.get("draw") and not a["submissions"] for a in view["state"]["editions"])
        rev = repo.get_branch_saved_revision(revision_id=view["saved_head_revision_id"])
        assert rev.payload["content"]["run_package_state"]["fingerprint"] == applied.state.fingerprint
        assert not rev.payload["content"].get("simulation_slot_match_state", {}).get("draw_authorities")
        print(
            json.dumps(
                {
                    "phase": "bootstrap",
                    "population": population,
                    "calendar": doc.source_fingerprint,
                    "selected": doc.provenance["selected"],
                    "package": applied.state.fingerprint,
                    "revision": rev.revision_id,
                    "payload": canonical_hash(rev.payload),
                }
            )
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db", type=Path)
    parser.add_argument("--population", type=int, choices=(144, 1040), default=144)
    parser.add_argument("--pair", action="store_true")
    parser.add_argument("--chain", action="store_true")
    parser.add_argument("--overlap", action="store_true")
    args = parser.parse_args()
    bootstrap(args.db, args.population, args.pair, chain=args.chain, overlap=args.overlap)
