"""Bounded hash batches must preserve the exact legacy canonical fingerprint."""
import pytest
from beta_engine.domain.rankings.calendar_official import _hash, _ranking_input_fingerprint
from test_calendar_ranking_zeros_experiment02 import inputs, zero

pytestmark = pytest.mark.pr_critical


@pytest.mark.parametrize('count', [0, 1, 127, 128, 129, 256, 257])
@pytest.mark.parametrize('with_zeros', [False, True])
def test_exact_canonical_hash(count, with_zeros):
    kw = inputs()
    players = tuple(p.model_copy(update={'player_id': p.player_id + ' ž😀\n"\\'})
                    for p in reversed(kw['players']))
    results = tuple(kw['results'][i % len(kw['results'])].model_copy(update={
        'edition_id': f'édition-{i:04}😀', 'source_fingerprint': 'x\x00\t"\\ž',
        'main_points': 10**30, 'validity_weeks': None if i % 2 else 1,
    }) for i in reversed(range(count)))
    zeros = tuple(zero(f'ž-{i:04}') for i in reversed(range(count))) if with_zeros else ()
    clock = kw['run_calendar']
    expected = _hash({
        **({'disciplinary_zeros': [z.model_dump(mode='json') for z in sorted(zeros, key=lambda x: x.zero_id)]} if zeros else {}),
        'players': [p.model_dump(mode='json') for p in sorted(players, key=lambda x: x.player_id)],
        'results': [r.model_dump(mode='json') for r in sorted(results, key=lambda x: (x.edition_id, x.player_id))],
        'run_calendar': clock.to_metadata(),
    })
    assert _ranking_input_fingerprint(players, results, zeros, clock) == expected
    assert _ranking_input_fingerprint(tuple(reversed(players)), tuple(reversed(results)),
                                      tuple(reversed(zeros)), clock) == expected


def test_empty_inputs():
    clock = inputs()['run_calendar']
    assert _ranking_input_fingerprint((), (), (), clock) == _hash({
        'players': [], 'results': [], 'run_calendar': clock.to_metadata(),
    })
