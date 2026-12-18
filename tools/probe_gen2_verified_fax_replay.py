"""One exact cold four-edition replay sample with or without a bounded blob memo."""

import argparse
import json
import resource
import shutil
import time
from contextlib import closing, nullcontext
from hashlib import file_digest
from pathlib import Path
from tempfile import TemporaryDirectory

from beta_engine.experiment_gen2.internal import configure_internal_runtime
from tools.audit_gen2_fax_saved_pilot import _closed_digest


def measure(stage, database, review_file, expected_sha, use_memo):
    configure_internal_runtime()
    from beta_engine.experiment_gen2.fax_admin_review import FaxW3AdminReview
    from beta_engine.experiment_gen2.fax_replay_blob_memo import memoized_replay_blobs
    from beta_engine.experiment_gen2.l5audit import (
        audit_fax_four_w3_completion,
        audit_fax_four_w3_publication,
    )
    from beta_engine.experiment_gen2.l5store import L5Store

    review = FaxW3AdminReview.model_validate_json(review_file.read_bytes())
    database = database.resolve(strict=True)
    if _closed_digest(database) != expected_sha:
        raise ValueError("Replay fixture differs from the reviewed exact primary")
    replay = (
        audit_fax_four_w3_publication
        if stage == "w3-publication"
        else audit_fax_four_w3_completion
    )
    with TemporaryDirectory(prefix="gen2-exact-fax-replay-sample-") as work:
        path = Path(work) / "copy.sqlite"
        shutil.copyfile(database, path)
        if _closed_digest(path) != expected_sha:
            raise ValueError("Disposable fixture bytes differ")
        stat = path.stat()
        with closing(
            L5Store.inspection_reader(path, review.run_id, (stat.st_dev, stat.st_ino))
        ) as store:
            store.db.execute("PRAGMA query_only=ON")
            head = review.verify(store)
            if stage == "w3-publication" and head != (
                review.publication_revision,
                review.publication_root,
            ):
                raise ValueError(
                    "Publication sample must match the pinned original W3 head"
                )
            cm = memoized_replay_blobs(store) if use_memo else nullcontext(None)
            started, cpu = time.monotonic(), time.process_time()
            with cm as memo:
                proof = replay(
                    store, review.run_id, review.branch_id, expected_head=head
                )
            stats = {
                "wall_s": round(time.monotonic() - started, 3),
                "cpu_s": round(time.process_time() - cpu, 3),
                "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "bytes": stat.st_size,
            }
            assert (proof["head"], proof["root"]) == head and proof[
                "anchor"
            ] == "not-used"
        with path.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != expected_sha:
                raise ValueError("Read-only verification modified the test copy")
    if _closed_digest(database) != expected_sha:
        raise ValueError("Replay sample modified the sealed source")
    return {**stats, "memo": memo, "fixture_sha256": expected_sha, "proof": proof}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument(
        "--stage", choices=("w3-publication", "w3-completion"), required=True
    )
    parser.add_argument("--memo", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            measure(args.stage, args.db, args.review, args.sha256, args.memo),
            sort_keys=True,
        )
    )
