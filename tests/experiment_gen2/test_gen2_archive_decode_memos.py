"""A command that reads many archived events does not keep them all. Real SQLite."""

from types import SimpleNamespace

from beta_engine.experiment_gen2 import history_lookup
from tests.experiment_gen2.test_grouped_finals_match_history import (  # noqa: F401
    archive,
    record,
    select_model,
)


def test_command_memo_does_not_keep_the_decoded_archive(archive):
    """Every value validated for one archived event dies with that event."""
    import weakref

    from beta_engine.domain.replay_scope import active_memo, identity_value
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    class Decoded(SimpleNamespace):
        __hash__ = object.__hash__

    rt, append = archive
    append([(f"m{n}", "branch") for n in range(4)])
    alive, most = weakref.WeakSet(), []

    def select(_):
        def decode(text):
            most.append(len(alive))
            event = Decoded(**vars(select_model(None).model_validate_json(text)))
            alive.add(event)
            assert identity_value(event, "fingerprint", lambda: "value") == "value"
            assert identity_value(event, "fingerprint", lambda: "again") == "value"
            slots._replay_projections.get()["fingerprints"][id(event)] = event
            return event
        return SimpleNamespace(model_validate_json=decode)

    with slots.global_replay_projection_scope():
        outer, projections = active_memo(), slots._replay_projections.get()
        assert identity_value(rt, "outer", lambda: 1) == 1
        assert history_lookup.grouped_matches(rt, ("m3",), select) == (record("m3"),)
        assert active_memo() is outer and len(outer["identity"]) == 1
        assert slots._replay_projections.get() is projections and not projections["fingerprints"]
    assert len(most) == 4 and max(most) <= 1 and not alive
