"""Saved stages for the disposable FAX opening, using normal Package and Draft commands."""

from collections.abc import Callable
from dataclasses import dataclass

from beta_engine.application.fax_opening_history import (
    CALENDAR,
    EIGHT_MAIN,
    ELEVEN_NOTICE,
    OPENING_MAIN,
    FIRST_LIVE,
    FOLLOWING,
    SEVEN,
    following_plan,
    generate_history,
    opening_events,
)
from beta_engine.application.pre_alpha_fax_reference_opening import opening_plan_for
from beta_engine.application.run_edition_entry_timing import (
    RunEditionEntryTimingService,
)
from beta_engine.application.run_package_service import RunPackageService
from beta_engine.application.run_working_draft_service import RunWorkingDraftService
from beta_engine.infrastructure.db import SimulationPersistenceRepository
from beta_engine.infrastructure.db.initial_world_state import load_saved_initial_world
from beta_engine.infrastructure.db.player_lifecycle_state import load_saved_lifecycle
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from beta_engine.infrastructure.entry_config import load_entry_tuning_config


_FRESH_NATIVE = "Opening requires a fresh native v87 planned FAX copy"


def _native_turn_pro(world, branch):
    return (
        getattr(world, "initial_turn_pro", None)
        and world.initial_turn_pro.history_branch_id == branch
        and world.lifecycle_policy.policy_id == "fax-opening-native.v1"
    )


def _require_simultaneous_main(counts):
    if any(not counts[(eid, "main")] for eid in OPENING_MAIN[:2]):
        raise ValueError("Missing simultaneous YW36 Main submissions")


def _require_prestart_entries(counts, eid):
    # The first live edition has no prestart qualification window.
    windows = ("main",) if eid == FIRST_LIVE else ("main", "qualification")
    if any(not counts[(eid, kind)] for kind in windows):
        raise ValueError("Missing opening applications for one of the reviewed windows")


