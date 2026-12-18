"""Experimental native FAX setup. Replayable metadata, owned Packages and population, without sport.

The trust boundary is the locally supplied reviewed package adapters and an
operator-pinned Preview. L5 authenticates data against the bound revision
root; a digest alone does not establish historical or sporting approval.
"""

import json
import os
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from beta_engine.application.pre_alpha_fax_reference_opening import (
    OPENING_KEY,
    with_opening_plan,
)
from beta_engine.application.pre_alpha_fax_reference_source import (
    PreAlphaFaxReferenceRequest,
    PreAlphaFaxReferenceSourcePreviewService,
    PreparedFaxReferenceSources,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.new_run_package_snapshot import snapshot_new_run_packages
from beta_engine.domain.run_containers import (
    INITIAL_BRANCH_DISPLAY_NAME,
    WORKING_RUN_STATUS,
    normalize_run_display_name,
)
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.domain.saved_run_package_component import (
    RUN_PACKAGE_COMPONENT_KEY,
    load_saved_run_package_state,
)
from beta_engine.experiment_gen2.fax_setup_four_opening import (
    FOUR_FRAME_PHASE,
    FOUR_HEALTH_PHASE,
    reviewed_health_receipt,
)
from beta_engine.experiment_gen2.l5store import (
    FAX_SETUP_CREATION,
    FAX_SETUP_FOUR_FRESH_HEALTH,
    FAX_SETUP_FOUR_PRESTART_DRAW,
    FAX_SETUP_FOUR_PRESTART_ENTRY,
    FAX_SETUP_FOUR_PRESTART_HISTORY,
    FAX_SETUP_FRESH_HEALTH,
    FAX_SETUP_PACKAGES,
    FAX_SETUP_POPULATION,
    FAX_SETUP_PRESTART_DRAW,
    FAX_SETUP_PRESTART_ENTRY,
    FAX_SETUP_PRESTART_HISTORY,
    FAX_SETUP_SCHEMA,
    FAX_SETUP_SOURCES,
    HEADER_L5,
    L5Store,
    digest_text,
)
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text

_NO_PLAY = "reviewed_sources_are_not_sporting_authority"
_COMMAND = "review_world_calendar.v1"
_INSTALL = "install_reviewed_world_calendar.v1"
_ORIGIN = "fax_setup_origin"
# The experimental origin's inert v1 time frame is data, not a future default.
_V1_TIME_FRAME = RunCalendar(61, 37, 2000, 50, schema_version="run_calendar.v1")


def _origin(name):
    name = normalize_run_display_name(name)
    identity = digest_text(u_text({"schema": FAX_SETUP_SCHEMA, "display_name": name}))[
        :32
    ]
    return {
        "schema_version": FAX_SETUP_SCHEMA,
        "display_name": name,
        "run_id": f"run-{identity}",
        "branch_id": f"branch-{identity}",
        "viewer_branch_id": f"branch-{identity}",
        "branch_status": "active",
        "initial_revision_id": f"saved-revision-{identity}",
        "branch_display_name": INITIAL_BRANCH_DISPLAY_NAME,
        "run_status": WORKING_RUN_STATUS,
        "time_frame": _V1_TIME_FRAME.to_metadata(),
    }


def _header(origin, *, parent=None, receipt=None):
    before = parent is None
    run, branch = origin["run_id"], origin["branch_id"]
    kind = FAX_SETUP_CREATION if before else FAX_SETUP_SOURCES
    origin_digest = digest_text(u_text(origin))
    difference = {"kind": kind, _ORIGIN: origin_digest}
    if before:
        rid = origin["initial_revision_id"]
        components, steps, phase = {}, [], "neutral"
    else:
        step = digest_text(u_text(receipt))
        rid = f"saved-revision-{step[:32]}"
        difference["source_review"] = step
        components = {k: receipt[k] for k in ("world_document", "calendar_document")}
        steps, phase = [step], "reviewed_sources_only"
    summary = {"phase": phase, "activation": _NO_PLAY}
    header = {
        "format": HEADER_L5,
        "payload_schema_version": FAX_SETUP_SCHEMA,
        "run_id": run,
        "branch_id": branch,
        "sporting_branch_id": branch,
        "revision_id": rid,
        "sequence": 1 if before else 2,
        "kind": kind,
        "parent_revision_id": None if before else parent[0],
        "parent_root": None if before else parent[1],
        "top": {_ORIGIN: origin_digest},
        "components": components,
        "steps": steps,
        "summary": digest_text(u_text(summary)),
        "change_summary": difference,
        "tour_fingerprint": None,
        "checkpoint_fingerprint": None,
    }
    return header, summary


@contextmanager
def _write(store):
    store.assert_same_file()
    store.db.execute("BEGIN IMMEDIATE")
    try:
        yield
        store.assert_same_file()
        store.db.execute("COMMIT")
    except BaseException:
        if store.db.in_transaction:
            store.db.execute("ROLLBACK")
        raise


def _unused(target):
    for suffix in ("", "-journal", "-wal", "-shm"):
        path = target.with_name(target.name + suffix)
        if os.path.lexists(path):
            raise FileExistsError(path)


def create_neutral_setup(target: Path, *, display_name: str):
    """Create one neutral Saved revision on a fresh isolated database."""
    target = target.absolute()
    _unused(target)
    origin = _origin(display_name)
    run, branch = origin["run_id"], origin["branch_id"]
    with TemporaryDirectory(dir=target.parent, prefix=".gen2-fax-setup-") as work:
        staging = Path(work) / "setup.sqlite"
        with closing(L5Store(staging, create=True, run_id=run)) as store:
            with _write(store):
                header, summary = _header(origin)
                store.put_blob(u_text(origin))
                store.put_blob(u_text(summary))
                root = store.put_revision(header)
                store.move_branch(run, branch, header["revision_id"], root)
            result = audit_setup(store, run, branch)
            if store.db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise G2IntegrityError("Invalid new native FAX setup SQLite file")
        _unused(target)
        os.link(staging, target)
    return {**result, "run_id": run, "branch_id": branch}


def _request(value):
    return PreAlphaFaxReferenceRequest.model_validate_json(u_text(value))


def _verified_preview(request, world, calendar, *, expected):
    if request.opening_mode != "native_v87.v1" or request.finals_plan is not None:
        raise ValueError("Expected reviewed opening v87 without a Finals plan")
    if request.world_package_id != world.package_id:
        raise ValueError("Reviewed World does not match the setup request")
    source_provenance = dict(calendar.provenance)
    if source_provenance.pop(OPENING_KEY, None) != request.opening_plan:
        raise ValueError("Reviewed Calendar does not match the pinned opening plan")
    raw_calendar = calendar.model_copy(update={"provenance": source_provenance})
    if with_opening_plan(world, raw_calendar, request.opening_plan) != calendar:
        raise ValueError("Reviewed Calendar does not rebuild exactly")
    preview = PreAlphaFaxReferenceSourcePreviewService._preview_from_documents(
        request, world, calendar
    )
    if not preview.ready_to_materialize:
        raise ValueError("Reviewed sources have incomplete Edition or point authority")
    if preview.preview_fingerprint != expected:
        raise G2ConflictError("Reviewed FAX source Preview changed")
    return preview


def _source_receipt(origin, parent, request, world, calendar, preview):
    return {
        "command": _COMMAND,
        "run_id": origin["run_id"],
        "branch_id": origin["branch_id"],
        "expected_parent": list(parent),
        "request": request.model_dump(mode="json"),
        "world_document": digest_text(u_text(world.model_dump(mode="json"))),
        "calendar_document": digest_text(u_text(calendar.model_dump(mode="json"))),
        "preview_fingerprint": preview.preview_fingerprint,
    }


def _require_pinned_head(expected_head):
    if (
        not isinstance(expected_head, tuple)
        or len(expected_head) != 2
        or any(not isinstance(value, str) or not value for value in expected_head)
    ):
        raise ValueError("A pinned Saved revision and root are required")


def admit_reviewed_sources(
    store,
    *,
    run_id,
    branch_id,
    expected_head,
    request,
    source_service: PreAlphaFaxReferenceSourcePreviewService,
    expected_preview_fingerprint,
):
    """Save exact reviewed documents from the supplied local source adapters."""
    _require_pinned_head(expected_head)
    before = audit_setup(store, run_id, branch_id, expected_head=expected_head)
    if before["steps"] != 0:
        raise G2ConflictError(
            "The neutral FAX setup already has a reviewed source child"
        )
    request = _request(request.model_dump(mode="json"))
    origin = before["origin"]
    if request.display_name != origin["display_name"]:
        raise ValueError("Source request belongs to another neutral Run")
    prepared = source_service.prepared_sources(request)
    # Detach nested mutable package JSON and re-check the very bytes being saved.
    world, calendar = (
        CanonicalPackageDocument.model_validate_json(
            u_text(doc.model_dump(mode="json"))
        )
        for doc in (prepared.world, prepared.calendar)
    )
    preview = _verified_preview(
        request, world, calendar, expected=expected_preview_fingerprint
    )
    parent = (before["head"], before["root"])
    receipt = _source_receipt(origin, parent, request, world, calendar, preview)
    with _write(store):
        audit_setup(store, run_id, branch_id, expected_head=parent)
        for doc in (world, calendar):
            store.put_blob(u_text(doc.model_dump(mode="json")))
        store.put_blob(u_text(receipt))
        header, summary = _header(origin, parent=parent, receipt=receipt)
        store.put_blob(u_text(summary))
        head, root = header["revision_id"], store.put_revision(header)
        store.move_branch(run_id, branch_id, head, root, expected=parent)
        return audit_setup(store, run_id, branch_id, expected_head=(head, root))


def _json_blob(store, digest):
    text = store.get_blob(digest)
    value = json.loads(text)
    if u_text(value) != text:
        raise G2IntegrityError("Non-canonical native FAX setup blob")
    return value


def _reviewed_documents(store, components):
    return tuple(
        CanonicalPackageDocument.model_validate_json(
            u_text(_json_blob(store, components[key]))
        )
        for key in ("world_document", "calendar_document")
    )


def _installed_projection(origin, parent, source, documents):
    state = snapshot_new_run_packages(
        documents,
        origin["run_id"],
        origin["branch_id"],
        sort_versions=True,
    )
    component = {
        "fingerprint": state.fingerprint,
        "state": state.model_dump(mode="json"),
    }
    component_digest = digest_text(u_text(component))
    receipt = {
        "command": _INSTALL,
        "run_id": state.run_id,
        "branch_id": state.branch_id,
        "expected_parent": list(parent),
        "source_review": source["steps"][0],
        RUN_PACKAGE_COMPONENT_KEY: component_digest,
        "package_state_fingerprint": state.fingerprint,
    }
    receipt_digest = digest_text(u_text(receipt))
    summary = {"phase": "reviewed_packages_installed", "activation": _NO_PLAY}
    header = {
        **source,
        "revision_id": f"saved-revision-{receipt_digest[:32]}",
        "sequence": 3,
        "parent_revision_id": parent[0],
        "parent_root": parent[1],
        "kind": FAX_SETUP_PACKAGES,
        "components": {
            **source["components"],
            RUN_PACKAGE_COMPONENT_KEY: component_digest,
        },
        "steps": [receipt_digest],
        "summary": digest_text(u_text(summary)),
        "change_summary": {
            "kind": FAX_SETUP_PACKAGES,
            _ORIGIN: source["top"][_ORIGIN],
            "package_install": receipt_digest,
        },
    }
    return header, summary, receipt, component


def install_reviewed_packages(store, *, run_id, branch_id, expected_head):
    """Install exactly the strict packages reviewed on the current source Saved child."""
    _require_pinned_head(expected_head)
    before = audit_setup(store, run_id, branch_id, expected_head=expected_head)
    if before["steps"] != 1:
        raise G2ConflictError(
            "Package installation requires the Reviewed Sources Saved child"
        )
    source = store.read_header(run_id, *expected_head)
    documents = _reviewed_documents(store, source["components"])
    header, summary, receipt, component = _installed_projection(
        before["origin"],
        expected_head,
        source,
        documents,
    )
    with _write(store):
        audit_setup(store, run_id, branch_id, expected_head=expected_head)
        for value in (component, receipt, summary):
            store.put_blob(u_text(value))
        head, root = header["revision_id"], store.put_revision(header)
        store.move_branch(run_id, branch_id, head, root, expected=expected_head)
        return audit_setup(store, run_id, branch_id, expected_head=(head, root))


def _population_projection(
    origin, parent, package_header, request, packages, *, runtime
):
    from beta_engine.experiment_gen2 import fax_setup_population

    components, receipt = fax_setup_population.build_initial_population(
        origin,
        parent,
        packages,
        request,
        recorded_runtime=runtime,
    )
    additions = {key: digest_text(u_text(value)) for key, value in components.items()}
    receipt["package_install"] = package_header["steps"][0]
    receipt["population_components"] = additions
    receipt_digest = digest_text(u_text(receipt))
    summary = {"phase": "v87_population_prepared", "activation": _NO_PLAY}
    header = {
        **package_header,
        "revision_id": f"saved-revision-{receipt_digest[:32]}",
        "sequence": 4,
        "parent_revision_id": parent[0],
        "parent_root": parent[1],
        "kind": FAX_SETUP_POPULATION,
        "components": {**package_header["components"], **additions},
        "steps": [receipt_digest],
        "summary": digest_text(u_text(summary)),
        "change_summary": {
            "kind": FAX_SETUP_POPULATION,
            _ORIGIN: package_header["top"][_ORIGIN],
            "v87_population": receipt_digest,
        },
    }
    return header, summary, receipt, components


def _package_state(component, *, run_id, branch_id):
    return load_saved_run_package_state(
        {"content": {RUN_PACKAGE_COMPONENT_KEY: component}},
        run_id=run_id,
        branch_id=branch_id,
    )


def generate_reviewed_population(store, *, run_id, branch_id, expected_head):
    """Save only v87 InitialWorld/Lifecycle for the authenticated installed Packages."""
    from beta_engine.experiment_gen2 import fax_setup_population

    _require_pinned_head(expected_head)
    before = audit_setup(store, run_id, branch_id, expected_head=expected_head)
    if before["steps"] != 2:
        raise G2ConflictError("Population requires the Installed Packages Saved child")
    package_header = store.read_header(run_id, *expected_head)
    source = store.read_header(
        run_id, package_header["parent_revision_id"], package_header["parent_root"]
    )
    request = _request(_json_blob(store, source["steps"][0])["request"])
    packages = _package_state(
        _json_blob(store, package_header["components"][RUN_PACKAGE_COMPONENT_KEY]),
        run_id=run_id,
        branch_id=branch_id,
    )
    header, summary, receipt, components = _population_projection(
        before["origin"],
        expected_head,
        package_header,
        request,
        packages,
        runtime=fax_setup_population.python_runtime(),
    )
    with _write(store):
        audit_setup(store, run_id, branch_id, expected_head=expected_head)
        for value in (summary, receipt, *components.values()):
            store.put_blob(u_text(value))
        head, root = header["revision_id"], store.put_revision(header)
        store.move_branch(run_id, branch_id, head, root, expected=expected_head)
        return audit_setup(store, run_id, branch_id, expected_head=(head, root))


def prepare_prestart_review_fingerprint(tuning, timing_reviews):
    """Give the operator the exact typed prestart configuration to confirm."""
    from beta_engine.experiment_gen2.fax_setup_prestart import freeze_inputs

    return digest_text(u_text(freeze_inputs(tuning, timing_reviews)))


def prepare_four_edition_prestart_review_fingerprint(tuning, timing_reviews):
    """Review the separately versioned exact stock four-Edition configuration."""
    from beta_engine.experiment_gen2.fax_setup_prestart import (
        freeze_four_edition_inputs,
    )

    return digest_text(u_text(freeze_four_edition_inputs(tuning, timing_reviews)))


def _prestart_projection(
    origin, parent, population, packages, components, sources, inputs
):
    from beta_engine.experiment_gen2.fax_setup_prestart import installed_history

    component, receipt = installed_history(
        origin, parent, packages, components, sources, inputs
    )
    receipt["population_step"] = population["steps"][0]
    receipt_digest = digest_text(u_text(receipt))
    following = "following_plan_fingerprint" in receipt
    kind = FAX_SETUP_FOUR_PRESTART_HISTORY if following else FAX_SETUP_PRESTART_HISTORY
    phase = (
        "reviewed_four_edition_prestart_history_installed"
        if following
        else "reviewed_prestart_history_installed"
    )
    summary = {"phase": phase, "activation": _NO_PLAY}
    header = {
        **population,
        "revision_id": f"saved-revision-{receipt_digest[:32]}",
        "sequence": 5,
        "parent_revision_id": parent[0],
        "parent_root": parent[1],
        "kind": kind,
        "components": {
            **population["components"],
            RUN_PACKAGE_COMPONENT_KEY: receipt[RUN_PACKAGE_COMPONENT_KEY],
        },
        "steps": [receipt_digest],
        "summary": digest_text(u_text(summary)),
        "change_summary": {
            "kind": kind,
            _ORIGIN: population["top"][_ORIGIN],
            "prestart_history": receipt_digest,
        },
    }
    return header, summary, receipt, component


def install_reviewed_prestart_history(
    store,
    *,
    run_id,
    branch_id,
    expected_head,
    tuning,
    timing_reviews,
    expected_review_fingerprint,
):
    """Install only reviewed W1 prestart History and historical Edition bindings."""
    from beta_engine.experiment_gen2.fax_setup_prestart import freeze_inputs

    _require_pinned_head(expected_head)
    return _install_prestart_history(
        store,
        run_id,
        branch_id,
        expected_head,
        freeze_inputs(tuning, timing_reviews),
        expected_review_fingerprint,
    )


def install_reviewed_four_edition_prestart_history(
    store,
    *,
    run_id,
    branch_id,
    expected_head,
    tuning,
    timing_reviews,
    expected_review_fingerprint,
):
    """Save only the exact, separately reviewed stock four-Edition History."""
    from beta_engine.experiment_gen2.fax_setup_prestart import (
        freeze_four_edition_inputs,
    )

    return _install_prestart_history(
        store,
        run_id,
        branch_id,
        expected_head,
        freeze_four_edition_inputs(tuning, timing_reviews),
        expected_review_fingerprint,
    )


def _install_prestart_history(
    store,
    run_id,
    branch_id,
    expected_head,
    inputs,
    expected_review_fingerprint,
):
    _require_pinned_head(expected_head)
    if digest_text(u_text(inputs)) != expected_review_fingerprint:
        raise G2ConflictError("Reviewed FAX prestart configuration changed")
    before = audit_setup(store, run_id, branch_id, expected_head=expected_head)
    if before["steps"] != 3:
        raise G2ConflictError(
            "Prestart History requires the v87 Population Saved child"
        )
    chain = store.authenticated_lineage(run_id, branch_id, expected_head=expected_head)
    population, _, source, _ = (row[2] for row in chain)
    source_receipt = _json_blob(store, source["steps"][0])
    request = _request(source_receipt["request"])
    world, calendar = _reviewed_documents(store, source["components"])
    preview = _verified_preview(
        request, world, calendar, expected=source_receipt["preview_fingerprint"]
    )
    sources = PreparedFaxReferenceSources(
        world=world, calendar=calendar, preview=preview
    )
    packages = _package_state(
        _json_blob(store, population["components"][RUN_PACKAGE_COMPONENT_KEY]),
        run_id=run_id,
        branch_id=branch_id,
    )
    components = {
        key: _json_blob(store, population["components"][key])
        for key in ("initial_world", "player_lifecycle")
    }
    header, summary, receipt, installed = _prestart_projection(
        before["origin"],
        expected_head,
        population,
        packages,
        components,
        sources,
        inputs,
    )
    with _write(store):
        audit_setup(store, run_id, branch_id, expected_head=expected_head)
        for value in (summary, receipt, installed, inputs):
            store.put_blob(u_text(value))
        head, root = header["revision_id"], store.put_revision(header)
        store.move_branch(run_id, branch_id, head, root, expected=expected_head)
        return audit_setup(store, run_id, branch_id, expected_head=(head, root))


def _entry_projection(origin, parent, history, packages, lifecycle_component):
    from beta_engine.application.fax_opening_history import following_plan
    from beta_engine.application.fax_prestart_entry_proposal import (
        propose_fax_prestart_entry,
    )
    from beta_engine.domain.players.saved_week_state import _parse_lifecycle_json
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.experiment_gen2.fax_setup_prestart import _FOLLOWING_FINGERPRINT

    plan = following_plan(packages)
    four = history["kind"] == FAX_SETUP_FOUR_PRESTART_HISTORY
    if four:
        if canonical_hash(plan) != _FOLLOWING_FINGERPRINT:
            raise G2IntegrityError(
                "Four-Edition Entry requires the exact reviewed FOLLOWING History"
            )
    elif history["kind"] != FAX_SETUP_PRESTART_HISTORY or plan is not None:
        raise G2IntegrityError("Reviewed FAX Entry setup supports only the W1 contract")
    (life,) = lifecycle_component["states"]
    lifecycle = _parse_lifecycle_json(u_text(life))
    result = propose_fax_prestart_entry(packages, lifecycle, clock=_V1_TIME_FRAME)
    components = {
        **result.components,
        RUN_PACKAGE_COMPONENT_KEY: {
            "fingerprint": result.packages.fingerprint,
            "state": result.packages.model_dump(mode="json"),
        },
    }
    fingerprints = {key: digest_text(u_text(body)) for key, body in components.items()}
    review = {
        "schema": (
            "fax_setup_four_prestart_entry_review.v1"
            if four
            else "fax_setup_prestart_entry_review.v1"
        ),
        "run_id": origin["run_id"],
        "branch_id": origin["branch_id"],
        "parent": list(parent),
        "history_step": history["steps"][0],
        "lifecycle": history["components"]["player_lifecycle"],
        "components": fingerprints,
        "slots": len(result.resolutions),
        "verdicts": sum(
            len(resolution.slot.decisions) for resolution in result.resolutions
        ),
    }
    if four:
        review["following_plan_fingerprint"] = _FOLLOWING_FINGERPRINT
    fingerprint = digest_text(u_text(review))
    receipt = {
        "command": (
            "confirm_reviewed_four_prestart_entry.v1"
            if four
            else "confirm_reviewed_prestart_entry.v1"
        ),
        "review": review,
        "review_fingerprint": fingerprint,
    }
    receipt_digest = digest_text(u_text(receipt))
    kind = FAX_SETUP_FOUR_PRESTART_ENTRY if four else FAX_SETUP_PRESTART_ENTRY
    phase = (
        "reviewed_four_edition_prestart_entry_confirmed"
        if four
        else "reviewed_prestart_entry_confirmed"
    )
    summary = {"phase": phase, "activation": _NO_PLAY}
    header = {
        **history,
        "revision_id": f"saved-revision-{receipt_digest[:32]}",
        "sequence": 6,
        "parent_revision_id": parent[0],
        "parent_root": parent[1],
        "kind": kind,
        "components": {**history["components"], **fingerprints},
        "steps": [receipt_digest],
        "summary": digest_text(u_text(summary)),
        "change_summary": {
            "kind": kind,
            _ORIGIN: history["top"][_ORIGIN],
            "prestart_entry": receipt_digest,
        },
    }
    return header, summary, receipt, components


def _reviewed_entry(store, run_id, branch_id, expected_head, *, four=False):
    _require_pinned_head(expected_head)
    owned = audit_setup(store, run_id, branch_id, expected_head=expected_head)
    if owned["steps"] != 4:
        raise G2ConflictError(
            "Reviewed FAX Entry requires the prestart History Saved child"
        )
    phase = (
        "reviewed_four_edition_prestart_history_installed"
        if four
        else "reviewed_prestart_history_installed"
    )
    if owned["phase"] != phase:
        raise G2ConflictError("Reviewed FAX Entry API requires its exact History mode")
    history = store.read_header(run_id, *expected_head)
    package = _package_state(
        _json_blob(store, history["components"][RUN_PACKAGE_COMPONENT_KEY]),
        run_id=run_id,
        branch_id=branch_id,
    )
    return _entry_projection(
        owned["origin"],
        expected_head,
        history,
        package,
        _json_blob(store, history["components"]["player_lifecycle"]),
    )


def preview_reviewed_prestart_entry(store, *, run_id, branch_id, expected_head):
    """Review the entire exact owned W1 validation set, without writing."""
    _, _, receipt, _ = _reviewed_entry(store, run_id, branch_id, expected_head)
    return {**receipt["review"], "review_fingerprint": receipt["review_fingerprint"]}


def confirm_reviewed_prestart_entry(
    store,
    *,
    run_id,
    branch_id,
    expected_head,
    expected_review_fingerprint,
):
    """Save only the exact pending review; this is not sporting activation."""
    return _confirm_prestart_entry(
        store,
        run_id,
        branch_id,
        expected_head,
        expected_review_fingerprint,
        four=False,
    )


def preview_reviewed_four_edition_prestart_entry(
    store,
    *,
    run_id,
    branch_id,
    expected_head,
):
    """Review all historical applications in exact four-Edition History."""
    _, _, receipt, _ = _reviewed_entry(
        store, run_id, branch_id, expected_head, four=True
    )
    return {**receipt["review"], "review_fingerprint": receipt["review_fingerprint"]}


def confirm_reviewed_four_edition_prestart_entry(
    store,
    *,
    run_id,
    branch_id,
    expected_head,
    expected_review_fingerprint,
):
    """Save only reviewed prestart Entry; do not adopt Draws or enable play."""
    return _confirm_prestart_entry(
        store,
        run_id,
        branch_id,
        expected_head,
        expected_review_fingerprint,
        four=True,
    )


def _confirm_prestart_entry(
    store,
    run_id,
    branch_id,
    expected_head,
    expected_review_fingerprint,
    *,
    four,
):
    header, summary, receipt, components = _reviewed_entry(
        store,
        run_id,
        branch_id,
        expected_head,
        four=four,
    )
    if expected_review_fingerprint != receipt["review_fingerprint"]:
        raise G2ConflictError("Reviewed FAX Entry evidence changed")
    with _write(store):
        audit_setup(store, run_id, branch_id, expected_head=expected_head)
        for value in (summary, receipt, *components.values()):
            store.put_blob(u_text(value))
        head, root = header["revision_id"], store.put_revision(header)
        store.move_branch(run_id, branch_id, head, root, expected=expected_head)
        return audit_setup(store, run_id, branch_id, expected_head=(head, root))


def _draw_projection(origin, parent, entry, population, evidence):
    from beta_engine.application.fax_prestart_draw_proposal import (
        propose_fax_prestart_draw,
    )
    from beta_engine.domain.run_packages import canonical_hash

    four = entry["kind"] == FAX_SETUP_FOUR_PRESTART_ENTRY
    if not four and entry["kind"] != FAX_SETUP_PRESTART_ENTRY:
        raise G2IntegrityError("Reviewed FAX Draw requires its exact Entry mode")
    scope = {"run_id": origin["run_id"], "branch_id": origin["branch_id"]}
    clock = RunCalendar.from_metadata(origin["time_frame"])
    payload = {
        "run": {
            "run_id": scope["run_id"],
            "display_name": origin["display_name"],
            "status": origin["run_status"],
            "viewer_branch_id": origin["viewer_branch_id"],
            "run_calendar": origin["time_frame"],
            "timeline_start_season": clock.start_year,
            "timeline_end_season": clock.start_year + clock.season_count - 1,
        },
        "branch": {
            "branch_id": scope["branch_id"],
            "display_name": origin["branch_display_name"],
            "status": origin["branch_status"],
            "forked_from_branch_id": None,
            "forked_from_saved_revision_id": None,
        },
        "content": {**population, **evidence},
    }
    # This prefix has no forks, edits of local IDs, deletions or other allocator.
    # Derive the high-water from the authenticated applied source versions;
    # the proposal independently verifies row count and contiguous local IDs.
    versions = evidence[RUN_PACKAGE_COMPONENT_KEY]["state"]["package_versions"]
    high_water = sum(len(version["applied_entity_ids"]) for version in versions)
    input_fp = canonical_hash(payload)
    proposal = propose_fax_prestart_draw(
        payload,
        **scope,
        expected_payload_fingerprint=input_fp,
        expected_last_allocated_id=high_water,
    )
    output = proposal.package_component()
    output_digest = digest_text(u_text(output))
    review = {
        "schema": (
            "fax_setup_four_prestart_draw_review.v1"
            if four
            else "fax_setup_prestart_draw_review.v1"
        ),
        **scope,
        "parent": list(parent),
        "entry_step": entry["steps"][0],
        "source_payload_fingerprint": input_fp,
        "expected_last_allocated_id": high_water,
        "draw_source_fingerprint": proposal.document.source_fingerprint,
        "draw_entities": len(proposal.document.entities),
        RUN_PACKAGE_COMPONENT_KEY: output_digest,
    }
    if four:
        from beta_engine.experiment_gen2.fax_setup_four_draw import (
            review_four_draw_document,
        )

        review.update(review_four_draw_document(proposal, clock))
    receipt = {
        "command": (
            "confirm_reviewed_four_prestart_draw.v1"
            if four
            else "confirm_reviewed_prestart_draw.v1"
        ),
        "review": review,
        "review_fingerprint": digest_text(u_text(review)),
    }
    receipt_digest = digest_text(u_text(receipt))
    kind = FAX_SETUP_FOUR_PRESTART_DRAW if four else FAX_SETUP_PRESTART_DRAW
    phase = (
        "reviewed_four_edition_prestart_draw_confirmed"
        if four
        else "reviewed_prestart_draw_confirmed"
    )
    summary = {"phase": phase, "activation": _NO_PLAY}
    header = {
        **entry,
        "revision_id": f"saved-revision-{receipt_digest[:32]}",
        "sequence": 7,
        "parent_revision_id": parent[0],
        "parent_root": parent[1],
        "kind": kind,
        "components": {**entry["components"], RUN_PACKAGE_COMPONENT_KEY: output_digest},
        "steps": [receipt_digest],
        "summary": digest_text(u_text(summary)),
        "change_summary": {
            "kind": kind,
            _ORIGIN: entry["top"][_ORIGIN],
            "prestart_draw": receipt_digest,
        },
    }
    return header, summary, receipt, output


def _reviewed_draw(store, run_id, branch_id, expected_head, *, four=False):
    from beta_engine.domain.tournaments.saved_application_validation_slots import (
        APPLICATION_VALIDATION_SLOT_COMPONENT_KEY,
    )
    from beta_engine.domain.tournaments.saved_run_entry_decision_slots import (
        RUN_ENTRY_DECISION_SLOT_COMPONENT_KEY,
    )
    from beta_engine.domain.tournaments.saved_tournament_application_submissions import (
        TOURNAMENT_APPLICATION_SUBMISSION_COMPONENT_KEY,
    )

    _require_pinned_head(expected_head)
    owned = audit_setup(store, run_id, branch_id, expected_head=expected_head)
    if owned["steps"] != 5:
        raise G2ConflictError(
            "Reviewed FAX Draw requires the completed prestart Entry Saved child"
        )
    phase = (
        "reviewed_four_edition_prestart_entry_confirmed"
        if four
        else "reviewed_prestart_entry_confirmed"
    )
    if owned["phase"] != phase:
        raise G2ConflictError("Reviewed FAX Draw API requires its exact Entry mode")
    entry = store.read_header(run_id, *expected_head)
    population = {
        key: _json_blob(store, entry["components"][key])
        for key in ("initial_world", "player_lifecycle")
    }
    evidence = {
        key: _json_blob(store, entry["components"][key])
        for key in (
            RUN_PACKAGE_COMPONENT_KEY,
            APPLICATION_VALIDATION_SLOT_COMPONENT_KEY,
            RUN_ENTRY_DECISION_SLOT_COMPONENT_KEY,
            TOURNAMENT_APPLICATION_SUBMISSION_COMPONENT_KEY,
        )
    }
    return _draw_projection(owned["origin"], expected_head, entry, population, evidence)


def preview_reviewed_prestart_draw(store, *, run_id, branch_id, expected_head):
    """Review the exact W1 Draw Package; do not Save or activate it."""
    _, _, receipt, _ = _reviewed_draw(store, run_id, branch_id, expected_head)
    return {**receipt["review"], "review_fingerprint": receipt["review_fingerprint"]}


def confirm_reviewed_prestart_draw(
    store, *, run_id, branch_id, expected_head, expected_review_fingerprint
):
    """Save only the exact reviewed Draw Package in a new setup revision."""
    return _confirm_prestart_draw(
        store,
        run_id,
        branch_id,
        expected_head,
        expected_review_fingerprint,
        four=False,
    )


def preview_reviewed_four_edition_prestart_draw(
    store,
    *,
    run_id,
    branch_id,
    expected_head,
):
    """Review the W1 Draws and unassigned later fields; this authorizes no play."""
    _, _, receipt, _ = _reviewed_draw(
        store, run_id, branch_id, expected_head, four=True
    )
    return {**receipt["review"], "review_fingerprint": receipt["review_fingerprint"]}


def confirm_reviewed_four_edition_prestart_draw(
    store,
    *,
    run_id,
    branch_id,
    expected_head,
    expected_review_fingerprint,
):
    """Save only the exact four-Edition proposal, without adoption or activation."""
    return _confirm_prestart_draw(
        store,
        run_id,
        branch_id,
        expected_head,
        expected_review_fingerprint,
        four=True,
    )


def _confirm_prestart_draw(
    store,
    run_id,
    branch_id,
    expected_head,
    expected_review_fingerprint,
    *,
    four,
):
    header, summary, receipt, component = _reviewed_draw(
        store, run_id, branch_id, expected_head, four=four
    )
    if expected_review_fingerprint != receipt["review_fingerprint"]:
        raise G2ConflictError("Reviewed FAX Draw evidence changed")
    with _write(store):
        audit_setup(store, run_id, branch_id, expected_head=expected_head)
        for value in (summary, receipt, component):
            store.put_blob(u_text(value))
        head, root = header["revision_id"], store.put_revision(header)
        store.move_branch(run_id, branch_id, head, root, expected=expected_head)
        return audit_setup(store, run_id, branch_id, expected_head=(head, root))


def _health_projection(origin, parent, draw, population, *, four_draw_receipt=None):
    from beta_engine.experiment_gen2.fax_setup_health import HEALTH, prepare_health

    component, receipt = prepare_health(origin, parent, draw, population)
    kind = FAX_SETUP_FRESH_HEALTH
    phase = "fresh_opening_health_confirmed"
    if draw["kind"] == FAX_SETUP_FOUR_PRESTART_DRAW:
        receipt = reviewed_health_receipt(draw, four_draw_receipt, receipt)
        kind, phase = FAX_SETUP_FOUR_FRESH_HEALTH, FOUR_HEALTH_PHASE
    elif draw["kind"] != FAX_SETUP_PRESTART_DRAW or four_draw_receipt is not None:
        raise G2IntegrityError("Fresh FAX Health requires its exact reviewed Draw mode")
    receipt_digest = digest_text(u_text(receipt))
    summary = {"phase": phase, "activation": _NO_PLAY}
    header = {
        **draw,
        "revision_id": f"saved-revision-{receipt_digest[:32]}",
        "sequence": 8,
        "parent_revision_id": parent[0],
        "parent_root": parent[1],
        "kind": kind,
        "components": {**draw["components"], HEALTH: receipt["review"][HEALTH]},
        "steps": [receipt_digest],
        "summary": digest_text(u_text(summary)),
        "change_summary": {
            "kind": kind,
            _ORIGIN: draw["top"][_ORIGIN],
            "fresh_opening_health": receipt_digest,
        },
    }
    return header, summary, receipt, component


def _reviewed_health(store, run_id, branch_id, expected_head, *, four=False):
    _require_pinned_head(expected_head)
    owned = audit_setup(store, run_id, branch_id, expected_head=expected_head)
    if owned["steps"] != 6:
        raise G2ConflictError(
            "Fresh FAX Health requires the reviewed prestart Draw Saved child"
        )
    phase = (
        "reviewed_four_edition_prestart_draw_confirmed" if four
        else "reviewed_prestart_draw_confirmed"
    )
    if owned["phase"] != phase:
        if not four:
            raise G2ConflictError("Four-Edition setup ends at reviewed prestart Draw in the pair endpoint")
        raise G2ConflictError("Four-Edition Health requires the distinct four-Edition reviewed Draw")
    draw = store.read_header(run_id, *expected_head)
    population = {
        key: _json_blob(store, draw["components"][key])
        for key in ("initial_world", "player_lifecycle")
    }
    return _health_projection(
        owned["origin"], expected_head, draw, population,
        four_draw_receipt=_json_blob(store, draw["steps"][0]) if four else None,
    )


def preview_fresh_opening_health(store, *, run_id, branch_id, expected_head):
    """Preview identity-only Health for the exact reviewed Draw and nothing else."""
    _, _, receipt, _ = _reviewed_health(store, run_id, branch_id, expected_head)
    return {**receipt["review"], "review_fingerprint": receipt["review_fingerprint"]}


def confirm_fresh_opening_health(
    store,
    *,
    run_id,
    branch_id,
    expected_head,
    expected_review_fingerprint,
):
    """Atomically save the baseline only; this does not authorize sporting activation."""
    return _confirm_health(
        store, run_id, branch_id, expected_head, expected_review_fingerprint, four=False,
    )


def preview_reviewed_four_edition_fresh_health(store, *, run_id, branch_id, expected_head):
    """Review only identity-only W1 Health for the exact four-Edition Draw."""
    _, _, receipt, _ = _reviewed_health(store, run_id, branch_id, expected_head, four=True)
    return {**receipt["review"], "review_fingerprint": receipt["review_fingerprint"]}


def confirm_reviewed_four_edition_fresh_health(
    store, *, run_id, branch_id, expected_head, expected_review_fingerprint,
):
    """Append the explicit four-Edition Health baseline without creating sport."""
    return _confirm_health(
        store, run_id, branch_id, expected_head, expected_review_fingerprint, four=True,
    )


def _confirm_health(store, run_id, branch_id, expected_head, expected_review_fingerprint, *, four):
    header, summary, receipt, component = _reviewed_health(
        store,
        run_id,
        branch_id,
        expected_head,
        four=four,
    )
    if expected_review_fingerprint != receipt["review_fingerprint"]:
        raise G2ConflictError("Fresh FAX Health evidence changed")
    with _write(store):
        audit_setup(store, run_id, branch_id, expected_head=expected_head)
        for value in (summary, receipt, component):
            store.put_blob(u_text(value))
        head, root = header["revision_id"], store.put_revision(header)
        store.move_branch(run_id, branch_id, head, root, expected=expected_head)
        return audit_setup(store, run_id, branch_id, expected_head=(head, root))


def _reviewed_opening_frame(store, run_id, branch_id, expected_head, *, four=False):
    from beta_engine.experiment_gen2.fax_setup_opening_frame import (
        prepare_opening_frame,
    )

    _require_pinned_head(expected_head)
    owned = audit_setup(store, run_id, branch_id, expected_head=expected_head)
    if owned["steps"] != 7:
        raise G2ConflictError("FAX opening frame requires the reviewed fresh Health Saved child")
    phase = FOUR_HEALTH_PHASE if four else "fresh_opening_health_confirmed"
    if owned["phase"] != phase:
        raise G2ConflictError("FAX opening frame requires the original, matching Health mode")
    health = store.read_header(run_id, *expected_head)
    return prepare_opening_frame(
        store, owned["origin"], expected_head, health, inactive=_NO_PLAY,
        four_health_receipt=_json_blob(store, health["steps"][0]) if four else None,
    )


def preview_reviewed_opening_frame(store, *, run_id, branch_id, expected_head):
    """Review the exact W1 physical frame without writing to the ledger."""
    with _reviewed_opening_frame(store, run_id, branch_id, expected_head) as (_, receipt, _):
        return {**receipt["review"], "review_fingerprint": receipt["review_fingerprint"]}


def confirm_reviewed_opening_frame(
    store, *, run_id, branch_id, expected_head, expected_review_fingerprint
):
    """Save an inert, reviewed ninth setup revision; ordinary play stays disabled."""
    return _confirm_opening_frame(
        store, run_id, branch_id, expected_head, expected_review_fingerprint, four=False,
    )


def preview_reviewed_four_edition_opening_frame(store, *, run_id, branch_id, expected_head):
    """Review the separately scoped four-Edition inert W1 frame."""
    with _reviewed_opening_frame(store, run_id, branch_id, expected_head, four=True) as (_, receipt, _):
        return {**receipt["review"], "review_fingerprint": receipt["review_fingerprint"]}


def confirm_reviewed_four_edition_opening_frame(
    store, *, run_id, branch_id, expected_head, expected_review_fingerprint,
):
    """Append the terminal four-Edition frame without enabling any play."""
    return _confirm_opening_frame(
        store, run_id, branch_id, expected_head, expected_review_fingerprint, four=True,
    )


def _confirm_opening_frame(
    store, run_id, branch_id, expected_head, expected_review_fingerprint, *, four,
):
    from beta_engine.experiment_gen2.fax_setup_opening_frame import PHASE

    # Authenticate and rebuild against one write-locked snapshot. A stale
    # parent or unexpected bytes anywhere abort before the pointer moves.
    with (
        _write(store),
        _reviewed_opening_frame(store, run_id, branch_id, expected_head, four=four) as (header, receipt, sink),
    ):
        if expected_review_fingerprint != receipt["review_fingerprint"]:
            raise G2ConflictError("Reviewed FAX opening frame evidence changed")
        expected_blobs = sink.pending
        sink.flush()
        if any(store.get_blob(digest) != text for digest, text in expected_blobs.items()):
            raise G2IntegrityError("FAX opening frame bytes changed before publication")
        head, root = header["revision_id"], store.put_revision(header)
        store.move_branch(run_id, branch_id, head, root, expected=expected_head)
    return {
        "head": head,
        "root": root,
        "steps": 8,
        "phase": FOUR_FRAME_PHASE if four else PHASE,
        "activation": _NO_PLAY,
        "anchor": "not-used",
    }


def audit_setup(store, run_id, branch_id, *, expected_head=None):
    """Independently replay setup without external adapters or enabling gameplay."""
    chain = store.authenticated_lineage(run_id, branch_id, expected_head=expected_head)
    if store.db.execute(
        "SELECT 1 FROM l5_drafts WHERE branch_id=? LIMIT 1", (branch_id,)
    ).fetchone():
        raise G2IntegrityError("Native FAX setup does not support a Working Draft tail")
    restored = _audit_setup_prefix(store, run_id, branch_id, chain)
    if store.branch_head(run_id, branch_id) != (restored["head"], restored["root"]):
        raise G2ConflictError("Saved FAX setup moved during audit")
    return restored


def _audit_setup_prefix(store, run_id, branch_id, chain):
    """Replay only the setup prefix of an already authenticated live lineage."""
    if len(chain) not in (1, 2, 3, 4, 5, 6, 7, 8, 9):
        raise G2IntegrityError("Unsupported FAX setup revision sequence")
    origin_id, origin_root, header = chain[-1]
    if header["kind"] != FAX_SETUP_CREATION:
        raise G2IntegrityError("Missing neutral FAX setup origin")
    try:
        origin = _json_blob(store, header["top"][_ORIGIN])
        if origin != _origin(origin["display_name"]) or (
            origin["run_id"],
            origin["branch_id"],
        ) != (run_id, branch_id):
            raise G2IntegrityError("Foreign or malformed native FAX setup origin")
        expected, summary = _header(origin)
        if header != expected or _json_blob(store, header["summary"]) != summary:
            raise G2IntegrityError("Neutral FAX setup origin has unsupported state")
        head, root, active = chain[0]
        if len(chain) >= 2:
            source_id, source_root, source = chain[-2]
            (step,) = source["steps"]
            receipt = _json_blob(store, step)
            request = _request(receipt["request"])
            if request.display_name != origin["display_name"]:
                raise G2IntegrityError("Foreign FAX source review request")
            world, calendar = _reviewed_documents(store, receipt)
            preview = _verified_preview(
                request, world, calendar, expected=receipt["preview_fingerprint"]
            )
            parent = (origin_id, origin_root)
            replayed = _source_receipt(
                origin, parent, request, world, calendar, preview
            )
            expected, summary = _header(origin, parent=parent, receipt=replayed)
            if (
                receipt != replayed
                or source != expected
                or _json_blob(store, source["summary"]) != summary
            ):
                raise G2IntegrityError(
                    "Native FAX source admission differs from replay"
                )
        if len(chain) >= 3:
            package_id, package_root, package_header = chain[-3]
            expected, summary, receipt, component = _installed_projection(
                origin,
                (source_id, source_root),
                source,
                (world, calendar),
            )
            (step,) = package_header["steps"]
            installed = _json_blob(
                store, package_header["components"][RUN_PACKAGE_COMPONENT_KEY]
            )
            packages = _package_state(installed, run_id=run_id, branch_id=branch_id)
            if (
                package_header != expected
                or _json_blob(store, step) != receipt
                or u_text(installed) != u_text(component)
                or _json_blob(store, package_header["summary"]) != summary
            ):
                raise G2IntegrityError(
                    "Native FAX Package installation differs from replay"
                )
        if len(chain) >= 4:
            population_id, population_root, population = chain[-4]
            (step,) = population["steps"]
            recorded = _json_blob(store, step)
            expected, summary, receipt, components = _population_projection(
                origin,
                (package_id, package_root),
                package_header,
                request,
                packages,
                runtime=recorded["python_runtime"],
            )
            if (
                population != expected
                or recorded != receipt
                or any(
                    u_text(_json_blob(store, population["components"][key]))
                    != u_text(component)
                    for key, component in components.items()
                )
                or _json_blob(store, population["summary"]) != summary
            ):
                raise G2IntegrityError("Native FAX v87 population differs from replay")
        if len(chain) >= 5:
            history_id, history_root, history = chain[-5]
            (step,) = history["steps"]
            recorded = _json_blob(store, step)
            inputs = _json_blob(store, recorded["review_inputs"])
            sources = PreparedFaxReferenceSources(
                world=world, calendar=calendar, preview=preview
            )
            expected, summary, receipt, component = _prestart_projection(
                origin,
                (population_id, population_root),
                population,
                packages,
                components,
                sources,
                inputs,
            )
            state = _json_blob(store, history["components"][RUN_PACKAGE_COMPONENT_KEY])
            owned_history = _package_state(state, run_id=run_id, branch_id=branch_id)
            if (
                history != expected
                or recorded != receipt
                or u_text(state) != u_text(component)
                or _json_blob(store, history["summary"]) != summary
            ):
                raise G2IntegrityError(
                    "Native FAX prestart History installation differs from replay"
                )
        if len(chain) >= 6:
            entry_id, entry_root, entry = chain[-6]
            expected, summary, receipt, evidence = _entry_projection(
                origin,
                (history_id, history_root),
                history,
                owned_history,
                components["player_lifecycle"],
            )
            if (
                entry != expected
                or _json_blob(store, entry["steps"][0]) != receipt
                or _json_blob(store, entry["summary"]) != summary
                or any(
                    u_text(_json_blob(store, entry["components"][key])) != u_text(body)
                    for key, body in evidence.items()
                )
            ):
                raise G2IntegrityError("Native FAX prestart Entry differs from replay")
        if len(chain) >= 7:
            draw_id, draw_root, draw = chain[-7]
            expected, summary, receipt, component = _draw_projection(
                origin, (entry_id, entry_root), entry, components, evidence
            )
            if (
                draw != expected
                or _json_blob(store, draw["steps"][0]) != receipt
                or _json_blob(store, draw["summary"]) != summary
                or u_text(
                    _json_blob(store, draw["components"][RUN_PACKAGE_COMPONENT_KEY])
                )
                != u_text(component)
            ):
                raise G2IntegrityError("Native FAX prestart Draw differs from replay")
        if len(chain) >= 8:
            health_id, health_root, health = chain[-8]
            from beta_engine.experiment_gen2.fax_setup_health import HEALTH

            expected, summary, receipt, component = _health_projection(
                origin,
                (draw_id, draw_root),
                draw,
                components,
                four_draw_receipt=receipt if draw["kind"] == FAX_SETUP_FOUR_PRESTART_DRAW else None,
            )
            if (
                health != expected
                or _json_blob(store, health["steps"][0]) != receipt
                or _json_blob(store, health["summary"]) != summary
                or u_text(_json_blob(store, health["components"][HEALTH]))
                != u_text(component)
            ):
                raise G2IntegrityError("Native FAX opening Health differs from replay")
        if len(chain) == 9:
            from beta_engine.experiment_gen2.fax_setup_opening_frame import (
                PHASE,
                prepare_opening_frame,
            )

            with prepare_opening_frame(
                store, origin, (health_id, health_root), health, inactive=_NO_PLAY,
                four_health_receipt=receipt if health["kind"] == FAX_SETUP_FOUR_FRESH_HEALTH else None,
            ) as (expected, replayed, sink):
                if (
                    active != expected
                    or _json_blob(store, active["steps"][0]) != replayed
                    or any(store.get_blob(digest) != text for digest, text in sink.pending.items())
                ):
                    raise G2IntegrityError("Native FAX opening frame differs from replay")
            summary = {
                "phase": FOUR_FRAME_PHASE if health["kind"] == FAX_SETUP_FOUR_FRESH_HEALTH else PHASE,
                "activation": _NO_PLAY,
            }
        return {
            "head": head,
            "root": root,
            "steps": len(chain) - 1,
            "origin": origin,
            **summary,
            "anchor": "not-used",
        }
    except (G2IntegrityError, G2ConflictError):
        raise
    except (ValueError, KeyError, TypeError) as exc:
        raise G2IntegrityError("Malformed native FAX setup history") from exc
