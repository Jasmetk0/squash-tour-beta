"""Small malformed-ledger and publication-fence controls (no synthetic match claim)."""

from contextlib import closing
from types import SimpleNamespace as Record

import pytest

from beta_engine.experiment_gen2.fax_w2_publication import (
    _PREFIXES,
    _check_preserved_w1,
    require_publication_command,
)
from beta_engine.experiment_gen2.l5audit import audit_fax_w2_publication
from beta_engine.experiment_gen2.l5store import (
    FAX_W1_COMPLETION_SAVE,
    FAX_W1_PILOT_SAVE,
    FAX_W2_PUBLICATION_SAVE,
    L5Store,
)
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.runtime_l2 import G2Unsupported
from tests.experiment_gen2.test_fax_w1_pilot_authority import _append, _forged_prefix


def _shape(store, stop=21):
    head = _forged_prefix(store)
    for sequence in range(10, stop + 1):
        kind = FAX_W1_PILOT_SAVE if sequence <= 12 else FAX_W1_COMPLETION_SAVE
        head = _append(store, head, sequence, kind, steps=("intentionally missing",))
    return head


def test_publication_requires_clean_owned_exact_w1(tmp_path):
    with closing(L5Store(tmp_path / "synthetic.sqlite", create=True)) as store:
        early = _shape(store, stop=20)
        with pytest.raises(
            G2IntegrityError, match="requires the exact completed W1 lineage"
        ):
            audit_fax_w2_publication(store, "run", "branch", expected_head=early)
        head = _append(
            store, early, 21, FAX_W1_COMPLETION_SAVE, steps=("intentionally missing",)
        )
        with pytest.raises(G2ConflictError, match="HEAD changed"):
            audit_fax_w2_publication(store, "run", "branch", expected_head=early)
        with pytest.raises(G2IntegrityError, match="another Run"):
            audit_fax_w2_publication(store, "foreign", "branch", expected_head=head)
        with pytest.raises(
            G2IntegrityError, match="Malformed native FAX setup history"
        ):
            audit_fax_w2_publication(store, "run", "branch", expected_head=head)
        store.db.execute(
            "INSERT INTO l5_drafts VALUES (?, ?, ?, ?, ?, ?)",
            ("branch", 1, head[1], "prior", "link", b"unreviewed"),
        )
        with pytest.raises(G2ConflictError, match="Working Draft"):
            audit_fax_w2_publication(store, "run", "branch", expected_head=head)


def test_later_w2_authority_cannot_extend_publication(tmp_path):
    with closing(L5Store(tmp_path / "synthetic.sqlite", create=True)) as store:
        head = _shape(store)
        w2 = _append(store, head, 22, FAX_W2_PUBLICATION_SAVE, steps=("forged",))
        _append(store, w2, 23, FAX_W1_COMPLETION_SAVE, steps=("forged",))
        with pytest.raises(
            G2IntegrityError, match="original three-step pilot|terminal Saved step"
        ):
            store.authenticated_lineage("run", "branch")


@pytest.mark.parametrize(
    "action,edition,data",
    [
        ("next-slot", None, {}),
        ("season-transition", None, {}),
        ("transition", "foreign", {}),
        ("transition", None, {"skip_to": 3}),
    ],
)
def test_publication_rejects_non_stock_transition_inputs(action, edition, data):
    week = Record(ordinal=0)
    premise = Record(
        header={"sequence": 21},
        signed=Record(week=week),
        saved=Record(week=week),
        pending=[],
    )
    with pytest.raises(G2Unsupported, match="only one ordinary Week Transition"):
        require_publication_command(
            premise, Record(action=action, edition_id=edition, data=data)
        )


def test_closed_w1_digests_must_remain_exact():
    previous = {
        component: {
            "seqs": {
                name: {
                    "base": 0,
                    "window": [] if name == "tour.transitions" else [name + "-w1"],
                }
                for name in names
            }
        }
        for component, names in _PREFIXES.items()
    }
    closed, windows = {}, {}
    for manifest in previous.values():
        for name, part in manifest["seqs"].items():
            closed[name] = Record(
                element_digests=lambda _, original=part["window"]: original
            )
            windows[name] = Record(
                digests=[] if name == "tour.editions" else [name + "-w2"]
            )
    rt = Record(
        header={"components": dict.fromkeys(previous)},
        store=Record(get_json=lambda key: previous[key]),
        sink=object(),
        windows=windows,
        closed=closed,
    )
    rt.header["components"] = {key: key for key in previous}
    _check_preserved_w1(rt)
    rt.closed["cp.events"] = Record(element_digests=lambda _: ["altered-match"])
    with pytest.raises(G2IntegrityError, match="changed the W1 cp.events prefix"):
        _check_preserved_w1(rt)
