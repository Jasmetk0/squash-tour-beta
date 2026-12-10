import gc
import json
import weakref

import pytest
from pydantic import BaseModel, ConfigDict
from pydantic_core import to_json

from beta_engine.domain import canonical_records as c


class Record(BaseModel):
    model_config = ConfigDict(frozen=True)
    name: str


@pytest.mark.parametrize('budget', [10, 70, 125])
def test_shared_representations_obey_byte_budget_without_changing_bytes(monkeypatch, budget):
    monkeypatch.setattr(c, 'MAX_RECORD_BYTES', budget)
    memo = {'values': {}, 'bytes': 0, 'ids': {}}
    values = [Record(name=f'{i:02}'+ 'a'*40) for i in range(12)]
    for record in values + [values[0], values[-1]]:
        exact = c.canonical_bytes(record.model_dump(mode='json'))
        assert c._record_pair(record, memo, True) == (
            exact, to_json(json.loads(exact), inf_nan_mode='constants')
        )
        kept = list(memo['values'].values())
        assert len(kept) <= budget // len(exact)
        assert memo['bytes'] == sum(len(v[0]) + len(v[1] or b'') for v in kept)
        assert memo['bytes'] <= budget
        assert all(type(identity[1]) is bytes for identity in memo['ids'].values())


def test_identity_index_does_not_keep_serialized_models_alive():
    memo = {'values': {}, 'bytes': 0, 'ids': {}}
    record = Record(name='sample')
    ref = weakref.ref(record)
    c._record_pair(record, memo, True)
    del record
    gc.collect()
    assert ref() is None
