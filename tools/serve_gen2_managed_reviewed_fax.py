"""Loopback-only Managed Admin for one explicitly reviewed four-edition FAX copy."""

import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Dedicated, private Managed storage")
    parser.add_argument(
        "--review", type=Path, required=True, help="Operator-pinned W3 review JSON"
    )
    parser.add_argument(
        "--display-name", required=True, help="Exact name of the reviewed native Run"
    )
    parser.add_argument(
        "--source",
        type=Path,
        help="Closed original W3 publication for initial registration",
    )
    parser.add_argument(
        "--source-sha256", help="Exact reviewed SHA-256 of the primary source file"
    )
    parser.add_argument("--port", type=int, required=True)
    args = parser.parse_args()
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    import uvicorn

    from beta_engine.api.gen2_managed_admin import create_managed_admin_app
    from beta_engine.experiment_gen2.fax_admin_review import FaxW3AdminReview
    from beta_engine.experiment_gen2.reviewed_fax_managed import ManagedReviewedFax

    reviewed = ManagedReviewedFax(
        FaxW3AdminReview.model_validate_json(args.review.read_text(encoding="utf-8")),
        args.display_name,
        args.source,
        args.source_sha256,
    )
    app = create_managed_admin_app(args.root, port=args.port, reviewed_fax=reviewed)
    uvicorn.run(app, host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
