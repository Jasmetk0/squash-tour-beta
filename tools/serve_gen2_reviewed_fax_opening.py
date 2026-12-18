"""One reviewed generated native FAX opening, using shared local Admin routes."""

import argparse
import os
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "database",
        type=Path,
        help="Closed disposable copy of the exact reviewed opening",
    )
    parser.add_argument(
        "--review", type=Path, required=True, help="Exact Stage 9 review JSON"
    )
    parser.add_argument("--port", type=int, required=True)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("Choose an explicit non-privileged loopback port")
    if (
        os.environ.get("SQUASH_GEN1_DATABASE_URL")
        or os.environ.get("SQUASH_GEN2_READ_V2") == "1"
    ):
        parser.error(
            "Reviewed FAX cannot share a stock database or the isolated ActiveRead process"
        )
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    import uvicorn

    from beta_engine.api.gen2_admin import create_gen2_admin_app
    from beta_engine.experiment_gen2.fax_four_opening_review import FaxFourOpeningReview

    review = FaxFourOpeningReview.model_validate_json(
        args.review.read_text(encoding="utf-8")
    )
    app = create_gen2_admin_app(
        args.database, review.run_id, review.branch_id, fax_opening_review=review
    )
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=args.port,
        workers=1,
        proxy_headers=False,
        access_log=False,
    )


if __name__ == "__main__":
    main()
