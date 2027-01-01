"""Time Fork, changes of the Branch and Restore in a running managed app.

    python tools/gen2_phase2/branch_switch.py PORT RUN BRANCH [--back 3]

``serve-managed`` must run on PORT with its own COPY of a career: this creates a
Branch and restores an older revision. Run it once per copy.
"""
import argparse
import json
import time
import urllib.request
import uuid

SNAPSHOT = "X-Gen2-Managed-Snapshot"


class App:
    def __init__(self, port, run):
        self.origin = f"http://127.0.0.1:{port}"
        self.base = f"{self.origin}/admin/gen2/runs/{run}/branches/"
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self.position = {}

    def __call__(self, branch, path="", body=None, *, label=None):
        headers = {"Content-Type": "application/json"}
        if body is not None:
            headers |= {SNAPSHOT: self.position[branch], "Origin": self.origin, "X-Squash-Gen2-Intent": "managed-v1"}
        request = urllib.request.Request(f"{self.base}{branch}/calendar-tour{path}", headers=headers,
                                         data=None if body is None else json.dumps(body).encode())
        started = time.perf_counter()
        with self.opener.open(request, timeout=600) as answer:
            value = json.loads(answer.read())
            self.position[branch] = answer.headers.get(SNAPSHOT) or self.position.get(branch)
        if label:
            seconds = time.perf_counter() - started
            shown = value.get("tour_fingerprint") or ""  # equal on both sides of a comparison
            print(f"{label:24s} {seconds:7.2f} {shown}".rstrip(), flush=True)
        return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port", type=int)
    parser.add_argument("run")
    parser.add_argument("branch")
    parser.add_argument("--back", type=int, default=3)
    args = parser.parse_args()
    app, parent = App(args.port, args.run), args.branch
    app(parent, "/opening-status", label="first open")
    app(parent, label="page")
    listing = app(parent, "/saved-revisions")
    rows = sorted(next(v for v in listing.values() if isinstance(v, list)), key=lambda row: row["sequence"])
    target = rows[-1 - args.back]["revision_id"]
    command = {"command_id": f"c{uuid.uuid4().hex[:12]}", "display_name": "Measured", "target_revision_id": target}
    proof = app(parent, "/fork/preview", command)
    child = app(parent, "/fork/execute", {
        "command": command, "expected_preview_fingerprint": proof["preview_fingerprint"],
        "explicit_confirmation": True}, label="create the Fork")["branch_id"]
    for branch, label in ((child, "open the Fork"), (parent, "back"), (child, "the Fork again"), (parent, "back again")):
        app(branch, "/opening-status", label=label)
        app(branch, label="  its page")
    review = app(parent, f"/saved-revisions/{target}/restore-preflight")["review"]
    app(parent, f"/saved-revisions/{target}/restore", {**review, "explicit_confirmation": True}, label="Restore")
    app(parent, label="  its page")


if __name__ == "__main__":
    main()
