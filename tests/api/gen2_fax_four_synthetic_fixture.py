"""Recreate the signed generated Stage 9 fixture from reviewed test sources only."""

import argparse
import hashlib
import json
import sys
import time
from contextlib import closing
from pathlib import Path

from beta_engine.application.pre_alpha_fax_acceptance_calendar_source import (
    PreAlphaFaxAcceptanceCalendarSource,
)
from beta_engine.application.pre_alpha_fax_reference_source import (
    PreAlphaFaxReferenceRequest,
    PreAlphaFaxReferenceSourcePreviewService,
)
from beta_engine.application.season_calendar_service import SeasonCalendarService
from beta_engine.application.season_category_points_service import (
    SeasonCategoryPointsService,
)
from beta_engine.application.tournament_templates_service import (
    TournamentTemplatesConfigService,
)
from beta_engine.application.world_package_registry_service import (
    WorldPackageRegistryService,
)
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.domain.entries import EntryTuningConfig
from beta_engine.experiment_gen2 import fax_neutral_setup as setup
from beta_engine.experiment_gen2.internal import configure_internal_runtime
from beta_engine.experiment_gen2.l5store import L5Store, digest_text
from beta_engine.experiment_gen2.ledger import u_text
from tests.api.fax_reference_points import FAX_2000_QUALIFICATION_V1
from tests.experiment_gen2.test_fax_setup_four_history import _reviews
from tests.support.fax_reference import (
    FAX_REFERENCE_V1_SOURCE_TREE_HASH,
    copy_reference_source,
    fax_opening_plan,
)


def build(directory: Path, *, source_only: bool):
    if sys.version_info[:3] != (3, 11, 18):
        raise ValueError(
            "This exact generated witness requires its recorded CPython 3.11.18"
        )
    configure_internal_runtime()
    root = directory.resolve()
    path = root / "synthetic-four.sqlite"
    root.mkdir(exist_ok=False, mode=0o700)
    world_root = root / "world-packages"
    registry = root / "fax-test-points-v1.json"
    reference = copy_reference_source(
        repository_root=Path.cwd(), destination=world_root / "official_fax_world"
    )
    assert reference.source_tree_hash == FAX_REFERENCE_V1_SOURCE_TREE_HASH
    templates = TournamentTemplatesConfigService(
        config_path=Path("config/tournament_templates/mvp_templates.json")
    )
    points = SeasonCategoryPointsService(templates, registry_path=registry)
    rows = points.initialize("2000/2001").categories
    baseline = {row.category: row.ranking_points_table for row in rows}
    for category, awards in FAX_2000_QUALIFICATION_V1.items():
        main = baseline[category]
        if (
            main["round_of_32"] != {"GOLD": 80, "PLATINUM": 140}[category]
            or main.keys() & awards.keys()
        ):
            raise ValueError("The reviewed generated Points fixture has changed")
        points.update("2000/2001", category, {**main, **awards})
    cal = PreAlphaFaxAcceptanceCalendarSource(
        template_service=templates,
        calendar_validation_service=SeasonCalendarService(
            template_service=templates,
            category_points_service=points,
        ),
    )
    world = WorldPackageRunAdapter(
        WorldPackageRegistryService(world_packages_root=world_root)
    )
    sources = PreAlphaFaxReferenceSourcePreviewService(world, cal)
    request = PreAlphaFaxReferenceRequest(
        display_name="Phase 11C Generated Four-Edition Witness",
        world_package_id=reference.world_id,
        seed=200001,
        target_pool_size=1000,
        opening_mode="native_v87.v1",
        opening_plan=fax_opening_plan(),
    )
    prepared = sources.prepared_sources(request)
    assert (
        prepared.preview.ready_to_materialize
        and prepared.preview.world_tour_edition_count == 80
    )
    proof = {
        key + "_document": digest_text(
            u_text(getattr(prepared, key).model_dump(mode="json"))
        )
        for key in ("world", "calendar")
    }
    if proof != {
        "calendar_document": "5e1a3a1d5d875c0875f83fafb01f024be3c88bdc3034128c29490f6fac2e1c94",
        "world_document": "e21077edc830ae636256f941e85495193d8065b7998c452625a5ce273df8418c",
    }:
        raise ValueError(
            "The selected source documents are not the reviewed generated fixture"
        )
    print("SOURCE", json.dumps(proof, sort_keys=True), flush=True)
    if source_only:
        return {"phase": "reviewed-sources-only", **proof}
    current = setup.create_neutral_setup(path, display_name=request.display_name)
    scope = {key: current[key] for key in ("run_id", "branch_id")}
    with closing(L5Store(path, run_id=scope["run_id"])) as store:

        def next_options():
            return dict(scope, expected_head=(current["head"], current["root"]))

        def saved(number):
            print(
                number, current["head"], current["root"], time.monotonic(), flush=True
            )

        saved(1)
        current = setup.admit_reviewed_sources(
            store,
            **next_options(),
            request=request,
            source_service=sources,
            expected_preview_fingerprint=prepared.preview.preview_fingerprint,
        )
        saved(2)
        current = setup.install_reviewed_packages(store, **next_options())
        saved(3)
        current = setup.generate_reviewed_population(store, **next_options())
        saved(4)
        tuning, reviews = EntryTuningConfig(), _reviews()
        current = setup.install_reviewed_four_edition_prestart_history(
            store,
            **next_options(),
            tuning=tuning,
            timing_reviews=reviews,
            expected_review_fingerprint=setup.prepare_four_edition_prestart_review_fingerprint(
                tuning, reviews
            ),
        )
        saved(5)
        for number, stage in enumerate(
            ("prestart_entry", "prestart_draw", "fresh_health", "opening_frame"), 6
        ):
            preview = getattr(setup, f"preview_reviewed_four_edition_{stage}")(
                store, **next_options()
            )
            current = getattr(setup, f"confirm_reviewed_four_edition_{stage}")(
                store,
                **next_options(),
                expected_review_fingerprint=preview["review_fingerprint"],
            )
            saved(number)
        assert store.db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
        assert not store.db.execute("PRAGMA foreign_key_check").fetchall()
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone()[0] == 0
    signed = {
        **proof,
        **scope,
        "frame_revision": current["head"],
        "frame_root": current["root"],
    }
    (root / "frame-review.json").write_text(
        json.dumps(signed, indent=2), encoding="utf-8"
    )
    with path.open("rb") as stream:
        return {
            **signed,
            "sha256": hashlib.file_digest(stream, "sha256").hexdigest(),
            "bytes": path.stat().st_size,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="A fresh local output directory")
    parser.add_argument(
        "--source-only",
        action="store_true",
        help="Check both source pins without building a career",
    )
    args = parser.parse_args()
    print(
        json.dumps(build(args.directory, source_only=args.source_only), sort_keys=True),
        flush=True,
    )


if __name__ == "__main__":
    main()
