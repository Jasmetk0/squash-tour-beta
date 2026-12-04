"""Add phase attribution to the pinned Week Transition HTTP driver."""

import json
import os
import sys
from pathlib import Path

sys.path[:0] = [str(Path.cwd()), str(Path.cwd() / 'src')]

from scripts import profile_native_week_transition as driver

DETAIL = (
    ('application.calendar_standalone_match_service', 'CalendarStandaloneMatchService._context', 'read.lineage_world'),
    ('application.calendar_tour_service', 'CalendarTourService._context_from_saved', 'read.live_context'),
    ('application.calendar_native_tour_context', 'native_working_context', 'check.coupled_live'),
    ('application.calendar_native_tour_context', 'capture_saved_lifecycle', 'check.capture_lifecycle'),
    ('application.calendar_native_tour_context', 'capture_saved_health', 'check.capture_health'),
    ('application.calendar_tour_service', 'verify_tour_origins', 'check.tour_origins'),
    ('application.calendar_tour_service', 'load_tour', 'read.live_tour'),
    ('infrastructure.db.calendar_sporting_checkpoint', 'load_checkpoint', 'read.live_checkpoint'),
    ('infrastructure.db.calendar_sporting_checkpoint', '_read_checkpoint_columns', 'read.sqlite_checkpoint'),
    ('infrastructure.db.calendar_sporting_checkpoint', '_decode_checkpoint_row', 'check.decode_checkpoint'),
    ('infrastructure.db.calendar_sporting_checkpoint', 'parse_checkpoint_json', 'check.parse_checkpoint'),
    ('infrastructure.db.native_fork_source_projection', '_copy_decoded_value', 'models.copy'),
    ('infrastructure.db.native_fork_source_projection', 'remember_live_calendar_component', 'models.retain_live_value'),
    ('infrastructure.db.native_fork_source_projection', 'decoded_global_tour_source', 'models.decode_saved_source'),
    ('application.calendar_tour_saved_source_reuse', 'reusable_saved_sources', 'models.reuse_saved_source'),
    ('infrastructure.db.calendar_native_competition', 'authenticated_global_prefix', 'replay.bind_saved_prefix'),
)


def install_detail():
    from functools import wraps
    from threading import local

    scope = local()
    meter = driver._wrap

    def wrap(label, original):
        pre = meter(label, original)
        post = meter('post.' + label, original)
        is_post = label == 'request.post_write_verify'

        @wraps(original)
        def measured(*args, **kwargs):
            if is_post:
                scope.post = True
                try:
                    return pre(*args, **kwargs)
                finally:
                    scope.post = False
            return (post if getattr(scope, 'post', False) else pre)(*args, **kwargs)

        return measured

    driver._wrap = wrap
    driver.PHASES += tuple(('beta_engine.' + module, attr, label) for module, attr, label in DETAIL)
    try:
        from beta_engine.application import calendar_tour_transition_verification  # noqa: F401
    except ImportError:
        pass
    else:
        driver.PHASES += (
            ('beta_engine.application.calendar_tour_transition_verification', 'read_installed_checkpoint', 'check.bind_checkpoint'),
            ('beta_engine.application.calendar_tour_transition_verification', 'verify_installed_transition', 'check.bind_changed_rows'),
        )


if __name__ == '__main__':
    mode = os.environ.get('WEEK_BENCH_CLOCK', 'detail')
    if mode == 'detail':
        install_detail()
    elif mode == 'post':
        # Two clock reads around one function. This pass is separate from the
        # bare timing and from detailed attribution.
        driver.PHASES = tuple(item for item in driver.PHASES if item[2] == 'request.post_write_verify')
    save_response = []
    if mode == 'post':
        from tests.api import test_saved_revision_history_api as http

        request = http._request

        def capture_save(method, url, payload=None):
            value = request(method, url, payload)
            if method == 'POST' and url.endswith('/calendar-tour/save'):
                save_response.append(value)
            return value

        http._request = capture_save
    driver.main()
    if save_response:
        folder = Path(sys.argv[sys.argv.index('--root') + 1])
        assert len(save_response) == 1 and save_response[0][0] == 201
        (folder / 'save-response.json').write_text(json.dumps(save_response[0][1], sort_keys=True) + '\n')
