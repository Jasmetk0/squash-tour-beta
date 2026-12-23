"""Child process for inspecting the Saved package and native match records."""
from contextlib import closing
import json
import sys


def inspect(path, run, owner, pointer, request):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.domain.saved_run_package_component import load_saved_run_package_state
    from beta_engine.experiment_gen2.ordinary_template_package import (
        NativeTemplatePackage, verify_saved_template_selection,
    )
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    with (
        closing(L5Store(path, run_id=run)) as store,
        closing(L5Runtime.open(store, run, owner, pointer=pointer)) as runtime,
    ):
        # A Fork advances a separate pointer over the same sporting owner.
        assert (runtime.branch_id, runtime.pointer_id) == (owner, pointer)
        assert runtime.head_id == request["revision"]
        packages = load_saved_run_package_state(runtime.payload, run_id=run, branch_id=runtime.branch_id)
        selection = NativeTemplatePackage.model_validate_json(request["selection"])
        verify_saved_template_selection(selection, packages)
        for match_id, count in request["matches"].items():
            match = runtime.match_detail(match_id)
            context = match.input_context
            assert (context.best_of, context.games_to, context.win_by) == (5, 11, 2)
            result = match.result
            assert result.timeline_log and result.stamina_log
            assert len(result.rally_log.events) == count > 0
            assert result.winner_player_id in (result.player_a_id, result.player_b_id)


if __name__ == "__main__":
    inspect(*sys.argv[1:], json.load(sys.stdin))
