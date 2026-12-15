"""One conservative exception for the Saved v2 W52/W61/W80 workflow.

This never filters pytest. A changed unshared fixture can be irrelevant to the
three explicit season nodes even though its own two tests must still run in
the complete PR-critical selection. Unknown inputs always request all clocks.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path

LEAF = "tests/api/test_saved_v2_digest_reuse_http.py"
# Reviewed on 642e209574408af660c8c44713e6e6133812aad9 with Python 3.11.
# Intentionally conservative. Review the consumers again if the executable
# inputs move. Do not refresh this value automatically in CI.
REVIEWED = "ad078a8d374a49a1399d399df3031879d2d71b1c51b3c23a3a30951eb41fe6d9"
REVIEWED_CONTRACT = "3cc2cfb12d35307e12d776034fbc4341d815d1a6e5c9f63fa0c8679334a7318f"
SHA = re.compile("[0-9a-f]{40}")


@dataclass(frozen=True)
class Decision:
    reason: str
    isolated: bool = False
    inputs: str = ""
    before: str = ""
    after: str = ""


def git(*args: str) -> bytes:
    return subprocess.check_output(
        ["git", "--no-replace-objects", *args], timeout=30, stderr=subprocess.PIPE,
    )


def tree(revision: str) -> dict[bytes, bytes]:
    """Independently compare names, modes, object types and blob IDs."""
    raw = git("ls-tree", "-r", "-z", revision)
    if not raw.endswith(b"\0"):
        raise ValueError("incomplete Git tree")
    entries = {}
    for entry in raw[:-1].split(b"\0"):
        meta, name = entry.split(b"\t", 1)
        if not name or name in entries:
            raise ValueError("invalid Git tree")
        entries[name] = meta
    return entries


def inputs(entries: dict[bytes, bytes]) -> str:
    """Bind the reviewed engine and test support, including dynamic consumers."""
    digest = hashlib.sha256()
    for path, meta in sorted(entries.items()):
        if path == LEAF.encode() or path == b"tests/tools/test_saved_v2_impact.py":
            continue
        if path == b"tools/saved_v2_impact.py":
            continue
        if path.startswith((b"src/", b"tests/", b"config/", b".github/requirements/")) or path.endswith(b".py") or path in {
            b"pyproject.toml", b"pytest.ini", b".pytest.ini", b"conftest.py",
            b"pytest.toml", b".pytest.toml", b"tox.ini", b"setup.cfg",
        }:
            digest.update(meta + b"\t" + path + b"\0")
    return digest.hexdigest()


def contract(source: bytes) -> str:
    """Keep the entire reviewed executable AST, including every negative case.

    Only allow harmless spelling changes, private temporary basenames and
    bounded positive buffer sizes for the existing streaming copy. No Python
    from the changed file is executed by this selector.
    """
    module = ast.parse(source, filename=LEAF)
    compile(module, LEAF, "exec")
    for function in module.body:
        if not isinstance(function, ast.FunctionDef):
            continue
        if function.name == "digest_seed":
            normalize_names(function)
        if function.name == "_private_copy":
            normalize_buffer(function)
    return hashlib.sha256(ast.dump(module).encode()).hexdigest()


def normalize_names(function: ast.FunctionDef) -> None:
    # Normalize only the live/seed pair below the new private mktemp root.
    for node in function.body:
        if not isinstance(node, ast.Assign) or not isinstance(node.value, ast.Tuple):
            continue
        names = []
        for expression in node.value.elts:
            if isinstance(expression, ast.BinOp) and isinstance(expression.right, ast.Constant):
                names.append(expression.right)
        if len(names) != 2 or not all(
            isinstance(name.value, str) and re.fullmatch(r"[a-z][a-z0-9_-]{0,40}\.db", name.value)
            for name in names
        ):
            continue
        if names[0].value != names[1].value:
            names[0].value, names[1].value = "live.db", "seed.db"


def normalize_buffer(function: ast.FunctionDef) -> None:
    for call in ast.walk(function):
        if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name):
            continue
        if call.func.id == "copyfileobj" and len(call.keywords) == 1:
            option, = call.keywords
            if (option.arg == "length" and isinstance(option.value, ast.Constant)
                    and type(option.value.value) is int and 4096 <= option.value.value <= 1048576):
                call.keywords.clear()


def isolated_change(base: str, tested: str) -> Decision:
    diff = git("diff", "--no-renames", "--no-ext-diff", "--name-status", "-z", base, tested, "--")
    if diff != b"M\0" + LEAF.encode() + b"\0":
        return Decision("not exactly one modified digest fixture module")
    old, new = tree(base), tree(tested)
    before, after = old.pop(LEAF.encode()), new.pop(LEAF.encode())
    if old != new or before == after or not all(
        re.fullmatch(rb"100644 blob [0-9a-f]{40}", value) for value in (before, after)
    ):
        return Decision("tree, mode or diff mismatch")
    fingerprint = inputs(old)
    if fingerprint != REVIEWED:
        return Decision("reviewed dependency snapshot changed", inputs=fingerprint)
    blobs = [value.split()[-1].decode("ascii") for value in (before, after)]
    if any(contract(git("cat-file", "blob", oid)) != REVIEWED_CONTRACT for oid in blobs):
        return Decision("test, marker, fixture wiring or assertion changed")
    return Decision("isolated digest preparation or trivia", True, fingerprint, *blobs)


def select(*, event: str, base: str, head: str, tested: str, current: str) -> Decision:
    if event != "pull_request":
        return Decision("manual or other event")
    if not all(SHA.fullmatch(pin) for pin in (base, head, tested)):
        return Decision("missing or invalid commit")
    if current != f"{base} {head} 1":
        return Decision("live PR base, head or changed file count unavailable or different")
    try:
        return verify_pair(base, head, tested)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, SyntaxError, RecursionError):
        return Decision("unavailable or invalid Git or Python evidence")


def verify_pair(base: str, head: str, tested: str) -> Decision:
    # A depth-two checkout is sufficient only when BOTH parent trees are
    # present and the tested merge contains exactly the submitted tree.
    if git("rev-parse", "HEAD").strip().decode() != tested:
        return Decision("checkout differs from event")
    if git("rev-list", "--parents", "-1", tested).split() != [
        pin.encode() for pin in (tested, base, head)
    ]:
        return Decision("not the exact PR merge pair")
    if git("rev-parse", f"{head}^{{tree}}") != git("rev-parse", f"{tested}^{{tree}}"):
        return Decision("base advanced or merge tree differs from PR head")
    if git("status", "--porcelain", "-z", "--untracked-files=all", "--ignore-submodules=none"):
        return Decision("working tree is not clean")
    listed = git("ls-files", "-v", "-z")
    if not listed.endswith(b"\0") or any(
        not entry.startswith(b"H ") for entry in listed[:-1].split(b"\0")
    ):
        return Decision("sparse or incomplete checkout")
    return isolated_change(base, tested)


def main() -> None:
    pins = {key: os.getenv(key, "") for key in ("BASE_SHA", "HEAD_SHA", "GITHUB_SHA")}
    decision = select(
        event=os.getenv("GITHUB_EVENT_NAME", ""), base=pins["BASE_SHA"],
        head=pins["HEAD_SHA"], tested=pins["GITHUB_SHA"], current=os.getenv("LIVE_PR", ""),
    )
    evidence = {k: v if SHA.fullmatch(v) else None for k, v in pins.items()}
    evidence.update(asdict(decision))
    label = "Scoped out, no season test executed" if decision.isolated else "Run all three clocks"
    report = f"### Saved v2 · {label}\n\n```json\n{json.dumps(evidence, indent=2)}\n```\n"
    print(report)
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as summary:
        summary.write(report)
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
        output.write(f"isolated={str(decision.isolated).lower()}\n")


if __name__ == "__main__":
    main()