@dataclass
class FaxOpeningService:
    repository: SimulationPersistenceRepository
    id_factory: Callable[[str], str]

    def _load(self, scope, head):
        revision, packages, world, lives = self._saved_sources(scope, head)
        if len(lives) != 1:
            raise ValueError("Opening requires a fresh native v87 planned FAX copy")
        return revision, packages, world, lives[0]

    def _checked_revision(self, scope, head):
        state = self.repository.get_branch_revision_state(branch_id=scope["branch_id"])
        revision = state.saved_revision
        if (
            state.run_id != scope["run_id"]
            or revision.revision_id != head
            or revision.branch_id != scope["branch_id"]
            or state.working_draft.status != "clean"
        ):
            raise ValueError("FAX opening requires the exact clean Saved head")
        return revision


    def _saved_sources(self, scope, head):
        revision = self._checked_revision(scope, head)
        payload = revision.payload
        packages = load_saved_run_package_state(payload, **scope)
        world = load_saved_initial_world(payload, **scope)
        lives = load_saved_lifecycle(payload, **scope)
        if not packages or not opening_plan_for(packages, CALENDAR):
            raise ValueError(_FRESH_NATIVE)
        if not world or not lives or not _native_turn_pro(world, scope["branch_id"]):
            raise ValueError(_FRESH_NATIVE)
        return revision, packages, world, lives

    def _install(self, scope, head, doc, packages):
        owner = RunPackageService(self.repository)
        preview = owner.preview(**scope, document=doc)
        draft = self.repository.get_viewer_branch_working_draft(**scope)
        if (
            preview.saved_head_revision_id != head
            or draft.base_saved_revision_id != head
            or draft.status != "clean"
            or preview.current_state_fingerprint != packages.fingerprint
            or preview.draft_version != draft.draft_version
        ):
            raise ValueError("FAX opening changed while preparing source")
        return owner.confirm(
            **scope,
            document=doc,
            command_id=self.id_factory("fax-stage"),
            expected_head_revision_id=head,
            expected_draft_version=preview.draft_version,
            expected_state_fingerprint=preview.current_state_fingerprint,
            expected_preview_fingerprint=preview.preview_fingerprint,
        ).draft_version

    def _save(self, scope, version):
        return (
            RunWorkingDraftService(self.repository, self.id_factory)
            .save(**scope, expected_draft_version=version)
            .saved_revision
        )

    def history_four(self, **kwargs):
        return self.history(**kwargs, following=FOLLOWING)

    def history_eleven_notice(self, **kwargs):
        return self.history(**kwargs, following=ELEVEN_NOTICE)

    def history_eight_main(self, **kwargs):
        return self.history(**kwargs, following=EIGHT_MAIN)

    def history_seven(self, **kwargs):
        return self.history(**kwargs, following=SEVEN)

    @staticmethod
    def _check_history(following, counts, publications):
        if following == ELEVEN_NOTICE:
            _require_simultaneous_main(counts)
        publication = next(iter(publications.values()))
        for eid in publications:
            _require_prestart_entries(counts, eid)
        return publication

    def _stage_timings(self, scope, version, packages, life, following):
        owner = RunEditionEntryTimingService(RunPackageService(self.repository))
        for event, _, timing in opening_events(
            packages, life.week, following=following
        ):
            eid = event.event_id
            args = dict(**scope, event_id=eid, package_id=CALENDAR, timing=timing)
            preview = owner.preview(**args)
            if preview["draft_version"] != version:
                raise ValueError("Stale timing draft")
            receipt = owner.confirm(
                **args,
                command_id=self.id_factory("fax-timing"),
                expected_preview_fingerprint=preview["preview_fingerprint"],
                operator_label="FAX opening",
                audit_reason="Apply the approved dates and exact historical publication",
            )
            version = receipt["draft_version"]
        return version

    def history(self, *, run_id, branch_id, expected_revision_id, following=None):
        scope = {"run_id": run_id, "branch_id": branch_id}
        _, packages, world, life = self._load(scope, expected_revision_id)
        if len(packages.package_versions) != 2:
            raise ValueError("Opening history requires the initial two Packages")
        doc, publications, counts = generate_history(
            world, life, packages, load_entry_tuning_config(), following=following
        )
        publication = self._check_history(following, counts, publications)
        version = self._install(scope, expected_revision_id, doc, packages)
        version = self._stage_timings(scope, version, packages, life, following)
        saved = self._save(scope, version)
        return {
            "saved_revision_id": saved.revision_id,
            "publication": publication.fingerprint,
            "ranked": len(publication.rows),
            "publications": {eid: pub.fingerprint for eid, pub in publications.items()},
            "applications": {
                f"{eid}:{kind}": count for (eid, kind), count in counts.items()
            },
        }

    def draw(self, *, run_id, branch_id, expected_revision_id):
        from beta_engine.application.fax_opening_draw import build_draws

        scope = {"run_id": run_id, "branch_id": branch_id}
        rev, packages, world, life = self._load(scope, expected_revision_id)
        if len(packages.package_versions) != 3:
            raise ValueError("Need Saved opening history before Draw")
        doc = build_draws(rev.payload, packages, world, life)
        version = self._install(scope, expected_revision_id, doc, packages)
        saved = self._save(scope, version)
        return {
            "saved_revision_id": saved.revision_id,
            "source_fingerprint": doc.source_fingerprint,
        }

    def health(self, *, run_id, branch_id, expected_revision_id):
        from beta_engine.application.calendar_initial_health_service import (
            CalendarInitialHealthConfirmation,
            CalendarInitialHealthRequest,
            CalendarInitialHealthService,
        )

        scope = {"run_id": run_id, "branch_id": branch_id}
        _, packages, world, _ = self._load(scope, expected_revision_id)
        if len(packages.package_versions) != 4:
            raise ValueError("Save the opening Draws before preparing health")
        owner = CalendarInitialHealthService(self.repository)
        request = CalendarInitialHealthRequest(
            command_id=self.id_factory("fax-health"),
            expected_saved_head=expected_revision_id,
            expected_draft_version=self.repository.get_viewer_branch_working_draft(
                **scope
            ).draft_version,
            expected_population_fingerprint=world.fingerprint,
            audit_label="FAX opening",
            audit_reason="Explicit fresh health for the test population",
        )
        fp = owner.preview(**scope, request=request)["health_fingerprint"]
        proof = owner.confirm(
            **scope,
            confirmation=CalendarInitialHealthConfirmation(
                review=request, expected_health_fingerprint=fp
            ),
        )
        saved = (
            RunWorkingDraftService(self.repository, self.id_factory)
            .save_player_health(
                **scope,
                expected_draft_version=proof["draft_version"],
                expected_player_health_fingerprint=proof[
                    "health_component_fingerprint"
                ],
            )
            .saved_revision
        )
        return {"saved_revision_id": saved.revision_id, "health_fingerprint": fp}

    def native(self, *, run_id, branch_id, expected_revision_id):
        from beta_engine.application.fax_native_opening import stage_native_root

        return stage_native_root(
            self.repository,
            {"run_id": run_id, "branch_id": branch_id},
            expected_revision_id,
        )

    def play(self, *, run_id, branch_id, expected_revision_id):
        from beta_engine.application.fax_opening_play import play_opening

        scope = {"run_id": run_id, "branch_id": branch_id}
        rev, packages, world, life = self._load(scope, expected_revision_id)
        if following_plan(packages):
            raise ValueError("Continue the four-Edition copy through the native Tour")
        if len(packages.package_versions) != 4:
            raise ValueError("Save both Draws before playing the opening pair once")
        from beta_engine.infrastructure.db.calendar_tour import load_tour

        with self.repository._session_factory() as session:
            if load_tour(session, **scope) is not None:
                raise ValueError("Continue the existing native Tour with Next Slot")
        doc, summaries, w2 = play_opening(rev, packages, world, life)
        version = self._install(scope, expected_revision_id, doc, packages)
        saved = self._save(scope, version)
        return {
            "saved_revision_id": saved.revision_id,
            "official_fingerprint": w2.fingerprint,
            "editions": summaries,
        }

    def _opening_parent(self, rev, scope):
        parent = self.repository.get_branch_saved_revision(
            revision_id=rev.parent_revision_id
        )
        if not parent or parent.branch_id != scope["branch_id"]:
            raise ValueError("Missing opening source revision")
        return parent

    def _publication_parent(self, rev, scope, world, life):
        parent = self._opening_parent(rev, scope)
        source = load_saved_run_package_state(parent.payload, **scope)
        if not source or len(source.package_versions) != 4:
            raise ValueError("Changed opening population")
        if load_saved_initial_world(parent.payload, **scope) != world:
            raise ValueError("Changed opening population")
        if load_saved_lifecycle(parent.payload, **scope) != (life,):
            raise ValueError("Changed opening population")
        return parent, source

    def publication(self, *, run_id, branch_id, expected_revision_id):
        """Read the actual Saved publication after verifying deterministic replay against its parent."""
        from beta_engine.application.fax_opening_draw import require_document
        from beta_engine.application.fax_opening_play import RESULTS, play_opening

        scope = {"run_id": run_id, "branch_id": branch_id}
        rev, packages, world, life = self._load(scope, expected_revision_id)
        if len(packages.package_versions) != 5 or not rev.parent_revision_id:
            raise ValueError("Missing opening publication")
        parent, source = self._publication_parent(rev, scope, world, life)
        rows = {
            e.source_entity_id: e.payload
            for e in packages.entities
            if e.source_package_id == RESULTS
        }
        doc, _, w2 = play_opening(parent, source, world, life, replay=rows)
        require_document(packages, doc)
        return dict(
            saved_revision_id=rev.revision_id,
            official_fingerprint=w2.fingerprint,
            provenance=doc.provenance,
            **rows["official-w2"],
        )

    def prestart_review(self, *, run_id, branch_id, expected_revision_id):
        from beta_engine.application.fax_opening_review import review_following_editions

        scope = {"run_id": run_id, "branch_id": branch_id}
        rev, packages, world, lives = self._saved_sources(scope, expected_revision_id)
        if (
            lives[0].week.ordinal != 0
            or lives[0].source_initial_world_fingerprint != world.fingerprint
        ):
            raise ValueError("Missing the opening lifecycle for this FAX population")
        return {
            "schema_version": "fax_prestart_review.v1",
            **scope,
            "saved_revision_id": rev.revision_id,
            "editions": review_following_editions(packages, lives[0]),
        }
