"""Offline local issuance and explicit opt-in server for verified Gen II projections."""

import argparse
from contextlib import closing
import json
from pathlib import Path

from beta_engine.experiment_gen2.internal import check_store, configure_internal_runtime


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("issue", "serve"))
    parser.add_argument("database", type=Path)
    parser.add_argument("--run", required=True)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--key", required=True, type=Path)
    parser.add_argument("--proof", required=True, type=Path)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    configure_internal_runtime()

    from beta_engine.experiment_gen2.edition_proof import LocalProof
    from beta_engine.experiment_gen2.l5store import L5Store

    path = args.database.resolve(strict=True)
    check_store(path, args.run, args.branch)
    proof = LocalProof(args.key, args.proof)
    if args.action == "issue":
        with closing(L5Store(path, run_id=args.run)) as store:
            print(json.dumps(proof.issue(store, args.run, args.branch)))
        return

    import uvicorn

    from beta_engine.api.gen2_admin import create_gen2_admin_app

    app = create_gen2_admin_app(path, args.run, args.branch, edition_proof=proof)
    uvicorn.run(app, host="127.0.0.1", port=args.port, workers=1)


if __name__ == "__main__":
    main()
