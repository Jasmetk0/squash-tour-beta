from time import perf_counter
from pathlib import Path
from tempfile import TemporaryDirectory
from beta_engine.application.player_package_run_review import candidate_player_state, PlayerApplicationIntent
from beta_engine.domain.run_packages import CanonicalPackageDocument, canonical_hash
from tests.api.test_player_package_runtime_api import ApiServer, new_run, application, sources
from statistics import median

calls = []
class Counted(CanonicalPackageDocument):
    @property
    def source_fingerprint(self):
        calls.append(self.package_id)
        return super().source_fingerprint

with TemporaryDirectory() as d, ApiServer(database_url=f"sqlite:///{Path(d) / 'probe.db'}") as server:
    run, branch = new_run(server, width=52, name="Synthetic scale")
    _, players = sources()
    with server.app.state.runtime.repository._session_factory() as session:
        for size in (32, 128, 256):
            entities = tuple(players.entities[i%2].model_copy(update={"source_entity_id": f"p{i}"}) for i in range(size))
            doc = Counted.model_validate({**players.model_dump(), "entities": entities})
            intent = PlayerApplicationIntent.model_validate(application("preview-test", doc))
            times = []
            for _ in range(3):
                calls.clear()
                start = perf_counter()
                state = candidate_player_state(session, run_id=run, branch_id=branch, document=doc, old=None, intent=intent)
                times.append(perf_counter()-start)
                assert len(state.entities) == size
            print("OBS", size, len(calls), median(times), canonical_hash([e.model_dump(mode="json") for e in state.entities]), flush=True)
