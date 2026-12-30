"""Time public Viewer pages without the Admin, beside it and with the Admin on a Fork.

    python tools/gen2_phase2/viewer_pages.py PORT RUN BRANCH [--again 3]

``serve-managed`` must have just started on PORT with its own COPY of a career:
this creates a Branch.
"""
import argparse
import time
import uuid

from branch_switch import App


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port", type=int)
    parser.add_argument("run")
    parser.add_argument("branch")
    parser.add_argument("--again", type=int, default=3)
    args = parser.parse_args()
    app = App(args.port, args.run)

    def view(kind, label):
        started = time.perf_counter()
        with app.opener.open(f"{app.origin}/viewer/gen2/runs/{args.run}/{kind}", timeout=600) as answer:
            size = len(answer.read())
        print(f"{label + ': ' + kind:26s} {time.perf_counter() - started:7.2f} {size}", flush=True)

    view("players", "no Admin")
    view("ranking", "no Admin")
    for _ in range(args.again):
        view("players", "  again")
    app(args.branch, "/opening-status", label="Admin opens")
    view("players", "Admin on it")
    view("ranking", "Admin on it")
    listing = app(args.branch, "/saved-revisions")
    target = max(next(v for v in listing.values() if isinstance(v, list)), key=lambda row: row["sequence"])
    command = {"command_id": f"c{uuid.uuid4().hex[:12]}", "display_name": "Measured",
               "target_revision_id": target["revision_id"]}
    proof = app(args.branch, "/fork/preview", command)
    child = app(args.branch, "/fork/execute", {
        "command": command, "expected_preview_fingerprint": proof["preview_fingerprint"],
        "explicit_confirmation": True})["branch_id"]
    app(child, "/opening-status", label="Admin opens the Fork")
    view("players", "Admin on the Fork")
    view("ranking", "Admin on the Fork")


if __name__ == "__main__":
    main()
