"""Real Calendar review and cold SQLite read. Direct L5 activation is a separate gate."""
import pytest

from beta_engine.application.run_edition_entry_timing import RunEditionEntryTimingService
from beta_engine.application.run_package_service import RunPackageService
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.entry_timing_template import EntryTimingEditionRef
from beta_engine.domain.tournaments.prestart_template import project_prestart_timing, public_template_entry_at
from tests.api.test_prestart_entry import apply_history, examples
from tests.api.test_run_edition_entry_timing_api import EVENT, PACKAGE, reviewed, setup
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.domain.test_ordinary_edition_template import timing_template

pytestmark = pytest.mark.pr_critical


def _ref(template, version):
    return EntryTimingEditionRef(
        edition_id=EVENT, template_id=template.template_id, template_revision=template.revision,
        template_fingerprint=template.fingerprint, schedule_fingerprint=version,
    )


def _project(template, ref, play):
    return project_prestart_timing(
        template=template, edition=ref, schedule_fingerprint=ref.schedule_fingerprint, first_play=play,
    )


@pytest.mark.parametrize("width,offset", [(52, 1), (61, 37)])
def test_calendar_review_template_save_restart_and_public_cutoffs(tmp_path, width, offset):
    db = f"sqlite:///{tmp_path / 'history.db'}"
    clock = RunCalendar(width, offset, 2000, 3)
    # The existing HTTP fixture plays at W20. All historical references are synthetic.
    template = timing_template(
        announcement_before_play_weeks=27, first_operation_before_play_weeks=26,
        main_open_before_play_weeks=26, final_commitment_before_play_weeks=24,
        draw_before_play_weeks=20,
    )
    with ApiServer(database_url=db) as server:
        rid, bid, root, entry, save = setup(server, clock=clock)
        version = _request("GET", entry)[1]["edition_version"]
        ref = _ref(template, version)
        timing = _project(template, ref, entry_position(clock, 19)).model_dump(mode="json")
        expected, notice, publication = examples(clock, rid, bid, version)
        assert timing == expected
        apply_history(root, [notice])
        assert [x["code"] for x in reviewed(server, entry, timing)[0]["blockers"]] == ["ranking_publication_missing"]
        apply_history(root, [publication], "official")
        preview, request = reviewed(server, entry, timing)
        assert preview["ranking_will_be_bound"]
        code, result = _request("POST", entry + "/confirm", request)
        assert code == 200
        assert _request("POST", save, {"expected_draft_version": result["draft_version"]})[0] == 201
    with ApiServer(database_url=db) as fresh:
        repo = fresh.app.state.runtime.repository
        service = RunEditionEntryTimingService(RunPackageService(repo))
        with repo._session_factory() as session:
            _, _, _, state, _, _, _ = service._context(session, rid, bid, PACKAGE, EVENT)

        def view(ordinal, source=state, selected=ref):
            return public_template_entry_at(
                state=source, template=template, edition=selected, calendar=clock,
                current=entry_position(clock, ordinal),
            )

        assert view(-9) is None
        assert view(-8)["ranking"] is None
        assert view(-7)["ranking"] is None
        assert canonical_hash(view(-6)["ranking"]) == canonical_hash(publication)
        assert view(-1)["ranking"] == publication
        with pytest.raises(ValueError):
            view(-6, state.model_copy(update={"branch_id": "wrong"}))
        with pytest.raises(ValueError, match="ENTRY_TIMING_BINDING_MISMATCH"):
            view(-6, selected=ref.model_copy(update={"schedule_fingerprint": "1" * 64}))


@pytest.mark.parametrize("anchor", [0, 1, 4, 5])
def test_prestart_main_may_feed_a_draw_in_the_run(anchor):
    clock = RunCalendar.earth_default(start_year=2000, season_count=2)
    template = timing_template()
    timing = _project(template, _ref(template, "f" * 64), entry_position(clock, anchor))
    assert timing.draw.ordinal == anchor - 1
    assert timing.main_open.ordinal == anchor - 7


@pytest.mark.parametrize("anchor", [6, 7, 8])
def test_never_manufacture_an_opening_publication(anchor):
    clock = RunCalendar.earth_default(start_year=2000, season_count=2)
    template = timing_template()
    with pytest.raises(ValueError, match="PRESTART_"):
        _project(template, _ref(template, "f" * 64), entry_position(clock, anchor))
