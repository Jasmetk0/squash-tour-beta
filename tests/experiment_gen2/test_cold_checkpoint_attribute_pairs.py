import json
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from beta_engine.domain.canonical_records import model_bytes
from beta_engine.domain.players.sporting import (
    CANONICAL_PLAYER_ATTRIBUTES,
    PlayerSportingRecord,
    validated_checkpoint_attribute_pairs,
)
from beta_engine.domain.rankings.official import FrozenInput


class Roster(FrozenInput):
    players: tuple[PlayerSportingRecord, ...]


def player(pid):
    return {
        'player_id': pid,
        'attributes': [[name, 40] for name in CANONICAL_PLAYER_ATTRIBUTES],
        'potential_ovr': 60, 'potential_identity': 'generated', 'potential_provenance': 'fixture',
        'development_timing': 'Standard', 'current_form': 40, 'long_term_form_norm': 40,
        'match_sharpness': 40, 'long_term_fatigue': 40,
    }


@pytest.mark.parametrize("selected", [None, "0", "unknown", "1"])
def test_internal_profile_enables_pair_sharing_only_for_explicit_request(monkeypatch, selected):
    from beta_engine.experiment_gen2 import internal

    environment = {"G2_COLD_ATTRIBUTE_PAIRS": "1"}
    if selected is not None:
        environment["SQUASH_GEN2_COLD_ATTRIBUTE_PAIRS"] = selected
    monkeypatch.setattr(internal, "os", SimpleNamespace(environ=environment))
    internal.configure_internal_runtime()
    assert environment.get("G2_COLD_ATTRIBUTE_PAIRS") == ("1" if selected == "1" else None)


def test_cold_json_shares_only_validated_inner_pairs_and_keeps_model_provenance():
    body = json.dumps({'players': [player('one'), player('two')]})
    baseline = Roster.model_validate_json(body)
    assert baseline.players[0].attributes[0] is not baseline.players[1].attributes[0]
    with validated_checkpoint_attribute_pairs():
        altered = Roster.model_validate_json(body)
    one, two = altered.players
    assert one is not two
    assert one.attributes is not two.attributes
    assert all(a is b for a, b in zip(one.attributes, two.attributes, strict=True))
    assert model_bytes(baseline) == model_bytes(altered)
    assert [p.model_fields_set for p in altered.players] == [p.model_fields_set for p in baseline.players]
    with validated_checkpoint_attribute_pairs():
        independent = Roster.model_validate_json(body)
    assert independent.players[0].attributes[0] is not one.attributes[0]


@pytest.mark.parametrize('pair', [['unknown', 40], [CANONICAL_PLAYER_ATTRIBUTES[0], True],
                                  [CANONICAL_PLAYER_ATTRIBUTES[0], 201]])
def test_bad_attribute_fails_under_same_strict_retention_scope(pair):
    row = player('bad')
    row['attributes'][0] = pair
    text = json.dumps({'players': [row]})
    with pytest.raises(ValidationError), validated_checkpoint_attribute_pairs():
        Roster.model_validate_json(text)
