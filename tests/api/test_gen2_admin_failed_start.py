"""Refusing an incompatible ranking window must leave the career free to reopen."""
import asyncio
from hashlib import sha256

import pytest

from beta_engine.api.gen2_admin import create_gen2_admin_app
from beta_engine.experiment_gen2.portable.runtime_env import configured_l5_verification_env
from tests.support.gen2_native import NativeScenario, RankedMain


def test_rejected_ranking_reader_releases_the_opened_career(tmp_path):
    career = NativeScenario(main=RankedMain()).create(tmp_path / "main.sqlite")
    path = career.database
    initial = sha256(path.read_bytes()).digest()

    async def restart():
        refused = create_gen2_admin_app(path, career.run, career.source, ranking_web=True)
        with pytest.raises(ValueError, match="RANKING_AMENDMENT_REQUIRES_ENTRY_PORTFOLIO"):
            async with refused.router.lifespan_context(refused):
                pytest.fail("A plain Main cannot start a ranking panel")
        assert refused.state.gen2 is None
        assert refused.state.edition_history is None
        assert refused.state.live_evidence is None

        normal = create_gen2_admin_app(path, career.run, career.source)
        async with normal.router.lifespan_context(normal):
            assert normal.state.gen2.head_id == career.root
        assert normal.state.gen2 is None

    with configured_l5_verification_env():
        asyncio.run(restart())
    assert sha256(path.read_bytes()).digest() == initial
